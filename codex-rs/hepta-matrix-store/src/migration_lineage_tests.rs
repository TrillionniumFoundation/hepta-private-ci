use super::*;
use pretty_assertions::assert_eq;
use sqlx::migrate::Migrate;

const OWNER: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
type MigrationRecord = (i64, String, String, bool, Vec<u8>, i64);
type SchemaRecord = (String, String, String, String);
type BindingRecord = (String, String, String, i64, i64, i64);
type Snapshot = (Vec<MigrationRecord>, Vec<SchemaRecord>, Vec<BindingRecord>);

async fn inspect(root: &Path) -> TestResult<SqlitePool> {
    Ok(
        SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(root.to_path_buf())?)
            .open_durable_evidence_pool(&root.join(MATRIX_DB_FILENAME))
            .await?,
    )
}

async fn original_history(legacy: bool) -> TestResult<(tempfile::TempDir, SqlitePool)> {
    original_history_with_owner(legacy, true).await
}

async fn original_history_with_owner(
    legacy: bool,
    initialize_owner: bool,
) -> TestResult<(tempfile::TempDir, SqlitePool)> {
    let root = tempfile::tempdir_in(std::env::temp_dir().canonicalize()?)?;
    create_private_directory(root.path())?;
    let pool = inspect(root.path()).await?;
    MIGRATOR.run_to(if legacy { 16 } else { 19 }, &pool).await?;
    if legacy {
        let mut original = MIGRATOR
            .iter()
            .find(|migration| migration.version == 20)
            .ok_or("missing original index SQL")?
            .clone();
        original.version = 17;
        let mut connection = pool.acquire().await?;
        connection.apply("_sqlx_migrations", &original).await?;
    }
    if initialize_owner {
        sqlx::query(
            "INSERT INTO matrix_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
        )
        .bind(OWNER)
        .execute(&pool)
        .await?;
    }
    sqlx::query(
        "INSERT INTO room_bindings
        (room_id, owner_agent_id, agent_user_id, revision, generation, changed_at_ms)
        VALUES ('!retained-lineage:example.test', ?, '@agent:example.test', 1, 1, 42)",
    )
    .bind(OWNER)
    .execute(&pool)
    .await?;
    Ok((root, pool))
}

