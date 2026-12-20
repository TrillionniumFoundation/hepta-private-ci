//! Real SQLx reopen of the three historical v20 meanings, preserving ledger data.

use pretty_assertions::assert_eq;

use super::*;
use crate::TaskFlowCursor;
use crate::TaskFlowDefinition;
use crate::TaskFlowEdgeSpec;
use crate::TaskFlowFence;
use crate::TaskFlowNodeKind;
use crate::TaskFlowNodeSpec;

// Include every persisted ledger column. Relocation may change only version.
type MigrationRow = (i64, String, String, bool, Vec<u8>, i64);
type CursorRow = (String, String, String, i64, String, String, Vec<u8>);

async fn migration_rows(pool: &SqlitePool) -> Vec<MigrationRow> {
    sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .expect("complete migration identities")
}

async fn cursor_rows(pool: &SqlitePool) -> Vec<CursorRow> {
    sqlx::query_as(
        "SELECT owner_agent_id, run_id, turn_key, revision, previous_digest, evidence_digest, encoded
         FROM taskflow_native_cursors ORDER BY owner_agent_id, run_id, turn_key, revision",
    )
    .fetch_all(pool)
    .await
    .expect("exact retained cursor rows")
}

fn historical_owner() -> AgentId {
    AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("historical owner")
}

fn historical_store(pool: &SqlitePool, home: &TempDir) -> AutomationStore {
    // Only this fixture constructs an owner before the upgrade. Its schema was
    // installed by the exact historical SQL below; the reopen is the real API.
    AutomationStore {
        pool: pool.clone(),
        owner_agent_id: historical_owner(),
        path: home.path().join("historical.sqlite3"),
        timer_epoch: 1,
    }
}

async fn seed_claimed_run(store: &AutomationStore) -> TaskFlowFence {
    let fence = TaskFlowFence::new(
        historical_owner(),
        "cursor-history-owner",
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        "cursor-history-fence",
    )
    .expect("historical run fence");
    let definition = TaskFlowDefinition::new(
        "cursor-history",
        /*version*/ 1,
        "work",
        vec![
            TaskFlowNodeSpec::new("work", TaskFlowNodeKind::Activity),
            TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
            TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
        ],
        vec![
            TaskFlowEdgeSpec::new("work", "success"),
            TaskFlowEdgeSpec::new("work", "failure"),
        ],
        Vec::new(),
        Sha256Digest::for_bytes(b"cursor-history-policy"),
    )
    .expect("historical definition");
    store
        .register_taskflow_definition(&definition, &fence, /*registered_at_ms*/ 10)
        .await
        .expect("register through the real producer");
    store
        .create_taskflow_run(
            "cursor-history-run",
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "cursor-history-thread",
            /*created_at_ms*/ 10,
        )
        .await
        .expect("create the real event chain");
    store
        .claim_taskflow_run(
            "cursor-history-run",
            &fence,
            /*now_ms*/ 20,
            /*lease_duration_ms*/ 1_000,
        )
        .await
        .expect("claim through the real owner");
    fence
}

struct CursorHistory {
    pool: SqlitePool,
    _home: TempDir,
    fence: TaskFlowFence,
    cursor: TaskFlowCursor,
}

async fn native_cursor_history() -> CursorHistory {
    let (pool, home) = historical_pool(/*displaced*/ false).await;
    let mut connection = pool.acquire().await.expect("historical connection");
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=19).contains(&migration.version))
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("unchanged common historical SQL");
    }
    let mut cursor = MIGRATOR
        .iter()
        .find(|migration| migration.version == 27)
        .expect("exact native cursor SQL")
        .clone();
    cursor.version = 20;
    connection
        .apply("_sqlx_migrations", &cursor)
        .await
        .expect("original native cursor v20");
    drop(connection);

    let store = historical_store(&pool, &home);
    let fence = seed_claimed_run(&store).await;
    let first = store
        .commit_taskflow_cursor(
            "cursor-history-run",
            "turn:1",
            &fence,
            /*previous*/ None,
            r#"{"phase":"model","request":"original"}"#,
            /*now_ms*/ 21,
        )
        .await
        .expect("original cursor");
    let cursor = store
        .commit_taskflow_cursor(
            "cursor-history-run",
            "turn:1",
            &fence,
            Some(&first),
            r#"{"phase":"tools","observed_usage":14,"continuation":"receipt"}"#,
            /*now_ms*/ 22,
        )
        .await
        .expect("original successor");
    drop(store);
    CursorHistory {
        pool,
        _home: home,
        fence,
        cursor,
    }
}

