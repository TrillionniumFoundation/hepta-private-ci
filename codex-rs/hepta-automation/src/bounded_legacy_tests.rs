//! Native tests for genuine historical ledgers. Merely declaring these tests
//! is not an execution receipt; the qualification controller must run them.

use pretty_assertions::assert_eq;
use sqlx::Row;

use crate::AutomationError;
use crate::AutomationFailureDisposition;
use crate::AutomationStore;
use crate::bounded_legacy::HISTORICAL_SQL;
use crate::bounded_legacy::checksum;
use crate::bounded_legacy::import_if_legacy;
use crate::circuit_runtime_tests::digest;
use crate::classify_automation_error;

#[path = "bounded_legacy_fixtures.rs"]
mod fixtures;

async fn import_cut(cut: i64) {
    let fixture = fixtures::original(cut).await;
    let original = fixtures::ledger(&fixture.pool).await;
    let original_events = fixtures::quoted_rows(&fixture.pool,
        "SELECT quote(owner_agent_id),quote(run_id),quote(seq),quote(command_id),quote(command_digest),
                quote(event_json),quote(previous_digest),quote(state_digest),quote(event_digest)
         FROM circuit_v2_events ORDER BY owner_agent_id,run_id,seq",
    ).await;
    fixture.pool.close().await;
    let store = AutomationStore::open_root(fixture.root.clone(), fixture.owner.clone())
        .await
        .expect("supported historical cut opens through normal owner path");
    assert_eq!(
        fixtures::archived_ledger(store.taskflow_pool()).await,
        original
    );
    assert_eq!(fixtures::quoted_rows(store.taskflow_pool(),
        "SELECT quote(owner_agent_id),quote(run_id),quote(seq),quote(command_id),quote(command_digest),
                quote(event_json),quote(previous_digest),quote(state_digest),quote(event_digest)
         FROM bounded_circuit_v2_events ORDER BY owner_agent_id,run_id,seq",
    ).await, original_events);
    let trace = store
        .bounded_circuit_committed_trace("run-1")
        .await
        .expect("verified causal history")
        .expect("retained run");
    assert_eq!(trace.history_digest(), &fixture.history_digest);
    let delivered = store
        .circuit_learning_delivery("run-1")
        .await
        .expect("retained delivery");
    match fixture.intent {
        None => assert!(delivered.is_none()),
        Some(intent) => {
            let delivery = delivered.expect("outbox row");
            assert_eq!(delivery.intent, intent);
            assert_eq!(delivery.request_digest, Some(digest("retained-request")));
            assert_eq!(delivery.acknowledged_head, Some(digest("retained-ack")));
            assert!(
                !store
                    .claim_circuit_learning(&intent, &digest("retained-request"))
                    .await
                    .expect("original claim remains claimed")
            );
            assert!(
                store
                    .claim_circuit_learning(&intent, &digest("changed-request"))
                    .await
                    .is_err()
            );
            let retired: i64 = sqlx::query_scalar(
                "SELECT retired FROM bounded_circuit_learning_outbox_v1 WHERE run_id='run-1'",
            )
            .fetch_one(store.taskflow_pool())
            .await
            .expect("retirement");
            assert_eq!(retired, i64::from(cut == 22));
        }
    }
    let rows =
        sqlx::query("SELECT version,checksum,success FROM _sqlx_migrations ORDER BY version")
            .fetch_all(store.taskflow_pool())
            .await
            .expect("canonical ledger");
    assert_eq!(rows.len(), 23);
    for (row, migration) in rows.iter().zip(fixtures::CANONICAL.iter()) {
        assert_eq!(
            row.try_get::<i64, _>("version").expect("version"),
            migration.version
        );
        assert_eq!(
            row.try_get::<Vec<u8>, _>("checksum").expect("checksum"),
            migration.checksum.to_vec()
        );
        assert_eq!(row.try_get::<i64, _>("success").expect("success"), 1);
    }
    for query in [
        "DELETE FROM bounded_legacy_migrations_v1 WHERE version=20",
        "UPDATE bounded_legacy_migrations_v1 SET description='relabelled' WHERE version=20",
        "INSERT INTO bounded_legacy_migrations_v1 SELECT 99,description,installed_on,success,checksum,execution_time FROM bounded_legacy_migrations_v1 WHERE version=20",
        "DELETE FROM bounded_legacy_schema_v1",
        "DELETE FROM bounded_legacy_import_v1",
    ] {
        assert!(
            sqlx::query(query)
                .execute(store.taskflow_pool())
                .await
                .is_err()
        );
    }
    assert_eq!(
        fixtures::archived_ledger(store.taskflow_pool()).await,
        original
    );
    let canonical = fixtures::ledger(store.taskflow_pool()).await;
    store.close().await;
    let reopened = AutomationStore::open_root(fixture.root, fixture.owner)
        .await
        .expect("canonical reopen after one import");
    assert_eq!(fixtures::ledger(reopened.taskflow_pool()).await, canonical);
    assert_eq!(
        fixtures::archived_ledger(reopened.taskflow_pool()).await,
        original
    );
    reopened.close().await;
}

