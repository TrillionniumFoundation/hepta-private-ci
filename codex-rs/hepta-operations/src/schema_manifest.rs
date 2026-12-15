use codex_hepta_types::Digest32;
use sqlx::Row;
use sqlx::SqlitePool;

use crate::DurableOperationError;

#[derive(Clone, Copy)]
struct SchemaObjectSpec {
    name: &'static str,
    object_type: &'static str,
}

const SOURCE_SCHEMA_DOMAIN: &[u8] = b"hepta.kernel.operations.standalone-schema.v2\0";
const DESTINATION_SCHEMA_DOMAIN: &[u8] = b"hepta.kernel.operations.destination-schema.v1\0";

// Expected SQLite definitions for the committed migrations, using the exact
// framing below. Regeneration requires a clean SQLite schema inventory.
const SOURCE_SCHEMA_ORACLE: &str =
    "770101f74604346ec4505a7057af157015677094219a0b0607b4f473d9a3242e";
const DESTINATION_SCHEMA_ORACLE: &str =
    "b8ae3c27a1fcb537b090df363f4f5fe72dfc0944f3be440830da3049bdac1da3";

const SOURCE_SCHEMA_OBJECTS: &[SchemaObjectSpec] = &[
    SchemaObjectSpec {
        name: "cross_owner_outbox",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "cross_owner_outbox_active_no_delete",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "cross_owner_outbox_identity_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "cross_owner_outbox_ready",
        object_type: "index",
    },
    SchemaObjectSpec {
        name: "operation_ledger",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "operation_ledger_identity_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_ledger_predecessor_retention",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_ledger_terminal_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_ledger_unsettled",
        object_type: "index",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segment_membership",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segment_membership_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segment_membership_no_delete",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segment_membership_segment_lookup",
        object_type: "index",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segments",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segments_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_segments_no_delete",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_semantics",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_semantics_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_semantics_known_on_insert",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstone_semantics_no_delete",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstones",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "operation_tombstones_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstones_no_delete",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "operation_tombstones_retired_lookup",
        object_type: "index",
    },
];

const DESTINATION_SCHEMA_OBJECTS: &[SchemaObjectSpec] = &[
    SchemaObjectSpec {
        name: "destination_operation_dedupe",
        object_type: "table",
    },
    SchemaObjectSpec {
        name: "destination_operation_dedupe_immutable",
        object_type: "trigger",
    },
    SchemaObjectSpec {
        name: "destination_operation_dedupe_no_delete",
        object_type: "trigger",
    },
];

pub(crate) async fn verify_source_schema(pool: &SqlitePool) -> Result<(), DurableOperationError> {
    verify_schema_oracle(
        pool,
        SOURCE_SCHEMA_OBJECTS,
        SOURCE_SCHEMA_DOMAIN,
        SOURCE_SCHEMA_ORACLE,
    )
    .await?;

    let rows = sqlx::query(
        "SELECT name, type FROM sqlite_schema
         WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite!_%' ESCAPE '!' AND name != '_sqlx_migrations'
         ORDER BY name",
    )
    .fetch_all(pool)
    .await
    .map_err(sqlx_error)?;
    if rows.len() != SOURCE_SCHEMA_OBJECTS.len() {
        return Err(DurableOperationError::Corrupt(format!(
            "standalone schema closed-world object count mismatch: expected {}, observed {}",
            SOURCE_SCHEMA_OBJECTS.len(),
            rows.len(),
        )));
    }
    for (row, expected) in rows.iter().zip(SOURCE_SCHEMA_OBJECTS.iter()) {
        let name: String = row.try_get("name").map_err(sqlx_error)?;
        let object_type: String = row.try_get("type").map_err(sqlx_error)?;
        if name != expected.name || object_type != expected.object_type {
            return Err(DurableOperationError::Corrupt(format!(
                "standalone schema contains unexpected object {object_type}:{name}"
            )));
        }
    }
    Ok(())
}

pub(crate) async fn verify_destination_schema(
    pool: &SqlitePool,
) -> Result<(), DurableOperationError> {
    verify_schema_oracle(
        pool,
        DESTINATION_SCHEMA_OBJECTS,
        DESTINATION_SCHEMA_DOMAIN,
        DESTINATION_SCHEMA_ORACLE,
    )
    .await
}

async fn verify_schema_oracle(
    pool: &SqlitePool,
    objects: &[SchemaObjectSpec],
    domain: &[u8],
    expected: &str,
) -> Result<(), DurableOperationError> {
    let mut bytes = domain.to_vec();
    push_part(
        &mut bytes,
        &u64::try_from(objects.len())
            .map_err(|_| DurableOperationError::Capacity)?
            .to_be_bytes(),
    );
    for object in objects {
        let row = sqlx::query("SELECT type, sql FROM sqlite_schema WHERE name = ?")
            .bind(object.name)
            .fetch_optional(pool)
            .await
            .map_err(sqlx_error)?
            .ok_or_else(|| {
                DurableOperationError::Corrupt(format!(
                    "required schema object {} is missing",
                    object.name
                ))
            })?;
        let object_type: String = row.try_get("type").map_err(sqlx_error)?;
        let sql: Option<String> = row.try_get("sql").map_err(sqlx_error)?;
        if object_type != object.object_type {
            return Err(DurableOperationError::Corrupt(format!(
                "schema object {} has type {object_type}, expected {}",
                object.name, object.object_type
            )));
        }
        let sql = sql.filter(|value| !value.is_empty()).ok_or_else(|| {
            DurableOperationError::Corrupt(format!(
                "schema object {} has no SQL definition",
                object.name
            ))
        })?;
        push_part(&mut bytes, object.name.as_bytes());
        push_part(&mut bytes, object_type.as_bytes());
        push_part(
            &mut bytes,
            sql.replace("\r\n", "\n").replace('\r', "\n").as_bytes(),
        );
    }
    let observed = Digest32::of_bytes(&bytes).to_string();
    if observed != expected {
        return Err(DurableOperationError::Corrupt(format!(
            "schema definition oracle mismatch: expected {expected}, observed {observed}"
        )));
    }
    Ok(())
}

fn push_part(bytes: &mut Vec<u8>, part: &[u8]) {
    bytes.extend_from_slice(&u64::try_from(part.len()).unwrap_or(u64::MAX).to_be_bytes());
    bytes.extend_from_slice(part);
}

fn sqlx_error(error: sqlx::Error) -> DurableOperationError {
    DurableOperationError::Unavailable(error.to_string())
}