async fn persist_cut(pool: &SqlitePool) -> (TempDir, PathBuf) {
    let destination = tempfile::tempdir().expect("independent reopen directory");
    let root = destination
        .path()
        .canonicalize()
        .expect("canonical reopen root");
    sqlx::query("VACUUM INTO ?")
        .bind(
            root.join(AUTOMATION_DB_FILENAME)
                .to_str()
                .expect("database path"),
        )
        .execute(pool)
        .await
        .expect("persist the exact historical cut");
    pool.close().await;
    (destination, root)
}

fn relocated_cursor_rows(before: &[MigrationRow]) -> Vec<MigrationRow> {
    let mut expected = before.to_vec();
    for row in &mut expected {
        if row.0 == 20 {
            row.0 = 27;
        }
    }
    expected.sort_by_key(|row| row.0);
    expected
}

async fn reopen_cursor_history(after_rebind: bool) {
    let history = native_cursor_history().await;
    let before = migration_rows(&history.pool).await;
    let data = cursor_rows(&history.pool).await;
    assert_eq!(
        before.iter().map(|row| row.0).collect::<Vec<_>>(),
        (1..=20).collect::<Vec<_>>()
    );
    assert_eq!(data.len(), 2);
    let relocated = relocated_cursor_rows(&before);
    if after_rebind {
        reconcile_legacy_migration_ids(&history.pool)
            .await
            .expect("exact cursor identity relocation");
        assert_eq!(migration_rows(&history.pool).await, relocated);
        reconcile_legacy_migration_ids(&history.pool)
            .await
            .expect("idempotent relocation cut");
        assert_eq!(migration_rows(&history.pool).await, relocated);
    }
    let (_destination, root) = persist_cut(&history.pool).await;
    for _ in 0..2 {
        let store = AutomationStore::open_root(root.clone(), historical_owner())
            .await
            .expect("real owner completes the remaining canonical migrations");
        let after = migration_rows(&store.pool).await;
        assert_eq!(
            after.iter().map(|row| row.0).collect::<Vec<_>>(),
            MIGRATOR
                .iter()
                .map(|migration| migration.version)
                .collect::<Vec<_>>()
        );
        for original in &relocated {
            assert_eq!(after.iter().find(|row| row.0 == original.0), Some(original));
        }
        assert_eq!(cursor_rows(&store.pool).await, data);
        assert_eq!(
            store
                .taskflow_cursor("cursor-history-run", "turn:1", &history.fence)
                .await
                .expect("verify the original cursor provenance"),
            Some(history.cursor.clone())
        );
        let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&store.pool)
            .await
            .expect("converged schema");
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        let provider: i64 = sqlx::query_scalar(
            "SELECT count(*) FROM pragma_table_info('taskflow_effect_dispatch_attempts') WHERE name = 'provider_effect_key'",
        )
        .fetch_one(&store.pool)
        .await
        .expect("canonical provider identity survives");
        assert_eq!(provider, 1);
        let retired: i64 = sqlx::query_scalar(
            "SELECT count(*) FROM pragma_table_info('circuit_learning_outbox_v1') WHERE name = 'retired'",
        )
        .fetch_one(&store.pool)
        .await
        .expect("current v26 retirement survives");
        assert_eq!(retired, 1);
        assert!(
            sqlx::query("UPDATE taskflow_native_cursors SET encoded = encoded")
                .execute(&store.pool)
                .await
                .is_err()
        );
        assert!(
            sqlx::query("DELETE FROM taskflow_native_cursors")
                .execute(&store.pool)
                .await
                .is_err()
        );
        assert_eq!(cursor_rows(&store.pool).await, data);
        store.close().await;
    }
}

