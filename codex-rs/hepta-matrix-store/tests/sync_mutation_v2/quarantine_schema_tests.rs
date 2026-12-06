use super::*;
use pretty_assertions::assert_eq;
use sqlx::migrate::Migrate;

#[tokio::test]
async fn current_0013_database_upgrades_without_rewriting_its_migration_history() -> TestResult {
    let temp = TempDir::new()?;
    let store_layout = layout(&temp, &agent()?)?;
    let root = store_layout.matrix_root();
    fs::create_dir_all(root)?;
    let path = root.join("matrix_1.sqlite3");
    let pool = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(root.to_path_buf())?)
        .open_durable_evidence_pool(&path)
        .await?;
    let mut connection = pool.acquire().await?;
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await?;
    let migrator = sqlx::migrate!("./migrations");
    for migration in migrator.iter().filter(|migration| migration.version <= 13) {
        connection.apply("_sqlx_migrations", migration).await?;
    }
    drop(connection);
    let before: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    assert_eq!(before.len(), 13);
    pool.close().await;
    let upgraded = MatrixDurableStore::open(&store_layout, MatrixDurableConfig::default()).await?;
    assert!(
        upgraded
            .redaction_quarantines(/*limit*/ 10)
            .await?
            .is_empty()
    );
    upgraded.close().await;
    let pool = open_hostile_fixture_pool(&path).await?;
    let retained: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version, checksum FROM _sqlx_migrations WHERE version <= 13 ORDER BY version",
    )
    .fetch_all(&pool)
    .await?;
    assert_eq!(retained, before);
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM _sqlx_migrations WHERE version = 14 AND success = 1",
        )
        .fetch_one(&pool)
        .await?,
        1
    );
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn quarantine_schema_cannot_be_replaced_by_same_name_permissive_objects() -> TestResult {
    for (remove, counterfeit) in [
        (
            "DROP TRIGGER matrix_redaction_quarantines_guard_insert",
            "CREATE TRIGGER matrix_redaction_quarantines_guard_insert BEFORE INSERT ON matrix_redaction_quarantines BEGIN SELECT 1; END",
        ),
        (
            "DROP TRIGGER matrix_redaction_quarantines_no_delete",
            "CREATE TRIGGER matrix_redaction_quarantines_no_delete BEFORE DELETE ON matrix_redaction_quarantines BEGIN SELECT 1; END",
        ),
        (
            "DROP VIEW matrix_sendable_outbox_v2",
            "CREATE VIEW matrix_sendable_outbox_v2 AS SELECT * FROM outbox_messages",
        ),
    ] {
        let temp = TempDir::new()?;
        let store_layout = layout(&temp, &agent()?)?;
        let store = MatrixDurableStore::open(&store_layout, MatrixDurableConfig::default()).await?;
        let path = store.path().to_path_buf();
        store.close().await;
        let pool = open_hostile_fixture_pool(&path).await?;
        let mut tx = pool.begin_with("BEGIN IMMEDIATE").await?;
        sqlx::query(remove).execute(&mut *tx).await?;
        sqlx::query(counterfeit).execute(&mut *tx).await?;
        tx.commit().await?;
        pool.close().await;
        assert!(matches!(
            MatrixDurableStore::open(&store_layout, MatrixDurableConfig::default()).await,
            Err(MatrixDurableError::Corrupt)
        ));
    }
    Ok(())
}
