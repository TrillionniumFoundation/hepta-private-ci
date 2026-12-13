//! Reopen a separate database containing genuine signed business facts and
//! the pre-journal schema. No journal trigger is disabled to fabricate legacy.

use super::*;
use crate::durable_v2::durable::DurableCompactionStoreV1;

struct OriginalDatabase {
    _directory: TempDir,
    url: String,
    pool: SqlitePool,
}

async fn copy_original_facts(fixture: &Fixture) -> OriginalDatabase {
    let directory = TempDir::new().expect("independent pre-journal database");
    let path = directory.path().join("original.db");
    let url = format!("sqlite://{}", path.display());
    // This unchanged lower-level opener installs the original artifact and
    // outbox schema, not the new upper-level mutation journal.
    let store = DurableCompactionStoreV1::open(&url, fixture.owner.owner_id())
        .await
        .expect("original FULL schema");
    drop(store);
    let pool = open_pool(&url)
        .await
        .expect("private FULL original owner pool");
    let mut connection = pool.acquire().await.expect("one fixture connection");
    sqlx::raw_sql(FENCE_SCHEMA)
        .execute(&mut *connection)
        .await
        .expect("unchanged original owner schema");
    sqlx::query("ATTACH DATABASE ? AS original_facts")
        .bind(format!(
            "file:{}?mode=ro",
            fixture.directory.path().join("journal.db").display()
        ))
        .execute(&mut *connection)
        .await
        .expect("read-only genuine original facts");
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *connection)
        .await
        .expect("atomic original copy");
    // Every column of every original artifact/admission table is copied. The
    // source artifacts were actually signed and published by this test's owner.
    sqlx::raw_sql(
        "INSERT INTO compaction_trust_registry SELECT * FROM original_facts.compaction_trust_registry;
         INSERT INTO compaction_payloads SELECT * FROM original_facts.compaction_payloads;
         INSERT INTO compaction_candidates SELECT * FROM original_facts.compaction_candidates;
         INSERT INTO compaction_evaluations SELECT * FROM original_facts.compaction_evaluations;
         INSERT INTO compaction_proofs SELECT * FROM original_facts.compaction_proofs;
         INSERT INTO compaction_checkpoints SELECT * FROM original_facts.compaction_checkpoints;
         INSERT INTO active_compaction_checkpoint SELECT * FROM original_facts.active_compaction_checkpoint;
         INSERT INTO compaction_checkpoint_revocations SELECT * FROM original_facts.compaction_checkpoint_revocations;
         INSERT INTO compaction_outbox SELECT * FROM original_facts.compaction_outbox;
         INSERT INTO compaction_owner_fence_v2 SELECT * FROM original_facts.compaction_owner_fence_v2;
         INSERT INTO compaction_manifest_log_v2 SELECT * FROM original_facts.compaction_manifest_log_v2;
         INSERT INTO active_compaction_manifest_v2 SELECT * FROM original_facts.active_compaction_manifest_v2;
         INSERT INTO compaction_nonce_reservations_v2 SELECT * FROM original_facts.compaction_nonce_reservations_v2;
         INSERT INTO compaction_publication_admissions_v2 SELECT * FROM original_facts.compaction_publication_admissions_v2;",
    ).execute(&mut *connection).await.expect("all exact historical columns with ordinary constraints");
    sqlx::query("COMMIT")
        .execute(&mut *connection)
        .await
        .expect("persist original facts");
    sqlx::query("DETACH DATABASE original_facts")
        .execute(&mut *connection)
        .await
        .expect("detach read-only source");
    drop(connection);
    let journal_objects: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name GLOB 'compaction_mutation_*'
         OR name GLOB 'compaction_publication_mutation*'",
    )
    .fetch_one(&pool)
    .await
    .expect("original schema inspection");
    assert_eq!(journal_objects, 0);
    assert_eq!(
        admission_image(&pool).await,
        admission_image(fixture.pool()).await
    );
    OriginalDatabase {
        _directory: directory,
        url,
        pool,
    }
}

#[tokio::test]
async fn genuine_legacy_terminal_replay_preserves_original_columns_and_never_adopts() {
    let fixture = Fixture::new().await;
    let receipt = fixture.publish(KEY).await;
    let original = copy_original_facts(&fixture).await;
    let admission = admission_image(&original.pool).await;
    let reopened = fixture.reopen(&original.url).await;
    let classified: (i64, String, i64) = sqlx::query_as(
        "SELECT origin_version, management, legacy_terminal_at_unix_seconds
         FROM compaction_mutation_keys_v4 WHERE owner_id = ? AND operation_id = ?",
    )
    .bind(fixture.owner.owner_id())
    .bind(KEY)
    .fetch_one(&original.pool)
    .await
    .expect("explicit legacy terminal provenance");
    assert_eq!(classified, (2, "legacy".to_owned(), NOW as i64));
    let before = journal_image(&original.pool).await;
    assert!(before.attempts.is_empty());
    assert!(before.publications.is_empty());
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    let repeated = reopened
        .publish_verified_checkpoint_with_clock(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            &fixture.clock,
        )
        .await
        .expect("reverify original signature and read-only terminal effect");
    assert_eq!(repeated.publication_digest, receipt.publication_digest);
    assert_eq!(journal_image(&original.pool).await, before);
    assert_eq!(admission_image(&original.pool).await, admission);
}

