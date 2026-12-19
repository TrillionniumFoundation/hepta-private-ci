//! Exact canonical schema classification; no best-effort DDL normalization.
use super::*;
use codex_state::SqliteConfig;

pub(super) type SchemaObject = (String, String, String);

// The original V3 RecoveryStore::open emitted this complete lease table/index
// and one RAISE(IGNORE) trigger after MutationGuardStore::open. Keep its exact
// literal representation separate from the current three-guard protocol.
const ORIGINAL_CLAIM_SCHEMA_V3: &str = r#"
CREATE TABLE IF NOT EXISTS compaction_outbox_claim_leases_v3 (
    owner_id TEXT NOT NULL,
    event_id TEXT NOT NULL CHECK (length(event_id) = 64),
    worker_id TEXT NOT NULL CHECK (length(trim(worker_id)) BETWEEN 1 AND 128),
    claim_token_digest TEXT NOT NULL CHECK (length(claim_token_digest) = 64),
    lease_epoch INTEGER NOT NULL CHECK (lease_epoch > 0),
    claim_deadline_unix_seconds INTEGER NOT NULL CHECK (claim_deadline_unix_seconds > 0),
    claimed_at_unix_seconds INTEGER NOT NULL CHECK (claimed_at_unix_seconds >= 0),
    completed_at_unix_seconds INTEGER,
    state TEXT NOT NULL CHECK (state IN ('claimed', 'completed', 'abandoned', 'quarantined')),
    PRIMARY KEY (owner_id, event_id),
    UNIQUE (owner_id, claim_token_digest),
    FOREIGN KEY (owner_id, event_id)
      REFERENCES compaction_outbox(owner_id, event_id) ON DELETE RESTRICT
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS compaction_outbox_claim_deadline_v3
  ON compaction_outbox_claim_leases_v3(
      owner_id, state, claim_deadline_unix_seconds, event_id
  );

-- Legacy read paths used to reset every claimed outbox row. Once a V3 claim
-- lease exists, such a reset is ignored. The recovery owner first moves an
-- expired/old-generation lease to `abandoned` in its own transaction and only
-- then requeues the outbox row.
CREATE TRIGGER IF NOT EXISTS compaction_outbox_active_claim_guard_v3
BEFORE UPDATE OF state, claim_token ON compaction_outbox
WHEN OLD.state = 'claimed'
 AND NEW.state = 'pending'
 AND EXISTS (
     SELECT 1
       FROM compaction_outbox_claim_leases_v3 AS lease
      WHERE lease.owner_id = OLD.owner_id
        AND lease.event_id = OLD.event_id
        AND lease.state = 'claimed'
 )
BEGIN
    SELECT RAISE(IGNORE);
END;
"#;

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

async fn original_claim_objects(
    connection: &mut SqliteConnection,
) -> Result<Vec<SchemaObject>, DurableCompactionError> {
    Ok(sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL AND (
          name IN ('compaction_outbox_claim_leases_v3',
                   'compaction_outbox_claim_deadline_v3',
                   'compaction_outbox_active_claim_guard_v3')
          OR tbl_name = 'compaction_outbox_claim_leases_v3') ORDER BY type, name",
    )
    .fetch_all(&mut *connection)
    .await?)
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
    // Only the complete OriginalActive shape can use the historical single
    // guard. Empty, JournalOnly and enforced databases still compare against
    // the unchanged current full-group references above.
    let original_claim_guard_only = actual
        .iter()
        .any(|(_, name, _)| name == "compaction_outbox_active_claim_guard_v3")
        && !actual.iter().any(|(_, name, _)| {
            matches!(
                name.as_str(),
                "compaction_outbox_claim_protocol_guard_v3"
                    | "compaction_outbox_new_claim_guard_v3"
            )
        });
    let pool = SqliteConfig::open_durable_evidence_url("sqlite::memory:").await?;
    let mut reference = pool.acquire().await?;
    reference_base(
        &mut reference,
        has_claim_guards && !original_claim_guard_only,
    )
    .await?;
    let original_claim_reference = if original_claim_guard_only {
        sqlx::raw_sql(ORIGINAL_CLAIM_SCHEMA_V3)
            .execute(&mut *reference)
            .await?;
        Some(original_claim_objects(&mut reference).await?)
    } else {
        None
    };
    sqlx::raw_sql(include_str!("mutation_original_v3.sql"))
        .execute(&mut *reference)
        .await?;
    let original = objects(&mut reference).await?;
    reference.close().await?;
    pool.close().await;
    if actual == original {
        if let Some(expected_claims) = original_claim_reference
            && original_claim_objects(connection).await? != expected_claims
        {
            return Err(corrupt("partial, mixed or unknown original claim schema"));
        }
        return Ok(Inspection {
            state: SchemaState::OriginalActive,
            expected: archived,
        });
    }
    Err(corrupt("partial, mixed or unknown mutation schema"))
}
