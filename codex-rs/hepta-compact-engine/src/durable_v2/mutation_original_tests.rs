//! Real pre-upgrade databases retain the exact original V3 DDL and ordinary
//! signed business facts. No historical generator or mutation driver runs.

use super::*;
use sqlx::Connection;

#[derive(Debug, Eq, PartialEq)]
struct OriginalJournalImage {
    attempts: Vec<String>,
    publications: Vec<String>,
}

async fn original_journal_image(pool: &SqlitePool) -> OriginalJournalImage {
    OriginalJournalImage {
        attempts: sqlx::query_scalar(
            "SELECT json_array(owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                    root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
                    execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
             FROM compaction_mutation_fences_v3 ORDER BY owner_id, operation_id",
        ).fetch_all(pool).await.expect("all thirteen original V3 journal columns"),
        publications: sqlx::query_scalar(
            "SELECT json_array(owner_id, idempotency_key, request_digest, archive_digest, scope_id, purpose_id,
                    generation, payload_digest, candidate_digest, evaluation_digest, proof_digest, checkpoint_digest,
                    selector_key_id, selector_trust_epoch, generator_key_id, generator_trust_epoch,
                    tokenizer_key_id, tokenizer_trust_epoch, evaluator_key_id, evaluator_trust_epoch,
                    retain_source_until_unix_seconds)
             FROM compaction_publication_mutations_v3 ORDER BY owner_id, idempotency_key",
        ).fetch_all(pool).await.expect("all twenty-one original V3 publication columns"),
    }
}

