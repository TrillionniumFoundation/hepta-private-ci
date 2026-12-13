//! Versioned, fail-closed enrollment of the private operation journal.

use super::*;
use codex_state::SqliteConfig;

type SchemaObject = (String, String, String);

struct SchemaInspection {
    installed: bool,
    expected: Vec<SchemaObject>,
}

async fn objects(
    connection: &mut SqliteConnection,
) -> Result<Vec<SchemaObject>, DurableCompactionError> {
    Ok(sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL
         AND (name GLOB 'compaction_mutation_*' OR name GLOB 'compaction_publication_mutation*'
              OR name = 'current_compaction_mutation_fences_v3'
              OR tbl_name IN ('compaction_mutation_schema_v4', 'compaction_mutation_owners_v4',
                             'compaction_mutation_keys_v4', 'compaction_mutation_fences_v4',
                             'compaction_publication_mutations_v4')) ORDER BY type, name",
    )
    .fetch_all(&mut *connection)
    .await?)
}

pub(in crate::durable_v2) async fn reject_original_v3(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let original: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM sqlite_schema WHERE name IN (
          'compaction_mutation_fences_v3', 'compaction_publication_mutations_v3',
          'current_compaction_mutation_fences_v3', 'compaction_mutation_fence_identity_v3',
          'compaction_mutation_fence_no_delete_v3', 'compaction_publication_mutation_no_update_v3',
          'compaction_publication_mutation_no_delete_v3', 'compaction_admission_insert_guard_v3',
          'compaction_admission_commit_guard_v3', 'compaction_admission_release_guard_v3',
          'compaction_trust_insert_guard_v3', 'compaction_payload_insert_guard_v3',
          'compaction_candidate_insert_guard_v3', 'compaction_evaluation_insert_guard_v3',
          'compaction_proof_insert_guard_v3', 'compaction_checkpoint_insert_guard_v3',
          'active_compaction_checkpoint_insert_guard_v3', 'active_compaction_checkpoint_update_guard_v3',
          'compaction_published_outbox_insert_guard_v3', 'compaction_revocation_insert_guard_v3',
          'compaction_revocation_outbox_insert_guard_v3'))",
    ).fetch_one(&mut *connection).await?;
    if original {
        // The eventual V3 importer must replace its write guards atomically
        // with complete transaction-local authorization. Never drop them here.
        return Err(corrupt(
            "original mutation V3 requires the coupled transaction-guard migration",
        ));
    }
    Ok(())
}

async fn checked_schema(
    connection: &mut SqliteConnection,
) -> Result<SchemaInspection, DurableCompactionError> {
    reject_original_v3(connection).await?;
    let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&mut *connection)
        .await?;
    let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&mut *connection)
        .await?;
    if foreign_keys != 1 || recursive != 1 {
        return Err(corrupt(
            "mutation journal requires FK and recursive trigger enforcement",
        ));
    }
    let before = objects(connection).await?;
    let expected_pool = SqliteConfig::open_durable_evidence_url("sqlite::memory:").await?;
    let mut expected = expected_pool.acquire().await?;
    sqlx::query("CREATE TABLE compaction_owner_fence_v2(owner_id TEXT PRIMARY KEY NOT NULL)")
        .execute(&mut *expected)
        .await?;
    sqlx::raw_sql(include_str!("mutation_journal_schema.sql"))
        .execute(&mut *expected)
        .await?;
    let expected_objects = objects(&mut expected).await?;
    expected.close().await?;
    expected_pool.close().await;
    if !before.is_empty() && before != expected_objects {
        return Err(corrupt("partial or unknown mutation journal schema"));
    }
    if !before.is_empty() {
        check_version_and_relations(connection).await?;
    }
    Ok(SchemaInspection {
        installed: !before.is_empty(),
        expected: expected_objects,
    })
}

pub(in crate::durable_v2) async fn preflight(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    // Reject an unknown or damaged installed journal before the first schema
    // transaction writes any related owner or recovery metadata.
    checked_schema(connection).await?;
    Ok(())
}

pub(in crate::durable_v2) async fn migrate(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let inspection = checked_schema(connection).await?;
    if !inspection.installed {
        sqlx::raw_sql(include_str!("mutation_journal_schema.sql"))
            .execute(&mut *connection)
            .await?;
        sqlx::query(
            "INSERT INTO compaction_mutation_schema_v4(singleton, schema_version) VALUES (1, 4)",
        )
        .execute(&mut *connection)
        .await?;
        sqlx::query(
            "INSERT INTO compaction_mutation_owners_v4(owner_id, protocol_version)
             SELECT owner_id, 4 FROM compaction_owner_fence_v2 ORDER BY owner_id",
        )
        .execute(&mut *connection)
        .await?;
        classify_original_keys(connection).await?;
    }
    if objects(connection).await? != inspection.expected {
        return Err(corrupt(
            "mutation journal schema differs from its complete version",
        ));
    }
    check_version_and_relations(connection).await
}

