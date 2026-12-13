//! The actual original RecoveryStore schema is created in a separate FULL
//! database. No current guard is removed to manufacture the accepted input.

use super::*;
use crate::durable_v2::mutation_journal::schema_state_for_test;

// Verbatim original RecoveryStore literal, including the four admission-recovery
// objects that the real original opener creates before/after its claim group.
const ORIGINAL_RECOVERY_SCHEMA: &str = r#"
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS compaction_admission_recovery_v3 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    recovery_state TEXT NOT NULL CHECK (
        recovery_state IN (
            'no-artifact',
            'committed-unfinalized',
            'indeterminate',
            'terminal-failure',
            'quarantined',
            'committed'
        )
    ),
    observed_publication_digest TEXT CHECK (
        observed_publication_digest IS NULL OR length(observed_publication_digest) = 64
    ),
    detail_digest TEXT NOT NULL CHECK (length(detail_digest) = 64),
    observation_revision INTEGER NOT NULL CHECK (observation_revision > 0),
    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, idempotency_key),
    FOREIGN KEY (owner_id, idempotency_key)
      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)
      ON DELETE RESTRICT
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS compaction_admission_recovery_state_v3
  ON compaction_admission_recovery_v3(
      owner_id, recovery_state, observed_at_unix_seconds, idempotency_key
  );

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

CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_identity_v3
BEFORE UPDATE ON compaction_admission_recovery_v3
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.idempotency_key != OLD.idempotency_key
 OR NEW.checkpoint_digest != OLD.checkpoint_digest
 OR NEW.observation_revision <= OLD.observation_revision
BEGIN
    SELECT RAISE(ABORT, 'compaction admission recovery identity/revision is invalid');
END;

CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_no_delete_v3
BEFORE DELETE ON compaction_admission_recovery_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction admission recovery history is append-only');
END;
"#;

async fn copy_original_claim_facts(fixture: &Fixture) -> OriginalDatabase {
    let directory = TempDir::new().expect("independent original V3 claim database");
    let path = directory.path().join("original-claims.db");
    let url = format!("sqlite://{}", path.display());
    let pool = open_pool(&url)
        .await
        .expect("private FULL original connection");
    let mut connection = pool.acquire().await.expect("one original connection");
    let mut transaction = connection
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("atomic original schema and facts");
    sqlx::raw_sql(include_str!("compaction_schema.sql"))
        .execute(&mut *transaction)
        .await
        .expect("unchanged original artifact and outbox schema");
    sqlx::raw_sql(FENCE_SCHEMA)
        .execute(&mut *transaction)
        .await
        .expect("unchanged original owner metadata");
    sqlx::raw_sql(ORIGINAL_RECOVERY_SCHEMA)
        .execute(&mut *transaction)
        .await
        .expect("all seven exact original recovery objects");
    sqlx::query("ATTACH DATABASE ? AS signed_source")
        .bind(format!(
            "file:{}?mode=ro",
            fixture.directory.path().join("journal.db").display()
        ))
        .execute(&mut *transaction)
        .await
        .expect("read-only genuine signed source");
    sqlx::raw_sql(
        "INSERT INTO compaction_trust_registry SELECT * FROM signed_source.compaction_trust_registry;
         INSERT INTO compaction_payloads SELECT * FROM signed_source.compaction_payloads;
         INSERT INTO compaction_candidates SELECT * FROM signed_source.compaction_candidates;
         INSERT INTO compaction_evaluations SELECT * FROM signed_source.compaction_evaluations;
         INSERT INTO compaction_proofs SELECT * FROM signed_source.compaction_proofs;
         INSERT INTO compaction_checkpoints SELECT * FROM signed_source.compaction_checkpoints;
         INSERT INTO active_compaction_checkpoint SELECT * FROM signed_source.active_compaction_checkpoint;
         INSERT INTO compaction_checkpoint_revocations SELECT * FROM signed_source.compaction_checkpoint_revocations;
         INSERT INTO compaction_outbox
             (owner_id, event_id, publication_digest, event_kind, payload, payload_digest,
              state, attempt_count, claim_token, next_attempt_at_unix_seconds,
              created_at_unix_seconds, delivered_at_unix_seconds, terminal_error_digest)
           SELECT owner_id, event_id, publication_digest, event_kind, payload, payload_digest,
                  state, attempt_count, claim_token, next_attempt_at_unix_seconds,
                  created_at_unix_seconds, delivered_at_unix_seconds, terminal_error_digest
             FROM signed_source.compaction_outbox;
         INSERT INTO compaction_outbox_claim_leases_v3
             (owner_id, event_id, worker_id, claim_token_digest, lease_epoch,
              claim_deadline_unix_seconds, claimed_at_unix_seconds, completed_at_unix_seconds, state)
           SELECT owner_id, event_id, worker_id, claim_token_digest, lease_epoch,
                  claim_deadline_unix_seconds, claimed_at_unix_seconds, completed_at_unix_seconds, state
             FROM signed_source.compaction_outbox_claim_leases_v3;
         INSERT INTO compaction_owner_fence_v2 SELECT * FROM signed_source.compaction_owner_fence_v2;
         INSERT INTO compaction_manifest_log_v2 SELECT * FROM signed_source.compaction_manifest_log_v2;
         INSERT INTO active_compaction_manifest_v2 SELECT * FROM signed_source.active_compaction_manifest_v2;
         INSERT INTO compaction_nonce_reservations_v2 SELECT * FROM signed_source.compaction_nonce_reservations_v2;
         INSERT INTO compaction_publication_admissions_v2 SELECT * FROM signed_source.compaction_publication_admissions_v2;",
    )
    .execute(&mut *transaction)
    .await
    .expect("all original signed facts and nine lease columns");
    transaction.commit().await.expect("persist original facts");
    sqlx::query("DETACH DATABASE signed_source")
        .execute(&mut *connection)
        .await
        .expect("detach read-only source");
    drop(connection);
    let columns: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM pragma_table_info('compaction_outbox')
         WHERE name = 'claim_protocol_version'",
    )
    .fetch_one(&pool)
    .await
    .expect("original schema has no protocol marker");
    assert_eq!(columns, 0);
    assert_eq!(
        admission_image(&pool).await,
        admission_image(fixture.pool()).await
    );
    assert_eq!(claim_image(&pool).await, claim_image(fixture.pool()).await);
    assert_eq!(
        original_outbox_image(&pool).await,
        original_outbox_image(fixture.pool()).await
    );
    OriginalDatabase {
        _directory: directory,
        url,
        pool,
    }
}