async fn install_original_metadata(original: &OriginalDatabase, fixture: &Fixture, prepared: bool) {
    let mut connection = original
        .pool
        .acquire()
        .await
        .expect("independent original connection");
    sqlx::query("ATTACH DATABASE ? AS signed_source")
        .bind(format!(
            "file:{}?mode=ro",
            fixture.directory.path().join("journal.db").display()
        ))
        .execute(&mut *connection)
        .await
        .expect("read-only actual signed source");
    let mut transaction = connection
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("atomic original metadata setup");
    sqlx::raw_sql(include_str!("mutation_original_v3.sql"))
        .execute(&mut *transaction)
        .await
        .expect("exact original tables and all original guards");
    // A V3 prepare was separately committed before the business call and the
    // later commit_intent. Both the no-effect and complete-effect windows are
    // legitimate. This is an original first INSERT, not a rewritten V4 row.
    sqlx::query(
        "INSERT INTO compaction_mutation_fences_v3
         (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
          root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
          execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
         SELECT owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
                execution_now_unix_seconds, guard_revision,
                CASE WHEN ? THEN 'prepared' ELSE state END,
                CASE WHEN ? THEN NULL ELSE committed_at_unix_seconds END
         FROM signed_source.compaction_mutation_fences_v4 ORDER BY owner_id, operation_id",
    )
    .bind(prepared)
    .bind(prepared)
    .execute(&mut *transaction)
    .await
    .expect("complete original thirteen-field insert");
    sqlx::query(
        "INSERT INTO compaction_publication_mutations_v3
         SELECT * FROM signed_source.compaction_publication_mutations_v4 ORDER BY owner_id, idempotency_key",
    ).execute(&mut *transaction).await.expect("all twenty-one exact signed publication fields");
    transaction
        .commit()
        .await
        .expect("persist genuine pre-upgrade metadata");
    sqlx::query("DETACH DATABASE signed_source")
        .execute(&mut *connection)
        .await
        .expect("detach original source");
}

async fn original_schema_image(pool: &SqlitePool) -> Vec<(String, String, String)> {
    sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(pool)
    .await
    .expect("complete original SQLite schema image")
}

async fn open_result(
    original: &OriginalDatabase,
    fixture: &Fixture,
) -> Result<PublicCoordinator, CompactionCoordinatorErrorV2> {
    PublicCoordinator::open(
        &original.url,
        fixture.owner.owner_id(),
        fixture.trust.root.verifying_key().to_bytes(),
        &fixture.trust.manifest_bytes,
        "lease:journal",
        /*lease_epoch*/ 1,
        LEASE_EXPIRES,
        NOW + 1,
    )
    .await
}

#[tokio::test]
async fn original_prepared_before_any_admission_can_resume_only_through_real_publication() {
    let fixture = Fixture::new().await;
    let original = copy_original_facts(&fixture).await;
    fixture.reserve().await;
    install_original_metadata(&original, &fixture, /*prepared*/ true).await;
    assert!(admission_image(&original.pool).await.is_empty());
    let archived = original_journal_image(&original.pool).await;
    let reopened = fixture.reopen(&original.url).await;
    let migrated = journal_image(&original.pool).await;
    assert_eq!(migrated.attempts, archived.attempts);
    assert_eq!(migrated.publications, archived.publications);
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    let receipt = reopened
        .publish_verified_checkpoint_with_clock(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            &fixture.clock,
        )
        .await
        .expect("real reserve, artifact and finalize after imported preparation");
    assert_eq!(receipt.checkpoint_digest, fixture.checkpoint());
    assert_eq!(original_journal_image(&original.pool).await, archived);
    let terminal: (String, i64) = sqlx::query_as(
        "SELECT state, committed_at_unix_seconds FROM compaction_mutation_fences_v4 WHERE owner_id = ? AND operation_id = ?",
    ).bind(fixture.owner.owner_id()).bind(KEY).fetch_one(&original.pool).await.expect("actual new terminal fact");
    assert_eq!(terminal, ("committed".to_owned(), (NOW + 2) as i64));
}

#[tokio::test]
async fn original_prepared_with_artifact_is_signed_reconstructed_before_finalization() {
    let fixture = Fixture::new().await;
    let receipt = fixture.artifact().await;
    let original = copy_original_facts(&fixture).await;
    install_original_metadata(&original, &fixture, /*prepared*/ true).await;
    let archived = original_journal_image(&original.pool).await;
    let reopened = fixture.reopen(&original.url).await;
    assert_eq!(
        reopened
            .query_operation(KEY, &fixture.clock)
            .await
            .expect("original status"),
        CompactionOperationStatusV1::CommittedUnfinalized {
            checkpoint_digest: fixture.checkpoint(),
            publication_digest: receipt.publication_digest
        }
    );
    let selected = reopened
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect("real original recovery")
        .expect("the signed original checkpoint");
    assert_eq!(selected.checkpoint_digest(), fixture.checkpoint());
    assert_eq!(original_journal_image(&original.pool).await, archived);
    let terminal: (i64, i64) = sqlx::query_as(
        "SELECT a.committed_at_unix_seconds, journal.committed_at_unix_seconds
         FROM compaction_publication_admissions_v2 AS a JOIN compaction_mutation_fences_v4 AS journal
           ON journal.owner_id = a.owner_id AND journal.operation_id = a.idempotency_key
         WHERE a.owner_id = ? AND a.idempotency_key = ?",
    ).bind(fixture.owner.owner_id()).bind(KEY).fetch_one(&original.pool).await.expect("actual finalization time");
    assert_eq!(terminal, ((NOW + 2) as i64, (NOW + 2) as i64));
}

#[tokio::test]
async fn original_prepared_after_committed_effect_completes_metadata_without_rewriting_history() {
    let fixture = Fixture::new().await;
    let receipt = fixture.publish(KEY).await;
    let original = copy_original_facts(&fixture).await;
    install_original_metadata(&original, &fixture, /*prepared*/ true).await;
    let archived = original_journal_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    let reopened = fixture.reopen(&original.url).await;
    reopened
        .recover_current_checkpoint("scope:e2e", "purpose:e2e", NOW + 2)
        .await
        .expect("metadata-only completion of the real committed artifact")
        .expect("actual checkpoint");
    assert_eq!(admission_image(&original.pool).await, admission);
    assert_eq!(original_journal_image(&original.pool).await, archived);
    let terminal: (String, i64) = sqlx::query_as(
        "SELECT state, committed_at_unix_seconds FROM compaction_mutation_fences_v4 WHERE owner_id = ? AND operation_id = ?",
    ).bind(fixture.owner.owner_id()).bind(KEY).fetch_one(&original.pool).await.expect("observed historical completion");
    assert_eq!(terminal, ("committed".to_owned(), NOW as i64));
    let before_replay = journal_image(&original.pool).await;
    fixture.clock.0.store((NOW + 3) * 1_000, Ordering::SeqCst);
    let replay = reopened
        .publish_verified_checkpoint_with_clock(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            &fixture.clock,
        )
        .await
        .expect("ordinary read-only replay after recovery");
    assert_eq!(replay.publication_digest, receipt.publication_digest);
    assert_eq!(journal_image(&original.pool).await, before_replay);
    assert_eq!(admission_image(&original.pool).await, admission);
}

#[tokio::test]
async fn original_repeated_commit_time_is_preserved_as_history_not_relabelled_as_first_commit() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    let original = copy_original_facts(&fixture).await;
    install_original_metadata(&original, &fixture, /*prepared*/ false).await;
    // The original commit_intent SQL allowed this repeat. Preserve its value;
    // it is not the timestamp of the earlier actual admission transaction.
    sqlx::query(
        "UPDATE compaction_mutation_fences_v3 SET committed_at_unix_seconds = ?, guard_revision = guard_revision + 1
         WHERE owner_id = ? AND operation_id = ? AND state = 'committed'",
    ).bind((NOW + 3) as i64).bind(fixture.owner.owner_id()).bind(KEY)
        .execute(&original.pool).await.expect("exact original repeat-commit behavior");
    let archived = original_journal_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    let reopened = fixture.reopen(&original.url).await;
    let migrated = journal_image(&original.pool).await;
    assert_eq!(migrated.attempts, archived.attempts);
    assert_eq!(migrated.publications, archived.publications);
    fixture.clock.0.store((NOW + 4) * 1_000, Ordering::SeqCst);
    reopened
        .publish_verified_checkpoint_with_clock(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            &fixture.clock,
        )
        .await
        .expect("terminal history still requires actual signed effect");
    assert_eq!(journal_image(&original.pool).await, migrated);
    assert_eq!(admission_image(&original.pool).await, admission);
    assert_eq!(original_journal_image(&original.pool).await, archived);
    assert!(
        sqlx::query("UPDATE compaction_mutation_fences_v3 SET guard_revision = guard_revision + 1")
            .execute(&original.pool)
            .await
            .is_err(),
        "archived V3 is no longer a writable authority source"
    );
    assert_eq!(original_journal_image(&original.pool).await, archived);
}

