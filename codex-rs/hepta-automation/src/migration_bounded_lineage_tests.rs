//! Cold reopen of both exact bounded-circuit SQL histories.
use pretty_assertions::assert_eq;

use super::*;

type MigrationRow = (i64, String, String, bool, Vec<u8>, i64);

pub(super) async fn original_bounded_pool(cut: i64) -> FixtureResult<(SqlitePool, TempDir)> {
    let (pool, home) = historical_pool(false).await?;
    let mut connection = pool.acquire().await?;
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=22).contains(&migration.version))
    {
        connection.apply("_sqlx_migrations", migration).await?;
    }
    let mut bounded = LEGACY_MIGRATOR
        .iter()
        .find(|migration| migration.version == 24)
        .ok_or("original compound bounded SQL")?
        .clone();
    bounded.version = 23;
    connection.apply("_sqlx_migrations", &bounded).await?;
    for (version, source) in [(24, 29), (25, 30)] {
        if version <= cut {
            let mut migration = MIGRATOR
                .iter()
                .find(|migration| migration.version == source)
                .ok_or("original listing SQL")?
                .clone();
            migration.version = version;
            connection.apply("_sqlx_migrations", &migration).await?;
        }
    }
    sqlx::query(
        "INSERT INTO automation_tasks
         (task_id,owner_agent_id,thread_id,prompt,schedule_kind,state,next_occurrence,created_at_ms,updated_at_ms)
         VALUES ('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30',
                 '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12',
                 'retained-bound-thread','retained bound task','once','cancelled',1,10,20)",
    )
    .execute(&mut *connection)
    .await?;
    drop(connection);
    Ok((pool, home))
}

async fn original_bounded_history(cut: i64) -> FixtureResult<(SqlitePool, TempDir)> {
    let (pool, home) = original_bounded_pool(cut).await?;
    let mut connection = pool.acquire().await?;
    // Historical SQL records test retention only; these bytes are never
    // offered as a current execution or learning qualification.
    let owner = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
    let digest = "1".repeat(64);
    sqlx::query("INSERT INTO bounded_circuit_v2_definitions VALUES(?, 'retained', 1, ?, '{}')")
        .bind(owner)
        .bind(&digest)
        .execute(&mut *connection)
        .await?;
    sqlx::query("INSERT INTO bounded_circuit_v2_runs VALUES(?, 'retained-run', ?, 0, '{}', ?, ?)")
        .bind(owner)
        .bind(&digest)
        .bind(&digest)
        .bind(&digest)
        .execute(&mut *connection)
        .await?;
    sqlx::query(
        "INSERT INTO bounded_circuit_learning_outbox_v1
         (owner_agent_id,run_id,intent_json,request_digest,acknowledged_head,retired)
         VALUES(?, 'retained-run', '{}', ?, ?, 1)",
    )
    .bind(owner)
    .bind(&digest)
    .bind(&digest)
    .execute(&mut *connection)
    .await?;
    drop(connection);
    Ok((pool, home))
}

