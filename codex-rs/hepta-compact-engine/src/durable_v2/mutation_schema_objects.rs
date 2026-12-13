//! Exact canonical schema classification; no best-effort DDL normalization.
use super::*;
use codex_state::SqliteConfig;

pub(super) type SchemaObject = (String, String, String);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum SchemaState {
    Empty,
    JournalOnly,
    OriginalActive,
    Enforced,
    EnforcedWithArchive,
}

pub(super) struct Inspection {
    pub(super) state: SchemaState,
    pub(super) expected: Vec<SchemaObject>,
}

pub(super) async fn objects(
    connection: &mut SqliteConnection,
) -> Result<Vec<SchemaObject>, DurableCompactionError> {
    Ok(sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL AND (
          name GLOB 'compaction_mutation_*' OR name GLOB 'compaction_publication_mutation*'
          OR name IN ('current_compaction_mutation_fences_v3', 'current_compaction_mutation_transaction_v4')
          OR name GLOB 'compaction_*_guard_v3' OR name GLOB 'compaction_*_guard_v4'
          OR name GLOB 'active_compaction_*_guard_v3' OR name GLOB 'active_compaction_*_guard_v4'
          OR tbl_name IN ('compaction_mutation_schema_v4', 'compaction_mutation_owners_v4',
            'compaction_mutation_keys_v4', 'compaction_mutation_fences_v4', 'compaction_publication_mutations_v4',
            'compaction_mutation_write_schema_v4', 'compaction_mutation_commit_barrier_v4',
            'compaction_mutation_transaction_v4', 'compaction_mutation_transaction_nonces_v4',
            'compaction_mutation_transaction_outbox_v4', 'compaction_mutation_fences_v3',
            'compaction_publication_mutations_v3')) ORDER BY type, name",
    ).fetch_all(&mut *connection).await?)
}

pub(super) async fn check_pragmas(
    connection: &mut SqliteConnection,
) -> Result<(), DurableCompactionError> {
    let fk: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&mut *connection)
        .await?;
    let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&mut *connection)
        .await?;
    let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
        .fetch_one(&mut *connection)
        .await?;
    if fk != 1 || recursive != 1 || synchronous != 2 {
        return Err(corrupt(
            "mutation schema requires FK, recursive triggers and FULL synchronization",
        ));
    }
    Ok(())
}

async fn reference_base(
    connection: &mut SqliteConnection,
    include_claim_guards: bool,
) -> Result<(), DurableCompactionError> {
    sqlx::raw_sql(include_str!("compaction_schema.sql"))
        .execute(&mut *connection)
        .await?;
    if include_claim_guards {
        // These three existing outbox guards share the broad mutation-name
        // selector. Compare their complete canonical definitions in the same
        // vector; never ignore an actual object only because its name is known.
        sqlx::raw_sql(include_str!("claim_recovery_schema.sql"))
            .execute(&mut *connection)
            .await?;
    }
    // Only table names are required to compile the reference trigger DDL. This
    // independent in-memory connection never executes a business-table write.
    sqlx::query("CREATE TABLE compaction_owner_fence_v2(owner_id TEXT PRIMARY KEY NOT NULL)")
        .execute(&mut *connection)
        .await?;
    sqlx::query(
        "CREATE TABLE compaction_publication_admissions_v2(owner_id TEXT, idempotency_key TEXT)",
    )
    .execute(&mut *connection)
    .await?;
    sqlx::query("CREATE TABLE compaction_nonce_reservations_v2(owner_id TEXT)")
        .execute(&mut *connection)
        .await?;
    Ok(())
}

pub(super) async fn inspect(
    connection: &mut SqliteConnection,
) -> Result<Inspection, DurableCompactionError> {
    check_pragmas(connection).await?;
    let actual = objects(connection).await?;
    let has_claim_guards = actual.iter().any(|(_, name, _)| {
        matches!(
            name.as_str(),
            "compaction_outbox_claim_protocol_guard_v3"
                | "compaction_outbox_active_claim_guard_v3"
                | "compaction_outbox_new_claim_guard_v3"
        )
    });
    let pool = SqliteConfig::open_durable_evidence_url("sqlite::memory:").await?;
    let mut reference = pool.acquire().await?;
    reference_base(&mut reference, has_claim_guards).await?;
    // Before the core store opens, a fresh or historical database can have no
    // worker-claim group. After core open the complete group is the empty
    // mutation baseline. A partial group cannot equal either full reference.
    let empty = objects(&mut reference).await?;
    sqlx::raw_sql(include_str!("mutation_journal_schema.sql"))
        .execute(&mut *reference)
        .await?;
    let journal = objects(&mut reference).await?;
    sqlx::raw_sql(include_str!("mutation_transaction_schema.sql"))
        .execute(&mut *reference)
        .await?;
    sqlx::raw_sql(include_str!("mutation_business_guards.sql"))
        .execute(&mut *reference)
        .await?;
    let enforced = objects(&mut reference).await?;
    // The archived original tables retain all columns and constraints verbatim;
    // only the old authorization view/triggers are atomically retired.
    sqlx::raw_sql(include_str!("mutation_original_v3.sql"))
        .execute(&mut *reference)
        .await?;
    sqlx::raw_sql(include_str!("mutation_original_retire.sql"))
        .execute(&mut *reference)
        .await?;
    let archived = objects(&mut reference).await?;
    reference.close().await?;
    pool.close().await;
    if actual == empty {
        return Ok(Inspection {
            state: SchemaState::Empty,
            expected: enforced,
        });
    }
    if actual == journal {
        return Ok(Inspection {
            state: SchemaState::JournalOnly,
            expected: enforced,
        });
    }
    if has_claim_guards && actual == enforced {
        return Ok(Inspection {
            state: SchemaState::Enforced,
            expected: enforced,
        });
    }
    if has_claim_guards && actual == archived {
        return Ok(Inspection {
            state: SchemaState::EnforcedWithArchive,
            expected: archived,
        });
    }
    let pool = SqliteConfig::open_durable_evidence_url("sqlite::memory:").await?;
    let mut reference = pool.acquire().await?;
    reference_base(&mut reference, has_claim_guards).await?;
    sqlx::raw_sql(include_str!("mutation_original_v3.sql"))
        .execute(&mut *reference)
        .await?;
    let original = objects(&mut reference).await?;
    reference.close().await?;
    pool.close().await;
    if actual == original {
        return Ok(Inspection {
            state: SchemaState::OriginalActive,
            expected: archived,
        });
    }
    Err(corrupt("partial, mixed or unknown mutation schema"))
}