#[tokio::test]
async fn original_revocation_and_release_reopen_preserve_every_terminal_column() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    fixture.settle().await;
    fixture
        .owner
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await
        .expect("real original settled release");
    let original = copy_original_facts(&fixture).await;
    install_original_metadata(&original, &fixture, /*prepared*/ false).await;
    let archived = original_journal_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    assert_eq!(archived.attempts.len(), 3);
    let reopened = fixture.reopen(&original.url).await;
    let migrated = journal_image(&original.pool).await;
    assert_eq!(migrated.attempts, archived.attempts);
    assert_eq!(migrated.publications, archived.publications);
    fixture.clock.0.store((NOW + 11) * 1_000, Ordering::SeqCst);
    reopened
        .revoke_checkpoint_with_clock(
            fixture.checkpoint(),
            Digest32::of_bytes(b"original journal reason"),
            NOW + 1,
            &fixture.clock,
        )
        .await
        .expect("actual original revoke is a terminal no-op");
    reopened
        .release_source_retention_with_clock(fixture.checkpoint(), &fixture.clock)
        .await
        .expect("original release is a terminal no-op");
    assert_eq!(journal_image(&original.pool).await, migrated);
    assert_eq!(admission_image(&original.pool).await, admission);
    assert_eq!(original_journal_image(&original.pool).await, archived);
}

#[tokio::test]
async fn malformed_original_first_insert_is_rejected_without_losing_original_schema_or_rows() {
    for (state, committed_at) in [
        ("prepared", Some(NOW as i64)),
        ("committed", None),
        ("quarantined", Some(NOW as i64)),
    ] {
        let fixture = Fixture::new().await;
        let original = copy_original_facts(&fixture).await;
        fixture.reserve().await;
        install_original_metadata(&original, &fixture, /*prepared*/ true).await;
        // These malformed pairs were legal under the old metadata DDL. The
        // old trigger still checks identity/revision and remains fully active.
        sqlx::query(
            "UPDATE compaction_mutation_fences_v3 SET state = ?, committed_at_unix_seconds = ?, guard_revision = guard_revision + 1
             WHERE owner_id = ? AND operation_id = ? AND state = 'prepared'",
        ).bind(state).bind(committed_at).bind(fixture.owner.owner_id()).bind(KEY)
            .execute(&original.pool).await.expect("old schema permits the malformed state/time pair");
        let schema = original_schema_image(&original.pool).await;
        let archived = original_journal_image(&original.pool).await;
        let admission = admission_image(&original.pool).await;
        assert!(matches!(
            open_result(&original, &fixture).await,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Corrupt(_)
            ))
        ));
        assert_eq!(original_schema_image(&original.pool).await, schema);
        assert_eq!(original_journal_image(&original.pool).await, archived);
        assert_eq!(admission_image(&original.pool).await, admission);
    }
}