async fn claim_image(pool: &SqlitePool) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_array(owner_id, event_id, worker_id, claim_token_digest,
                lease_epoch, claim_deadline_unix_seconds, claimed_at_unix_seconds,
                completed_at_unix_seconds, state)
         FROM compaction_outbox_claim_leases_v3 ORDER BY owner_id, event_id",
    )
    .fetch_all(pool)
    .await
    .expect("all nine original claim columns")
}

async fn original_outbox_image(pool: &SqlitePool) -> Vec<String> {
    sqlx::query_scalar(
        "SELECT json_array(owner_id, event_id, publication_digest, event_kind,
                hex(payload), payload_digest, state, attempt_count, claim_token,
                next_attempt_at_unix_seconds, created_at_unix_seconds,
                delivered_at_unix_seconds, terminal_error_digest)
         FROM compaction_outbox ORDER BY owner_id, event_id",
    )
    .fetch_all(pool)
    .await
    .expect("all thirteen original outbox columns")
}

async fn current_claim_guards(pool: &SqlitePool) -> Vec<(String, String, String)> {
    sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema
         WHERE name IN ('compaction_outbox_claim_protocol_guard_v3',
                        'compaction_outbox_active_claim_guard_v3',
                        'compaction_outbox_new_claim_guard_v3')
         ORDER BY type, name",
    )
    .fetch_all(pool)
    .await
    .expect("complete current claim guard definitions")
}

