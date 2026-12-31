use super::*;

use std::path::Path;

async fn open_version_one_store(path: &Path) -> (DurableOperationStore, sqlx::migrate::Migrator) {
    let migrations = tempfile::tempdir().expect("version-one migrations");
    std::fs::write(
        migrations.path().join("0001_durable_operations.sql"),
        include_str!("../migrations/0001_durable_operations.sql"),
    )
    .expect("write unchanged version-one migration");
    let migrator = sqlx::migrate::Migrator::new(migrations.path())
        .await
        .expect("resolve real SQLx version-one migrator");
    let pool = crate::sqlite::open_durable_pool(path)
        .await
        .expect("open version-one pool");
    migrator.run(&pool).await.expect("apply version one");
    (
        DurableOperationStore {
            pool,
            path: path.to_path_buf(),
        },
        migrator,
    )
}

async fn migration_versions(pool: &SqlitePool) -> Vec<i64> {
    sqlx::query_scalar("SELECT version FROM _sqlx_migrations ORDER BY version")
        .fetch_all(pool)
        .await
        .expect("migration versions")
}

async fn assert_clock_index(pool: &SqlitePool) {
    let partial: bool = sqlx::query_scalar(
        "SELECT \"partial\" FROM pragma_index_list('operation_ledger')
         WHERE name = 'operation_ledger_active_clock'",
    )
    .fetch_one(pool)
    .await
    .expect("partial index");
    assert!(partial);
    let columns: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM pragma_index_info('operation_ledger_active_clock') ORDER BY seqno",
    )
    .fetch_all(pool)
    .await
    .expect("index columns");
    assert_eq!(columns, ["updated_at_ms"]);
    let definition: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema WHERE type = 'index'
         AND name = 'operation_ledger_active_clock'",
    )
    .fetch_one(pool)
    .await
    .expect("index definition");
    assert!(definition.contains("WHERE terminal_at_ms IS NULL"));
    let plan = sqlx::query(
        "EXPLAIN QUERY PLAN
         SELECT MAX(updated_at_ms) FROM operation_ledger WHERE terminal_at_ms IS NULL",
    )
    .fetch_all(pool)
    .await
    .expect("original clock query plan");
    assert!(plan.iter().any(|row| {
        row.try_get::<String, _>("detail")
            .expect("plan detail")
            .contains("operation_ledger_active_clock")
    }));
}

#[tokio::test]
async fn version_one_upgrade_preserves_operation_and_outbox_rows() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let (old, old_migrator) = open_version_one_store(&path).await;
    assert_eq!(migration_versions(&old.pool).await, [1]);
    let operation = intent(b"version-one operation survives index migration");
    let record = old
        .prepare_intent(&operation)
        .await
        .expect("prepare")
        .record;
    let outbox = old
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox lookup")
        .expect("outbox row");
    old.close().await;

    let upgraded = DurableOperationStore::open(&path)
        .await
        .expect("upgrade through version two");
    assert_eq!(migration_versions(&upgraded.pool).await, [1, 2]);
    let version_one_checksum: Vec<u8> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 1")
            .fetch_one(&upgraded.pool)
            .await
            .expect("version-one checksum");
    assert_eq!(
        version_one_checksum.as_slice(),
        old_migrator.migrations[0].checksum.as_ref()
    );
    assert_eq!(
        upgraded
            .operation(&operation.scope_id, &operation.operation_id)
            .await
            .expect("operation lookup"),
        Some(record.clone())
    );
    assert_eq!(
        upgraded
            .outbox_status(
                &operation.destination,
                &operation.scope_id,
                &operation.operation_id,
            )
            .await
            .expect("outbox lookup"),
        Some(outbox.clone())
    );
    assert_clock_index(&upgraded.pool).await;
    let frontier = i64::try_from(record.updated_at_unix_ms).expect("clock range");
    let mut tx = upgraded.pool.begin().await.expect("clock transaction");
    assert!(matches!(
        ensure_clock_not_behind(&mut tx, frontier - 1).await,
        Err(DurableOperationError::ClockRollback)
    ));
    ensure_clock_not_behind(&mut tx, frontier)
        .await
        .expect("equal clock accepted");
    ensure_clock_not_behind(&mut tx, frontier + 1)
        .await
        .expect("later clock accepted");
    tx.rollback().await.expect("read transaction rollback");
    verify_store(&upgraded.pool).await.expect("current lineage");
    upgraded.close().await;

    let reopened = DurableOperationStore::open(&path).await.expect("reopen");
    assert_clock_index(&reopened.pool).await;
    assert_eq!(
        reopened
            .operation(&operation.scope_id, &operation.operation_id)
            .await
            .expect("operation lookup"),
        Some(record)
    );
    assert_eq!(
        reopened
            .outbox_status(
                &operation.destination,
                &operation.scope_id,
                &operation.operation_id,
            )
            .await
            .expect("outbox lookup"),
        Some(outbox)
    );
    reopened.close().await;
}