#[tokio::test]
async fn partial_original_guards_and_unknown_journal_objects_are_not_silently_migrated() {
    for missing_guard in [false, true] {
        let fixture = Fixture::new().await;
        let original = copy_original_facts(&fixture).await;
        fixture.reserve().await;
        install_original_metadata(&original, &fixture, /*prepared*/ true).await;
        if missing_guard {
            sqlx::query("DROP TRIGGER compaction_checkpoint_insert_guard_v3")
                .execute(&original.pool)
                .await
                .expect("negative partial-schema fixture");
        } else {
            sqlx::query("CREATE TABLE compaction_mutation_unknown_v5(unrecognized TEXT)")
                .execute(&original.pool)
                .await
                .expect("negative future-schema fixture");
        }
        let schema = original_schema_image(&original.pool).await;
        let archived = original_journal_image(&original.pool).await;
        assert!(matches!(
            open_result(&original, &fixture).await,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Corrupt(_)
            ))
        ));
        assert_eq!(original_schema_image(&original.pool).await, schema);
        assert_eq!(original_journal_image(&original.pool).await, archived);
    }
}

#[tokio::test]
async fn journal_only_upgrade_preserves_all_metadata_before_installing_the_write_protocol() {
    let fixture = Fixture::new().await;
    fixture.publish(KEY).await;
    let original = copy_original_facts(&fixture).await;
    let mut connection = original
        .pool
        .acquire()
        .await
        .expect("one independent old journal connection");
    sqlx::query("ATTACH DATABASE ? AS prior_journal")
        .bind(format!(
            "file:{}?mode=ro",
            fixture.directory.path().join("journal.db").display()
        ))
        .execute(&mut *connection)
        .await
        .expect("same real prior journal metadata");
    let mut transaction = connection
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("atomic Stage2B fixture");
    sqlx::raw_sql(include_str!("mutation_journal_schema.sql"))
        .execute(&mut *transaction)
        .await
        .expect("exact already-supported Stage2B DDL");
    sqlx::raw_sql(
        "INSERT INTO compaction_mutation_schema_v4 SELECT * FROM prior_journal.compaction_mutation_schema_v4;
         INSERT INTO compaction_mutation_owners_v4 SELECT * FROM prior_journal.compaction_mutation_owners_v4;
         INSERT INTO compaction_mutation_keys_v4 SELECT * FROM prior_journal.compaction_mutation_keys_v4;
         INSERT INTO compaction_mutation_fences_v4 SELECT * FROM prior_journal.compaction_mutation_fences_v4;
         INSERT INTO compaction_publication_mutations_v4 SELECT * FROM prior_journal.compaction_publication_mutations_v4;",
    ).execute(&mut *transaction).await.expect("every complete original Stage2B row");
    transaction
        .commit()
        .await
        .expect("persist the actual prior protocol");
    sqlx::query("DETACH DATABASE prior_journal")
        .execute(&mut *connection)
        .await
        .expect("detach source");
    drop(connection);
    let before = journal_image(&original.pool).await;
    let admission = admission_image(&original.pool).await;
    let absent: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'compaction_mutation_write_schema_v4'",
    )
    .fetch_one(&original.pool)
    .await
    .expect("the old schema has no transaction protocol marker");
    assert_eq!(absent, 0);
    let reopened = fixture.reopen(&original.url).await;
    assert_eq!(journal_image(&original.pool).await, before);
    assert_eq!(admission_image(&original.pool).await, admission);
    let version: (i64, i64) =
        sqlx::query_as("SELECT singleton, schema_version FROM compaction_mutation_write_schema_v4")
            .fetch_one(&original.pool)
            .await
            .expect("actual newly installed write protocol");
    assert_eq!(version, (1, 1));
    fixture.clock.0.store((NOW + 2) * 1_000, Ordering::SeqCst);
    reopened
        .publish_verified_checkpoint_with_clock(
            KEY,
            &fixture.publication,
            RETAIN_UNTIL,
            &fixture.clock,
        )
        .await
        .expect("same terminal record remains read-only");
    assert_eq!(journal_image(&original.pool).await, before);
    assert_eq!(admission_image(&original.pool).await, admission);
}

#[path = "mutation_original_claim_tests.rs"]
mod original_claims;