async fn check_version_and_relations(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let versions: Vec<(i64, i64)> =
        sqlx::query_as("SELECT singleton, schema_version FROM compaction_mutation_schema_v4")
            .fetch_all(&mut *connection)
            .await?;
    if versions != vec![(1, 4)] {
        return Err(corrupt("mutation journal version row is absent or invalid"));
    }
    let foreign = sqlx::query("PRAGMA foreign_key_check")
        .fetch_all(&mut *connection)
        .await?;
    if !foreign.is_empty() {
        return Err(corrupt("mutation migration found a broken foreign key"));
    }
    Ok(())
}

pub(in crate::durable_v2) struct OwnerEnrollmentV4 {
    owner: String,
    absent: bool,
}

pub(in crate::durable_v2) async fn observe_owner(
    connection: &mut SqliteConnection,
    owner: &str,
) -> Result<OwnerEnrollmentV4, DurableCompactionError> {
    let exists: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_owner_fence_v2 WHERE owner_id = ?)",
    )
    .bind(owner)
    .fetch_one(&mut *connection)
    .await?;
    if exists {
        require_owner(connection, owner).await?;
    }
    Ok(OwnerEnrollmentV4 {
        owner: owner.to_owned(),
        absent: !exists,
    })
}

pub(in crate::durable_v2) async fn enroll_new_owner(
    connection: &mut SqliteConnection,
    original: OwnerEnrollmentV4,
) -> Result<(), DurableCompactionError> {
    if original.absent {
        sqlx::query(
            "INSERT INTO compaction_mutation_owners_v4(owner_id, protocol_version) VALUES (?, 4)",
        )
        .bind(&original.owner)
        .execute(&mut *connection)
        .await?;
    }
    require_owner(connection, &original.owner).await
}

async fn insert_legacy(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
    terminal: Option<u64>,
) -> Result<(), DurableCompactionError> {
    identity.validate()?;
    sqlx::query(
        "INSERT INTO compaction_mutation_keys_v4
         (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
          origin_version, management, legacy_terminal_at_unix_seconds, journal_owner_id, journal_operation_id)
         VALUES (?, ?, ?, ?, ?, 2, 'legacy', ?, NULL, NULL)",
    ).bind(&identity.owner).bind(&identity.operation).bind(identity.kind.label())
        .bind(identity.target.to_string()).bind(identity.auxiliary.to_string())
        .bind(terminal.map(integer).transpose()?).execute(&mut *connection).await?;
    Ok(())
}

async fn classify_original_keys(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    // This one-time classification records provenance, not a successful
    // artifact verification. Product replay/recovery still verifies the fact.
    let admissions = sqlx::query(
        "SELECT a.owner_id, a.idempotency_key, a.checkpoint_digest, a.request_digest,
                a.state, a.publication_digest, a.committed_at_unix_seconds, a.released_at_unix_seconds
         FROM compaction_publication_admissions_v2 a
         JOIN compaction_owner_fence_v2 f ON f.owner_id = a.owner_id
         ORDER BY a.owner_id, a.idempotency_key",
    ).fetch_all(&mut *connection).await?;
    for row in admissions {
        let identity = OperationIdentityV4 {
            owner: row.try_get("owner_id")?,
            operation: row.try_get("idempotency_key")?,
            kind: Kind::Publish,
            target: digest(row.try_get("checkpoint_digest")?)?,
            auxiliary: digest(row.try_get("request_digest")?)?,
        };
        let terminal: Option<i64> = row.try_get("committed_at_unix_seconds")?;
        let released: Option<i64> = row.try_get("released_at_unix_seconds")?;
        let publication: Option<String> = row.try_get("publication_digest")?;
        let state: &str = row.try_get("state")?;
        match state {
            "reserved" if terminal.is_none() && released.is_none() && publication.is_none() => {}
            "committed"
                if terminal.is_some_and(|time| time >= 0)
                    && released.is_none_or(|time| time >= 0)
                    && publication.is_some() =>
            {
                digest(
                    publication
                        .as_deref()
                        .ok_or_else(|| corrupt("legacy publication is absent"))?,
                )?;
            }
            _ => {
                return Err(corrupt(
                    "legacy admission has inconsistent terminal metadata",
                ));
            }
        }
        insert_legacy(
            connection,
            &identity,
            terminal.map(nonnegative).transpose()?,
        )
        .await?;
        if let Some(released) = released {
            insert_legacy(
                connection,
                &OperationIdentityV4::release(&identity.owner, identity.target),
                Some(nonnegative(released)?),
            )
            .await?;
        }
    }
    let revocations = sqlx::query(
        "SELECT r.owner_id, r.checkpoint_digest, r.reason_digest, r.revoked_at_unix_seconds
         FROM compaction_checkpoint_revocations r
         JOIN compaction_owner_fence_v2 f ON f.owner_id = r.owner_id
         ORDER BY r.owner_id, r.checkpoint_digest",
    )
    .fetch_all(&mut *connection)
    .await?;
    for row in revocations {
        let owner: &str = row.try_get("owner_id")?;
        let checkpoint = digest(row.try_get("checkpoint_digest")?)?;
        let reason = digest(row.try_get("reason_digest")?)?;
        let at = nonnegative(row.try_get("revoked_at_unix_seconds")?)?;
        insert_legacy(
            connection,
            &OperationIdentityV4::revocation(owner, checkpoint, reason, at),
            Some(at),
        )
        .await?;
    }
    Ok(())
}