async fn history(pool: &SqlitePool) -> TestResult<Vec<MigrationRecord>> {
    Ok(sqlx::query_as(
        "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
        FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await?)
}

async fn bindings(pool: &SqlitePool) -> TestResult<Vec<BindingRecord>> {
    Ok(sqlx::query_as(
        "SELECT room_id, owner_agent_id, agent_user_id, revision, generation, changed_at_ms
        FROM room_bindings ORDER BY room_id",
    )
    .fetch_all(pool)
    .await?)
}

async fn snapshot(pool: &SqlitePool) -> TestResult<Snapshot> {
    let schema = sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM main.sqlite_schema
        WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(pool)
    .await?;
    Ok((history(pool).await?, schema, bindings(pool).await?))
}

async fn reopen(root: &Path, owner: &str) -> Result<MatrixDurableStore, MatrixDurableError> {
    MatrixDurableStore::open_root(
        root.to_path_buf(),
        AgentId::parse(owner).map_err(|_| MatrixDurableError::Invalid)?,
        MatrixDurableConfig::default(),
    )
    .await
}

#[tokio::test]
async fn both_original_lineages_keep_every_journal_field_and_nonempty_binding() -> TestResult {
    for legacy in [false, true] {
        let (root, pool) = original_history(legacy).await?;
        let old_history = history(&pool).await?;
        let old_bindings = bindings(&pool).await?;
        assert_eq!(old_bindings.len(), 1);
        pool.close().await;
        let store = reopen(root.path(), OWNER).await?;
        let upgraded = history(&store.pool).await?;
        for old in old_history {
            let mut expected = old;
            if legacy && expected.0 == 17 {
                expected.0 = 20;
            }
            assert_eq!(
                upgraded.iter().find(|row| row.0 == expected.0),
                Some(&expected)
            );
        }
        assert_eq!(upgraded.len(), MIGRATOR.iter().count());
        assert_eq!(bindings(&store.pool).await?, old_bindings);
        for (name, count) in [
            ("outbox_txns_by_message", 0),
            ("matrix_redaction_quarantines", 1),
        ] {
            assert_eq!(
                sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM sqlite_master WHERE name = ?")
                    .bind(name)
                    .fetch_one(&store.pool)
                    .await?,
                count
            );
        }
        store.close().await;
        let reopened = reopen(root.path(), OWNER).await?;
        assert_eq!(history(&reopened.pool).await?, upgraded);
        assert_eq!(bindings(&reopened.pool).await?, old_bindings);
        reopened.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn foreign_owner_cannot_change_a_recognized_legacy_history() -> TestResult {
    let (root, pool) = original_history(true).await?;
    let before = snapshot(&pool).await?;
    pool.close().await;
    assert_eq!(
        reopen(root.path(), "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")
            .await
            .err(),
        Some(MatrixDurableError::AccessDenied)
    );
    let pool = inspect(root.path()).await?;
    assert_eq!(snapshot(&pool).await?, before);
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn unknown_dirty_mixed_and_truncated_lineages_are_unchanged_on_refusal() -> TestResult {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 17",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 17",
        "DELETE FROM _sqlx_migrations WHERE version = 8",
        "INSERT INTO _sqlx_migrations (version, description, installed_on, success, checksum, execution_time)
         SELECT 20, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 17",
        "INSERT INTO _sqlx_migrations (version, description, installed_on, success, checksum, execution_time)
         SELECT 21, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 17",
    ] {
        let (root, pool) = original_history(true).await?;
        sqlx::query(mutation).execute(&pool).await?;
        let before = snapshot(&pool).await?;
        pool.close().await;
        assert_eq!(reopen(root.path(), OWNER).await.err(), Some(MatrixDurableError::Corrupt));
        let pool = inspect(root.path()).await?;
        assert_eq!(snapshot(&pool).await?, before);
        pool.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn later_migration_failure_rolls_back_identity_and_all_schema_changes() -> TestResult {
    let (root, pool) = original_history(true).await?;
    sqlx::query(
        "CREATE TRIGGER fail_canonical_18 BEFORE INSERT ON _sqlx_migrations
        WHEN NEW.version = 18 BEGIN SELECT RAISE(ABORT, 'expected migration fault'); END",
    )
    .execute(&pool)
    .await?;
    let before = snapshot(&pool).await?;
    pool.close().await;
    assert_eq!(
        reopen(root.path(), OWNER).await.err(),
        Some(MatrixDurableError::Unavailable)
    );
    let pool = inspect(root.path()).await?;
    assert_eq!(snapshot(&pool).await?, before);
    sqlx::query("DROP TRIGGER fail_canonical_18")
        .execute(&pool)
        .await?;
    pool.close().await;
    let recovered = reopen(root.path(), OWNER).await?;
    assert_eq!(
        history(&recovered.pool).await?.len(),
        MIGRATOR.iter().count()
    );
    recovered.close().await;
    Ok(())
}

#[tokio::test]
async fn historical_schema_without_a_durable_owner_is_rejected_without_changes() -> TestResult {
    for legacy in [false, true] {
        let (root, pool) = original_history_with_owner(legacy, false).await?;
        let before = snapshot(&pool).await?;
        assert_eq!(
            sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_meta")
                .fetch_one(&pool)
                .await?,
            0
        );
        pool.close().await;
        assert_eq!(
            reopen(root.path(), OWNER).await.err(),
            Some(MatrixDurableError::Corrupt)
        );
        let pool = inspect(root.path()).await?;
        assert_eq!(snapshot(&pool).await?, before);
        assert_eq!(
            sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_meta")
                .fetch_one(&pool)
                .await?,
            0
        );
        pool.close().await;
    }
    Ok(())
}
