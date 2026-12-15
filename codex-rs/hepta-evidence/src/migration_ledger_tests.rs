use std::path::PathBuf;

use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use sqlx::SqlitePool;
use sqlx::migrate::Migrate;
use tempfile::TempDir;

use super::MIGRATOR;
use crate::EvidenceError;
use crate::HeptaEvidenceStore;
use crate::recovery_frontier::EVIDENCE_DATABASE_LINEAGE;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;
type LedgerRows = Vec<(i64, String, bool, Vec<u8>)>;
type SchemaRows = Vec<(String, String, String, Option<String>)>;

async fn legacy_store(temp: &TempDir) -> TestResult<(SqliteConfig, PathBuf, SqlitePool)> {
    let sqlite =
        SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(temp.path().to_path_buf())?);
    let path = sqlite.home().join(EVIDENCE_DATABASE_LINEAGE);
    let pool = sqlite.open_durable_evidence_pool(&path).await?;
    {
        let mut connection = pool.acquire().await?;
        connection
            .ensure_migrations_table("_sqlx_migrations")
            .await?;
        for migration in MIGRATOR.iter().filter(|migration| migration.version <= 12) {
            connection.apply("_sqlx_migrations", migration).await?;
        }
    }
    Ok((sqlite, path, pool))
}

async fn database_identity(pool: &SqlitePool) -> TestResult<(LedgerRows, SchemaRows)> {
    let ledger = sqlx::query_as(
        "SELECT version, description, success, checksum FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await?;
    let schema =
        sqlx::query_as("SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY type, name")
            .fetch_all(pool)
            .await?;
    Ok((ledger, schema))
}

#[derive(Clone, Copy, Debug)]
enum Corruption {
    Checksum,
    Description,
    Unsuccessful,
    UnknownVersion,
}

#[tokio::test]
async fn invalid_existing_ledger_entries_do_not_apply_pending_migrations() -> TestResult<()> {
    for corruption in [
        Corruption::Checksum,
        Corruption::Description,
        Corruption::Unsuccessful,
        Corruption::UnknownVersion,
    ] {
        let temp = TempDir::new()?;
        let (sqlite, path, pool) = legacy_store(&temp).await?;
        let latest = MIGRATOR.iter().last().expect("current migration inventory");
        let mut version = latest.version;
        let mut description = latest.description.to_string();
        let mut success = true;
        let mut checksum = latest.checksum.to_vec();
        match corruption {
            Corruption::Checksum => checksum[0] ^= 1,
            Corruption::Description => description.push_str(" mismatched identity"),
            Corruption::Unsuccessful => success = false,
            Corruption::UnknownVersion => version += 1,
        }
        sqlx::query(
            "INSERT INTO _sqlx_migrations
             (version, description, success, checksum, execution_time)
             VALUES (?, ?, ?, ?, 0)",
        )
        .bind(version)
        .bind(description)
        .bind(success)
        .bind(checksum)
        .execute(&pool)
        .await?;
        let before = database_identity(&pool).await?;
        pool.close().await;

        let error = match HeptaEvidenceStore::open(&sqlite).await {
            Ok(_) => panic!("invalid existing migration must be rejected: {corruption:?}"),
            Err(error) => error,
        };
        assert!(matches!(error, EvidenceError::Corrupt(_)), "{error:?}");
        let reopened = sqlite.open_read_only_pool(&path).await?;
        assert_eq!(
            database_identity(&reopened).await?,
            before,
            "{corruption:?}"
        );
        reopened.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn a_failed_upgrade_rolls_back_earlier_pending_migrations() -> TestResult<()> {
    let temp = TempDir::new()?;
    let (sqlite, path, pool) = legacy_store(&temp).await?;
    // Migration 0013 succeeds, then 0014 encounters this incompatible table.
    sqlx::query("CREATE TABLE evidence_publication_owner(probe INTEGER)")
        .execute(&pool)
        .await?;
    let before = database_identity(&pool).await?;
    pool.close().await;

    assert!(
        HeptaEvidenceStore::open(&sqlite).await.is_err(),
        "an incompatible existing table must reject the upgrade"
    );
    let reopened = sqlite.open_read_only_pool(&path).await?;
    assert_eq!(database_identity(&reopened).await?, before);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn restored_migration_gaps_preserve_current_authbus_state() -> TestResult<()> {
    let temp = TempDir::new()?;
    let (sqlite, _path, pool) = legacy_store(&temp).await?;
    {
        let mut connection = pool.acquire().await?;
        for migration in MIGRATOR.iter().filter(|migration| migration.version >= 18) {
            connection.apply("_sqlx_migrations", migration).await?;
        }
    }
    const RETAINED_OBSERVATION: i64 = 9_000_000_000_000;
    sqlx::query(
        "UPDATE authbus_time_floor SET observed_at_ms = ?, revision = revision + 1
         WHERE singleton = 1",
    )
    .bind(RETAINED_OBSERVATION)
    .execute(&pool)
    .await?;
    let (before_ledger, _) = database_identity(&pool).await?;
    let before_floor: (i64, i64) = sqlx::query_as(
        "SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1",
    )
    .fetch_one(&pool)
    .await?;
    pool.close().await;

    let store = HeptaEvidenceStore::open(&sqlite).await?;
    let (after_ledger, _) = database_identity(&store.pool).await?;
    assert_eq!(after_ledger.len(), MIGRATOR.iter().count());
    for row in before_ledger {
        assert!(after_ledger.contains(&row), "existing ledger row changed");
    }
    let after_floor: (i64, i64) = sqlx::query_as(
        "SELECT observed_at_ms, revision FROM authbus_time_floor WHERE singleton = 1",
    )
    .fetch_one(&store.pool)
    .await?;
    assert_eq!(after_floor, before_floor);
    store.close().await;
    Ok(())
}