async fn rows(pool: &SqlitePool) -> FixtureResult<Vec<MigrationRow>> {
    Ok(sqlx::query_as(
        "SELECT version,description,CAST(installed_on AS TEXT),success,checksum,execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await?)
}

#[tokio::test]
async fn every_original_bounded_cut_reopens_without_fabricating_applied_sql() -> FixtureResult<()> {
    for cut in [23, 24, 25] {
        for after_rebind in [false, true] {
            let (pool, _home) = original_bounded_history(cut).await?;
            let before = rows(&pool).await?;
            let original_outbox: (String, String, String, String, String, i64) = sqlx::query_as(
                "SELECT owner_agent_id,run_id,intent_json,request_digest,acknowledged_head,retired
                 FROM bounded_circuit_learning_outbox_v1",
            )
            .fetch_one(&pool)
            .await?;
            if after_rebind {
                reconcile_legacy_migration_ids(&pool).await?;
                let rebound = rows(&pool).await?;
                reconcile_legacy_migration_ids(&pool).await?;
                assert_eq!(rows(&pool).await?, rebound);
            }
            let destination = tempfile::tempdir()?;
            let root = destination.path().canonicalize()?;
            sqlx::query("VACUUM INTO ?")
                .bind(root.join(AUTOMATION_DB_FILENAME).to_str().ok_or("path")?)
                .execute(&pool)
                .await?;
            pool.close().await;
            let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
            for _ in 0..2 {
                let store = AutomationStore::open_root(root.clone(), owner.clone()).await?;
                let after = rows(&store.pool).await?;
                for original in &before {
                    let mut expected = original.clone();
                    expected.0 = match original.0 {
                        23 => 24,
                        24 => 29,
                        25 => 30,
                        value => value,
                    };
                    assert_eq!(
                        after.iter().find(|row| row.0 == expected.0),
                        Some(&expected),
                        "only the original version changes at cut {cut}"
                    );
                }
                assert_eq!(after.len(), MIGRATOR.iter().count());
                let retained: (String, String, String, String, String, i64) = sqlx::query_as(
                    "SELECT owner_agent_id,run_id,intent_json,request_digest,acknowledged_head,retired
                     FROM circuit_learning_outbox_v1",
                )
                .fetch_one(&store.pool)
                .await?;
                assert_eq!(retained, original_outbox);
                let obsolete_table: i64 = sqlx::query_scalar(
                    "SELECT COUNT(*) FROM sqlite_master
                     WHERE type='table' AND name='bounded_circuit_learning_outbox_v1'",
                )
                .fetch_one(&store.pool)
                .await?;
                assert_eq!(
                    obsolete_table, 0,
                    "one current delivery owner after transfer"
                );
                let page = store.list_task_page_v1(2, None, 65_536).await?;
                assert_eq!(page.tasks.len(), 1);
                assert_eq!(page.tasks[0].thread_id, "retained-bound-thread");
                assert_eq!(page.tasks[0].prompt, "retained bound task");
                assert!(page.next_cursor.is_none());
                let original = LEGACY_MIGRATOR
                    .iter()
                    .find(|migration| migration.version == 24)
                    .ok_or("original bounded SQL")?;
                let applied: Vec<u8> =
                    sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version=24")
                        .fetch_one(&store.pool)
                        .await?;
                assert_eq!(applied, original.checksum.as_ref());
                let schema: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
                    .fetch_one(&store.pool)
                    .await?;
                assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
                store.close().await;
            }
        }
    }
    Ok(())
}

#[tokio::test]
async fn unknown_dirty_or_duplicate_bounded_history_is_not_relabelled() -> FixtureResult<()> {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum=x'00' WHERE version=23",
        "UPDATE _sqlx_migrations SET success=0 WHERE version=23",
        "INSERT INTO _sqlx_migrations SELECT 29,description,installed_on,success,checksum,execution_time FROM _sqlx_migrations WHERE version=24",
    ] {
        let (pool, _home) = original_bounded_history(25).await?;
        sqlx::query(mutation).execute(&pool).await?;
        let before = rows(&pool).await?;
        assert!(matches!(
            reconcile_legacy_migration_ids(&pool).await,
            Err(AutomationError::Corrupt)
        ));
        assert_eq!(rows(&pool).await?, before);
        let metadata: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
            .fetch_one(&pool)
            .await?;
        assert_eq!(metadata, 25);
        let retired: i64 =
            sqlx::query_scalar("SELECT retired FROM bounded_circuit_learning_outbox_v1")
                .fetch_one(&pool)
                .await?;
        assert_eq!(retired, 1);
        pool.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn bounded_rebind_and_late_current_ddl_roll_back_together() -> FixtureResult<()> {
    let (pool, _home) = original_bounded_history(25).await?;
    sqlx::query("CREATE INDEX circuit_learning_outbox_pending_v1 ON automation_tasks(task_id)")
        .execute(&pool)
        .await?;
    let before = rows(&pool).await?;
    let schema_before: Vec<(String, Option<String>)> =
        sqlx::query_as("SELECT name,sql FROM sqlite_master ORDER BY name")
            .fetch_all(&pool)
            .await?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    assert!(matches!(
        open::migrate_owner(&pool, &owner).await,
        Err(AutomationError::Unavailable)
    ));
    assert_eq!(rows(&pool).await?, before);
    let schema_after: Vec<(String, Option<String>)> =
        sqlx::query_as("SELECT name,sql FROM sqlite_master ORDER BY name")
            .fetch_all(&pool)
            .await?;
    assert_eq!(schema_after, schema_before);
    let metadata: i64 = sqlx::query_scalar("SELECT schema_version FROM automation_meta")
        .fetch_one(&pool)
        .await?;
    assert_eq!(metadata, 25);
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn original_checksum_alone_cannot_skip_missing_compound_schema() -> FixtureResult<()> {
    let (pool, _home) = historical_pool(false).await?;
    let mut connection = pool.acquire().await?;
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=24).contains(&migration.version))
    {
        connection.apply("_sqlx_migrations", migration).await?;
    }
    let original = LEGACY_MIGRATOR
        .iter()
        .find(|migration| migration.version == 24)
        .ok_or("original compound SQL")?;
    sqlx::query("UPDATE _sqlx_migrations SET checksum=? WHERE version=24")
        .bind(original.checksum.as_ref())
        .execute(&mut *connection)
        .await?;
    drop(connection);
    let before = rows(&pool).await?;
    assert!(matches!(
        reconcile_legacy_migration_ids(&pool).await,
        Err(AutomationError::Corrupt)
    ));
    assert_eq!(rows(&pool).await?, before);
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn occupied_delivery_transfer_rolls_back_without_replacing_original_ack() -> FixtureResult<()>
{
    let (pool, _home) = original_bounded_history(25).await?;
    reconcile_legacy_migration_ids(&pool).await?;
    let mut connection = pool.acquire().await?;
    for migration in MIGRATOR
        .iter()
        .filter(|migration| matches!(migration.version, 25 | 26))
    {
        connection.apply("_sqlx_migrations", migration).await?;
    }
    sqlx::query(
        "INSERT INTO circuit_learning_outbox_v1
         (owner_agent_id,run_id,intent_json,request_digest,acknowledged_head,retired)
         SELECT owner_agent_id,run_id,intent_json,NULL,NULL,0
         FROM bounded_circuit_learning_outbox_v1",
    )
    .execute(&mut *connection)
    .await?;
    drop(connection);
    let before = rows(&pool).await?;
    let schema_before: Vec<(String, Option<String>)> =
        sqlx::query_as("SELECT name,sql FROM sqlite_master ORDER BY name")
            .fetch_all(&pool)
            .await?;
    let old_ack: (String, String, i64) = sqlx::query_as(
        "SELECT request_digest,acknowledged_head,retired
         FROM bounded_circuit_learning_outbox_v1",
    )
    .fetch_one(&pool)
    .await?;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    assert!(matches!(
        open::migrate_owner(&pool, &owner).await,
        Err(AutomationError::Unavailable)
    ));
    assert_eq!(rows(&pool).await?, before);
    let schema_after: Vec<(String, Option<String>)> =
        sqlx::query_as("SELECT name,sql FROM sqlite_master ORDER BY name")
            .fetch_all(&pool)
            .await?;
    assert_eq!(schema_after, schema_before);
    let retained_ack: (String, String, i64) = sqlx::query_as(
        "SELECT request_digest,acknowledged_head,retired
         FROM bounded_circuit_learning_outbox_v1",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(retained_ack, old_ack);
    let current: (Option<String>, Option<String>, i64) = sqlx::query_as(
        "SELECT request_digest,acknowledged_head,retired FROM circuit_learning_outbox_v1",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(current, (None, None, 0));
    pool.close().await;
    Ok(())
}