#[tokio::test]
async fn historical_cut_20_preserves_every_real_migration_receipt_and_causal_event() {
    import_cut(20).await;
}

#[tokio::test]
async fn historical_cut_21_preserves_original_claim_and_ack_without_redelivery() {
    import_cut(21).await;
}

#[tokio::test]
async fn historical_cut_22_preserves_retirement_and_exact_ack_identity() {
    import_cut(22).await;
}

#[tokio::test]
async fn corrupt_projection_rolls_back_schema_rows_and_all_historical_receipts() {
    let fixture = fixtures::original(22).await;
    sqlx::query("UPDATE circuit_v2_runs SET state_json='{}' WHERE run_id='run-1'")
        .execute(&fixture.pool)
        .await
        .expect("schema-valid projection corruption");
    let before = fixtures::snapshot(&fixture.pool, 22).await;
    assert_eq!(
        import_if_legacy(&fixture.pool, &fixture.owner, &fixtures::CANONICAL).await,
        Err(AutomationError::Corrupt)
    );
    assert_eq!(fixtures::snapshot(&fixture.pool, 22).await, before);
    fixture.pool.close().await;
}

#[tokio::test]
async fn invalid_unreferenced_definition_is_rejected_before_import_commit() {
    let fixture = fixtures::original(20).await;
    sqlx::query("INSERT INTO circuit_v2_definitions VALUES (?, 'orphan', 1, ?, '{}')")
        .bind(fixture.owner.as_str())
        .bind(digest("malformed-orphan").as_str())
        .execute(&fixture.pool)
        .await
        .expect("schema-valid malformed orphan");
    let before = fixtures::snapshot(&fixture.pool, 20).await;
    assert_eq!(
        import_if_legacy(&fixture.pool, &fixture.owner, &fixtures::CANONICAL).await,
        Err(AutomationError::Corrupt)
    );
    assert_eq!(fixtures::snapshot(&fixture.pool, 20).await, before);
    fixture.pool.close().await;
}

#[tokio::test]
async fn dirty_gapped_unknown_and_occupied_sources_leave_original_history_intact() {
    for tamper in [
        "UPDATE _sqlx_migrations SET success=0 WHERE version=7",
        "DELETE FROM _sqlx_migrations WHERE version=9",
        "UPDATE _sqlx_migrations SET checksum=zeroblob(48) WHERE version=21",
        "INSERT INTO _sqlx_migrations VALUES (99, 'unknown', 'retained', 1, zeroblob(48), 7)",
        "CREATE TABLE bounded_circuit_v2_runs (occupied BLOB)",
        "CREATE TRIGGER unknown_history_trigger BEFORE UPDATE ON automation_tasks BEGIN SELECT 1; END",
    ] {
        let fixture = fixtures::original(22).await;
        sqlx::query(tamper)
            .execute(&fixture.pool)
            .await
            .expect("negative fixture");
        let before = fixtures::snapshot(&fixture.pool, 22).await;
        assert_eq!(
            import_if_legacy(&fixture.pool, &fixture.owner, &fixtures::CANONICAL).await,
            Err(AutomationError::Corrupt)
        );
        assert_eq!(fixtures::snapshot(&fixture.pool, 22).await, before);
        fixture.pool.close().await;
    }
}