#[tokio::test]
async fn native_cursor_v20_before_rebind_cold_reopens_with_every_ledger_field() {
    reopen_cursor_history(/*after_rebind*/ false).await;
}

#[tokio::test]
async fn native_cursor_v20_after_rebind_cold_reopens_with_every_ledger_field() {
    reopen_cursor_history(/*after_rebind*/ true).await;
}

async fn reopen_current_v26(after_cursor_sql: bool) {
    let (pool, home) = historical_pool(/*displaced*/ false).await;
    let mut connection = pool.acquire().await.expect("current connection");
    let last = if after_cursor_sql { 27 } else { 26 };
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=last).contains(&migration.version))
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("unchanged current SQL and optional original cursor SQL");
    }
    drop(connection);
    let store = historical_store(&pool, &home);
    let fence = seed_claimed_run(&store).await;
    let original_run = store
        .taskflow_run("cursor-history-run")
        .await
        .expect("verified pre-upgrade run");
    drop(store);
    let before = migration_rows(&pool).await;
    let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
        .fetch_one(&pool)
        .await
        .expect("actual cut schema");
    assert_eq!(schema, if after_cursor_sql { 20 } else { 26 });
    let (_destination, root) = persist_cut(&pool).await;
    for _ in 0..2 {
        let reopened = AutomationStore::open_root(root.clone(), historical_owner())
            .await
            .expect("current owner finishes v27/v28 or just v28");
        let after = migration_rows(&reopened.pool).await;
        assert_eq!(
            after.iter().map(|row| row.0).collect::<Vec<_>>(),
            MIGRATOR
                .iter()
                .map(|migration| migration.version)
                .collect::<Vec<_>>()
        );
        for original in &before {
            assert_eq!(after.iter().find(|row| row.0 == original.0), Some(original));
        }
        assert_eq!(
            reopened
                .taskflow_run("cursor-history-run")
                .await
                .expect("retained run"),
            original_run
        );
        let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&reopened.pool)
            .await
            .expect("converged current schema");
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        let first = reopened
            .commit_taskflow_cursor(
                "cursor-history-run",
                "turn:1",
                &fence,
                /*previous*/ None,
                "first current-owner observation",
                /*now_ms*/ 21,
            )
            .await
            .expect("new cursor or exact replay after restart");
        assert_eq!(first.revision, 1);
        assert_eq!(
            reopened
                .taskflow_cursor("cursor-history-run", "turn:1", &fence)
                .await
                .expect("new table readback"),
            Some(first)
        );
        reopened.close().await;
    }
}

#[tokio::test]
async fn current_v26_owner_cold_reopens_without_changing_its_original_ledger() {
    reopen_current_v26(/*after_cursor_sql*/ false).await;
}

#[tokio::test]
async fn completed_v27_cut_cold_reopens_through_the_metadata_finalizer() {
    reopen_current_v26(/*after_cursor_sql*/ true).await;
}

#[tokio::test]
async fn unknown_dirty_or_occupied_cursor_history_preserves_all_rows_on_rejection() {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 20",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 20",
        "INSERT INTO _sqlx_migrations(version, description, installed_on, success, checksum, execution_time) SELECT 27, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 20",
    ] {
        let history = native_cursor_history().await;
        sqlx::query(mutation)
            .execute(&history.pool)
            .await
            .expect("isolated migration-history fault");
        let before = migration_rows(&history.pool).await;
        let data = cursor_rows(&history.pool).await;
        assert!(matches!(
            reconcile_legacy_migration_ids(&history.pool).await,
            Err(AutomationError::Corrupt)
        ));
        assert_eq!(migration_rows(&history.pool).await, before);
        assert_eq!(cursor_rows(&history.pool).await, data);
        let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&history.pool)
            .await
            .expect("unchanged historical metadata");
        assert_eq!(schema, 20);
        history.pool.close().await;
    }
}