#[tokio::test]
async fn empty_version_one_upgrade_preserves_null_clock_frontier() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let (old, _) = open_version_one_store(&path).await;
    old.close().await;

    let upgraded = DurableOperationStore::open(&path).await.expect("upgrade");
    assert_eq!(migration_versions(&upgraded.pool).await, [1, 2]);
    assert_clock_index(&upgraded.pool).await;
    let latest: Option<i64> = sqlx::query_scalar(
        "SELECT MAX(updated_at_ms) FROM operation_ledger WHERE terminal_at_ms IS NULL",
    )
    .fetch_one(&upgraded.pool)
    .await
    .expect("empty frontier");
    assert_eq!(latest, None);
    let mut tx = upgraded.pool.begin().await.expect("clock transaction");
    ensure_clock_not_behind(&mut tx, 0)
        .await
        .expect("empty frontier does not reject clock");
    tx.rollback().await.expect("rollback");
    upgraded.close().await;
}

#[tokio::test]
async fn conflicting_index_rolls_back_real_sqlx_migration() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let (old, _) = open_version_one_store(&path).await;
    let operation = intent(b"migration conflict preserves pending operation");
    let before = old
        .prepare_intent(&operation)
        .await
        .expect("prepare")
        .record;
    let outbox_before = old
        .outbox_status(
            &operation.destination,
            &operation.scope_id,
            &operation.operation_id,
        )
        .await
        .expect("outbox lookup");
    sqlx::query("CREATE INDEX operation_ledger_active_clock ON operation_ledger(destination)")
        .execute(&old.pool)
        .await
        .expect("conflicting index fixture");
    old.close().await;

    let error = DurableOperationStore::open(&path)
        .await
        .err()
        .expect("conflicting migration must fail");
    assert!(matches!(error, DurableOperationError::Corrupt(_)));
    let pool = crate::sqlite::open_durable_pool(&path)
        .await
        .expect("inspect failed upgrade");
    assert_eq!(migration_versions(&pool).await, [1]);
    let columns: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM pragma_index_info('operation_ledger_active_clock') ORDER BY seqno",
    )
    .fetch_all(&pool)
    .await
    .expect("retained conflicting index");
    assert_eq!(columns, ["destination"]);
    // Inspect the still-version-one fixture without running the new open path again.
    let unchanged = DurableOperationStore {
        pool,
        path: path.clone(),
    };
    assert_eq!(
        unchanged
            .operation(&operation.scope_id, &operation.operation_id)
            .await
            .expect("operation lookup"),
        Some(before)
    );
    assert_eq!(
        unchanged
            .outbox_status(
                &operation.destination,
                &operation.scope_id,
                &operation.operation_id,
            )
            .await
            .expect("outbox lookup"),
        outbox_before
    );
    unchanged.close().await;
}

#[tokio::test]
async fn version_one_migrator_rejects_upgraded_lineage_without_rewriting_it() {
    let directory = tempfile::tempdir().expect("tempdir");
    let path = directory.path().join("operations.sqlite3");
    let (old, old_migrator) = open_version_one_store(&path).await;
    old.close().await;

    let upgraded = DurableOperationStore::open(&path).await.expect("upgrade");
    assert!(matches!(
        old_migrator.run(&upgraded.pool).await,
        Err(sqlx::migrate::MigrateError::VersionMissing(2))
    ));
    assert_eq!(migration_versions(&upgraded.pool).await, [1, 2]);
    assert_clock_index(&upgraded.pool).await;
    verify_store(&upgraded.pool)
        .await
        .expect("rejected old migrator must not rewrite current lineage");
    upgraded.close().await;
}