#[tokio::test]
async fn genuine_legacy_artifact_is_adopted_only_after_exact_signed_reconstruction() {
    let fixture = Fixture::new().await;
    let receipt = fixture.artifact().await;
    let original = copy_original_facts(&fixture).await;
    let reopened = fixture.reopen(&original.url).await;
    let before = journal_image(&original.pool).await;
    assert!(before.attempts.is_empty());
    assert_eq!(
        reopened
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("read-only historical query"),
        CompactionOperationStatusV1::CommittedUnfinalized {
            checkpoint_digest: fixture.checkpoint(),
            publication_digest: receipt.publication_digest,
        }
    );
    assert_eq!(
        journal_image(&original.pool).await,
        before,
        "query does not adopt a legacy key"
    );
    let selected = reopened
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 1)
        .await
        .expect("real signed artifact recovery")
        .expect("actual original checkpoint");
    assert_eq!(selected.checkpoint_digest(), fixture.checkpoint());
    let adopted: (i64, String, Option<i64>, String, i64) = sqlx::query_as(
        "SELECT k.origin_version, k.management, k.legacy_terminal_at_unix_seconds,
                f.state, f.committed_at_unix_seconds
         FROM compaction_mutation_keys_v4 k JOIN compaction_mutation_fences_v4 f
           ON f.owner_id = k.owner_id AND f.operation_id = k.operation_id
         WHERE k.owner_id = ? AND k.operation_id = ?",
    )
    .bind(fixture.owner.owner_id())
    .bind(KEY)
    .fetch_one(&original.pool)
    .await
    .expect("one adopted exact journal");
    assert_eq!(
        adopted,
        (
            2,
            "managed".to_owned(),
            None,
            "committed".to_owned(),
            (NOW + 1) as i64
        )
    );
    assert_eq!(journal_image(&original.pool).await.publications.len(), 1);
}

#[tokio::test]
async fn legacy_pending_without_artifact_stays_legacy_after_read_only_query() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let original = copy_original_facts(&fixture).await;
    let reopened = fixture.reopen(&original.url).await;
    let before = journal_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    assert!(before.attempts.is_empty());
    assert_eq!(
        reopened
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("uncommitted old reservation"),
        CompactionOperationStatusV1::Reserved {
            checkpoint_digest: fixture.checkpoint()
        }
    );
    assert_eq!(journal_image(&original.pool).await, before);
    assert_eq!(admission_image(&original.pool).await, admission);
}

#[tokio::test]
async fn invalid_original_terminal_columns_roll_back_the_entire_journal_migration() {
    let fixture = Fixture::new().await;
    fixture.reserve().await;
    let original = copy_original_facts(&fixture).await;
    // The old schema allowed this inconsistent pair. Keep that actual old row
    // as the migration input; do not disable any new trigger or CHECK.
    sqlx::query(
        "UPDATE compaction_publication_admissions_v2 SET committed_at_unix_seconds = ?
         WHERE owner_id = ? AND idempotency_key = ? AND state = 'reserved'",
    )
    .bind(NOW as i64)
    .bind(fixture.owner.owner_id())
    .bind(KEY)
    .execute(&original.pool)
    .await
    .expect("old schema permits inconsistent terminal metadata");
    let before = admission_image(&original.pool).await;
    let rejected = PublicCoordinator::open(
        &original.url,
        fixture.owner.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        &fixture.trust.manifest_bytes,
        "lease:journal",
        /*lease_epoch*/ 1,
        LEASE_EXPIRES,
        NOW + 1,
    )
    .await;
    assert!(matches!(
        rejected,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        ))
    ));
    assert_eq!(admission_image(&original.pool).await, before);
    let installed: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name GLOB 'compaction_mutation_*'
         OR name GLOB 'compaction_publication_mutation*'",
    )
    .fetch_one(&original.pool)
    .await
    .expect("failed migration schema");
    assert_eq!(
        installed, 0,
        "no partial marker, key, journal or trigger may survive"
    );
}

#[path = "mutation_original_tests.rs"]
mod original;
