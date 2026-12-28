use super::*;
use crate::AutomationTaskPageV1;
use pretty_assertions::assert_eq;
use sqlx::migrate::Migrate;

#[tokio::test]
async fn current_v28_upgrades_listing_without_rewriting_tasks_or_migration_history()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().canonicalize()?.join("owner");
    create_private_directory(&root)?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let pool = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(root.clone())?)
        .open_durable_evidence_pool(&root.join(AUTOMATION_DB_FILENAME))
        .await?;
    let mut connection = pool.acquire().await?;
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await?;
    assert_eq!(
        MIGRATOR
            .iter()
            .filter(|migration| migration.version <= 28)
            .count(),
        28
    );
    for migration in MIGRATOR.iter().filter(|migration| migration.version <= 28) {
        connection.apply("_sqlx_migrations", migration).await?;
    }
    sqlx::query("INSERT INTO automation_meta VALUES (1, 28, ?)")
        .bind(owner.as_str())
        .execute(&mut *connection)
        .await?;
    let task_id = AutomationTaskId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30")?;
    sqlx::query(
        "INSERT INTO automation_tasks (
             task_id, owner_agent_id, thread_id, prompt, schedule_kind, interval_ms,
             state, next_run_at_ms, next_occurrence, created_at_ms, updated_at_ms
         ) VALUES (?, ?, '019153a4-3088-7e03-a56a-9b1964f75ddd',
                   'retained v28 task', 'once', NULL, 'enabled', 4000000000000, 1, 10, 10)",
    )
    .bind(task_id.to_string())
    .bind(owner.as_str())
    .execute(&mut *connection)
    .await?;
    let absent: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'automation_tasks_listing_idx'",
    )
    .fetch_one(&mut *connection)
    .await?;
    assert_eq!(absent, 0);
    let before: Vec<(i64, String, String, Vec<u8>, bool, i64)> = sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), checksum, success, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(&mut *connection)
    .await?;
    let original = task_from_row(
        &sqlx::query(TASK_SELECT_BY_ID)
            .bind(task_id.to_string())
            .fetch_one(&mut *connection)
            .await?,
        &owner,
    )?;
    drop(connection);
    pool.close().await;

    for _ in 0..2 {
        let store = AutomationStore::open_root(root.clone(), owner.clone()).await?;
        let after: Vec<(i64, String, String, Vec<u8>, bool, i64)> = sqlx::query_as(
            "SELECT version, description, CAST(installed_on AS TEXT), checksum, success, execution_time
             FROM _sqlx_migrations WHERE version <= 28 ORDER BY version",
        )
        .fetch_all(&store.pool)
        .await?;
        assert_eq!(after, before);
        assert_eq!(store.task(task_id).await?, Some(original.clone()));
        let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&store.pool)
            .await?;
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM _sqlx_migrations")
            .fetch_one(&store.pool)
            .await?;
        assert_eq!(count, 29);
        assert_eq!(
            store.list_task_page_v1(32, None, 4096).await?,
            AutomationTaskPageV1 {
                tasks: vec![original.clone()],
                next_cursor: None
            }
        );
        store.close().await;
    }
    Ok(())
}