#[tokio::test]
async fn foreign_owner_cannot_convert_or_archive_the_historical_store() {
    let fixture = fixtures::original(22).await;
    let other = codex_hepta_contracts::AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c15")
        .expect("other owner");
    let before = fixtures::snapshot(&fixture.pool, 22).await;
    assert_eq!(
        import_if_legacy(&fixture.pool, &other, &fixtures::CANONICAL).await,
        Err(AutomationError::AccessDenied)
    );
    assert_eq!(fixtures::snapshot(&fixture.pool, 22).await, before);
    fixture.pool.close().await;
}

#[tokio::test]
async fn unclaimed_and_claimed_legacy_deliveries_keep_their_distinct_retry_boundaries() {
    for already_claimed in [false, true] {
        let fixture = fixtures::original(21).await;
        sqlx::query("UPDATE circuit_learning_outbox_v1 SET acknowledged_head=NULL")
            .execute(&fixture.pool)
            .await
            .expect("pending original delivery");
        if !already_claimed {
            sqlx::query("UPDATE circuit_learning_outbox_v1 SET request_digest=NULL")
                .execute(&fixture.pool)
                .await
                .expect("never claimed");
        }
        let intent = fixture.intent.expect("historical intent");
        fixture.pool.close().await;
        let store = AutomationStore::open_root(fixture.root, fixture.owner)
            .await
            .expect("import");
        let pending = store
            .pending_circuit_learning(1)
            .await
            .expect("pending readback");
        assert_eq!(pending.len(), 1);
        assert_eq!(pending[0].intent, intent);
        assert_eq!(
            pending[0].request_digest,
            already_claimed.then(|| digest("retained-request"))
        );
        assert!(pending[0].acknowledged_head.is_none());
        assert_eq!(
            store
                .claim_circuit_learning(&intent, &digest("retained-request"))
                .await
                .expect("original delivery boundary"),
            !already_claimed
        );
        assert!(
            !store
                .claim_circuit_learning(&intent, &digest("retained-request"))
                .await
                .expect("exact duplicate claim")
        );
        store.close().await;
    }
}

#[tokio::test]
async fn raw_cut_23_in_live_wal_is_explicitly_refused_without_archiving_or_relabeling() {
    let fixture = fixtures::original(23).await;
    let payload = fixtures::seed_raw_material(&fixture.pool, &fixture.owner).await;
    let wal = fixture.root.join("automation_1.sqlite3-wal");
    assert!(std::fs::metadata(&wal).expect("live WAL").len() > 0);
    let before = fixtures::snapshot(&fixture.pool, 23).await;
    let result = AutomationStore::open_root(fixture.root.clone(), fixture.owner.clone()).await;
    assert!(matches!(
        result,
        Err(AutomationError::LegacyRecoveryMigrationRequired)
    ));
    assert_eq!(fixtures::snapshot(&fixture.pool, 23).await, before);
    let retained: Vec<u8> = sqlx::query_scalar(
        "SELECT wire_payload FROM taskflow_effect_dispatch_attempts WHERE run_id=\'raw-run\'",
    )
    .fetch_one(&fixture.pool)
    .await
    .expect("raw bytes remain in original owner database");
    assert_eq!(retained, payload);
    let evidence: i64 =
        sqlx::query_scalar("SELECT count(*) FROM sqlite_schema WHERE name GLOB 'bounded_legacy_*'")
            .fetch_one(&fixture.pool)
            .await
            .expect("no importer evidence");
    assert_eq!(evidence, 0);
    fixture.pool.close().await;
}

#[tokio::test]
async fn known_raw_checksum_alone_requires_explicit_migration_even_if_schema_is_damaged() {
    let fixture = fixtures::original(22).await;
    sqlx::query(
        "INSERT INTO _sqlx_migrations VALUES (23, 'partial raw cut', 'retained', 1, ?, -1)",
    )
    .bind(checksum(HISTORICAL_SQL[3].1))
    .execute(&fixture.pool)
    .await
    .expect("damaged raw-cut identity fixture");
    let before = fixtures::snapshot(&fixture.pool, 22).await;
    let result = AutomationStore::open_root(fixture.root.clone(), fixture.owner.clone()).await;
    assert!(matches!(
        result,
        Err(AutomationError::LegacyRecoveryMigrationRequired)
    ));
    assert_eq!(fixtures::snapshot(&fixture.pool, 22).await, before);
    fixture.pool.close().await;
}