#[tokio::test]
async fn original_single_claim_guard_migrates_through_public_open_without_rewriting_history() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    let event = fixture
        .owner
        .claim_next_outbox(NOW + 1, "original-claim-token")
        .await
        .expect("real claimed publication")
        .expect("one publication event");
    let original = copy_original_claim_facts(&fixture).await;
    install_original_metadata(&original, &fixture, /*prepared*/ false).await;
    let archived = original_journal_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    let claims = claim_image(&original.pool).await;
    let outbox = original_outbox_image(&original.pool).await;
    assert_eq!(claims.len(), 1);
    assert_eq!(current_claim_guards(&original.pool).await.len(), 1);
    let mut connection = original
        .pool
        .acquire()
        .await
        .expect("inspect original input");
    assert_eq!(
        schema_state_for_test(&mut connection)
            .await
            .expect("complete original mutation and claim definitions"),
        "OriginalActive",
    );
    drop(connection);

    let reopened = open_result(&original, &fixture)
        .await
        .expect("real claim migration before original mutation import");
    assert_eq!(original_journal_image(&original.pool).await, archived);
    let migrated = journal_image(&original.pool).await;
    assert_eq!(migrated.attempts, archived.attempts);
    assert_eq!(migrated.publications, archived.publications);
    assert_eq!(admission_image(&original.pool).await, admission);
    assert_eq!(claim_image(&original.pool).await, claims);
    assert_eq!(original_outbox_image(&original.pool).await, outbox);
    assert_eq!(
        current_claim_guards(&original.pool).await,
        current_claim_guards(fixture.pool()).await,
    );
    let protocol: i64 = sqlx::query_scalar(
        "SELECT claim_protocol_version FROM compaction_outbox WHERE owner_id = ? AND event_id = ?",
    )
    .bind(fixture.owner.owner_id())
    .bind(event.event_id.to_string())
    .fetch_one(&original.pool)
    .await
    .expect("existing original lease is explicitly managed");
    assert_eq!(protocol, 3);
    let mut connection = original
        .pool
        .acquire()
        .await
        .expect("inspect migrated state");
    assert_eq!(
        schema_state_for_test(&mut connection)
            .await
            .expect("complete current guards and original immutable archive"),
        "EnforcedWithArchive",
    );
    drop(connection);
    reopened
        .complete_outbox(&event, NOW + 2)
        .await
        .expect("same full original claim completes under the current owner");
    assert_eq!(original_journal_image(&original.pool).await, archived);
    assert_eq!(admission_image(&original.pool).await, admission);
}

#[tokio::test]
async fn original_single_claim_guard_rejects_unknown_body_or_missing_lease_index_without_writes() {
    for missing_index in [false, true] {
        let fixture = Fixture::new().await;
        fixture.publish(KEY).await;
        fixture
            .owner
            .claim_next_outbox(NOW + 1, "original-claim-token")
            .await
            .expect("actual claim")
            .expect("one event");
        let original = copy_original_claim_facts(&fixture).await;
        install_original_metadata(&original, &fixture, /*prepared*/ false).await;
        if missing_index {
            sqlx::query("DROP INDEX compaction_outbox_claim_deadline_v3")
                .execute(&original.pool)
                .await
                .expect("missing original index input");
        } else {
            sqlx::raw_sql(
                "DROP TRIGGER compaction_outbox_active_claim_guard_v3;
                 CREATE TRIGGER compaction_outbox_active_claim_guard_v3
                 BEFORE UPDATE OF state, claim_token ON compaction_outbox
                 BEGIN SELECT RAISE(IGNORE); END;",
            )
            .execute(&original.pool)
            .await
            .expect("same name with an unknown full definition");
        }
        let schema = original_schema_image(&original.pool).await;
        let archived = original_journal_image(&original.pool).await;
        let admission = admission_image(&original.pool).await;
        let claims = claim_image(&original.pool).await;
        let outbox = original_outbox_image(&original.pool).await;
        assert!(matches!(
            open_result(&original, &fixture).await,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Corrupt(_)
            ))
        ));
        assert_eq!(original_schema_image(&original.pool).await, schema);
        assert_eq!(original_journal_image(&original.pool).await, archived);
        assert_eq!(admission_image(&original.pool).await, admission);
        assert_eq!(claim_image(&original.pool).await, claims);
        assert_eq!(original_outbox_image(&original.pool).await, outbox);
    }
}

#[tokio::test]
async fn original_single_claim_guard_is_not_an_alternate_journal_only_protocol() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    let original = copy_original_claim_facts(&fixture).await;
    sqlx::raw_sql(include_str!("mutation_journal_schema.sql"))
        .execute(&original.pool)
        .await
        .expect("unsupported mixed journal-only input");
    let schema = original_schema_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    let claims = claim_image(&original.pool).await;
    let outbox = original_outbox_image(&original.pool).await;
    assert!(matches!(
        open_result(&original, &fixture).await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        ))
    ));
    assert_eq!(original_schema_image(&original.pool).await, schema);
    assert_eq!(admission_image(&original.pool).await, admission);
    assert_eq!(claim_image(&original.pool).await, claims);
    assert_eq!(original_outbox_image(&original.pool).await, outbox);
}