#[tokio::test]
async fn simultaneous_openers_publish_one_original_import_archive() {
    let fixture = fixtures::original(22).await;
    let original = fixtures::ledger(&fixture.pool).await;
    fixture.pool.close().await;
    let (first, second) = tokio::join!(
        AutomationStore::open_root(fixture.root.clone(), fixture.owner.clone()),
        AutomationStore::open_root(fixture.root, fixture.owner),
    );
    let first = first.expect("first opener");
    let second = second.expect("second opener");
    assert_eq!(
        fixtures::archived_ledger(first.taskflow_pool()).await,
        original
    );
    assert_eq!(
        fixtures::archived_ledger(second.taskflow_pool()).await,
        original
    );
    first.close().await;
    second.close().await;
}

#[test]
fn raw_recovery_migration_requirement_is_fail_stop_and_never_automatic_retry() {
    assert_eq!(
        classify_automation_error(&AutomationError::LegacyRecoveryMigrationRequired),
        AutomationFailureDisposition::FailStop
    );
}

#[tokio::test]
async fn directory_at_database_path_is_unavailable_without_owner_denial() {
    let directory = tempfile::tempdir().expect("fixture directory");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical fixture parent")
        .join("automation");
    let path = root.join("automation_1.sqlite3");
    std::fs::create_dir_all(&path).expect("directory occupying database path");
    let retained = path.join("retained-entry");
    std::fs::write(&retained, b"unrelated directory contents").expect("retained fixture");

    let result =
        AutomationStore::open_root(root, crate::circuit_runtime_tests::fence(1).owner_agent_id)
            .await;
    assert!(matches!(result, Err(AutomationError::Unavailable)));
    assert!(
        std::fs::symlink_metadata(&path)
            .expect("blocking directory remains")
            .file_type()
            .is_dir()
    );
    assert_eq!(
        std::fs::read(&retained).expect("blocking directory contents remain"),
        b"unrelated directory contents"
    );
}

#[cfg(unix)]
#[tokio::test]
async fn symlink_at_database_path_stays_access_denied_for_file_and_directory_targets() {
    use std::os::unix::fs::symlink;

    let directory = tempfile::tempdir().expect("fixture directory");
    let parent = directory
        .path()
        .canonicalize()
        .expect("canonical fixture parent");
    let root = parent.join("automation");
    std::fs::create_dir(&root).expect("automation fixture root");
    let path = root.join("automation_1.sqlite3");
    let file_target = parent.join("unrelated-file");
    let directory_target = parent.join("unrelated-directory");
    std::fs::write(&file_target, b"retained file bytes").expect("file target");
    std::fs::create_dir(&directory_target).expect("directory target");
    let retained = directory_target.join("retained-entry");
    std::fs::write(&retained, b"retained directory bytes").expect("directory entry");

    for target in [&file_target, &directory_target] {
        symlink(target, &path).expect("symlink fixture");
        let result = AutomationStore::open_root(
            root.clone(),
            crate::circuit_runtime_tests::fence(1).owner_agent_id,
        )
        .await;
        assert!(matches!(result, Err(AutomationError::AccessDenied)));
        assert_eq!(std::fs::read_link(&path).expect("symlink remains"), *target);
        std::fs::remove_file(&path).expect("remove only fixture symlink");
    }
    assert_eq!(
        std::fs::read(&file_target).expect("file target remains"),
        b"retained file bytes"
    );
    assert_eq!(
        std::fs::read(&retained).expect("directory entry remains"),
        b"retained directory bytes"
    );
}

#[cfg(unix)]
#[tokio::test]
async fn socket_at_database_path_stays_access_denied() {
    use std::os::unix::fs::FileTypeExt;
    use std::os::unix::net::UnixListener;

    let directory = tempfile::tempdir().expect("fixture directory");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical fixture parent")
        .join("automation");
    std::fs::create_dir(&root).expect("automation fixture root");
    let path = root.join("automation_1.sqlite3");
    let _listener = UnixListener::bind(&path).expect("socket occupying database path");

    let result =
        AutomationStore::open_root(root, crate::circuit_runtime_tests::fence(1).owner_agent_id)
            .await;
    assert!(matches!(result, Err(AutomationError::AccessDenied)));
    assert!(
        std::fs::symlink_metadata(&path)
            .expect("socket remains")
            .file_type()
            .is_socket()
    );
}
