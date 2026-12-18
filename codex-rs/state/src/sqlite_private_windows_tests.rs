//! Windows file identity and lifetime checks against real SQLite handles.

use super::SqliteConfig;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use codex_utils_path::create_private_state_child;
use codex_utils_path::create_private_state_directory;
use pretty_assertions::assert_eq;
use sqlx::Connection;
use std::path::PathBuf;
use std::time::Duration;

struct PrivateDatabaseFixture {
    root: PathBuf,
    path: PathBuf,
    config: SqliteConfig,
}

impl PrivateDatabaseFixture {
    fn new() -> anyhow::Result<Self> {
        let raw_root = unique_temp_dir();
        let directory = create_private_state_directory(&raw_root)?;
        let root = raw_root.canonicalize()?;
        let path = root.join("authority.sqlite3");
        let file = create_private_state_child(&directory, "authority.sqlite3")?;
        file.sync_all()?;
        directory.sync_all()?;
        let config = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(root.clone())?);
        Ok(Self { root, path, config })
    }
}

impl Drop for PrivateDatabaseFixture {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.root);
    }
}

#[tokio::test]
async fn private_windows_pool_preserves_five_connection_profile_and_cold_reopen()
-> anyhow::Result<()> {
    let fixture = PrivateDatabaseFixture::new()?;
    let pool = fixture
        .config
        .open_private_windows_durable_evidence_pool(&fixture.path)
        .await?;
    sqlx::query("CREATE TABLE retained (value INTEGER NOT NULL)")
        .execute(&pool)
        .await?;
    sqlx::query("INSERT INTO retained VALUES (17)")
        .execute(&pool)
        .await?;
    let mut connections = Vec::with_capacity(/*capacity*/ 5);
    for _ in 0..5 {
        let mut connection = pool.acquire().await?;
        assert_eq!(
            sqlx::query_scalar::<_, String>("PRAGMA journal_mode")
                .fetch_one(&mut *connection)
                .await?,
            "wal"
        );
        for (pragma, expected) in [
            ("PRAGMA synchronous", 2_i64),
            ("PRAGMA foreign_keys", 1),
            ("PRAGMA recursive_triggers", 1),
            ("PRAGMA busy_timeout", 5_000),
        ] {
            assert_eq!(
                sqlx::query_scalar::<_, i64>(pragma)
                    .fetch_one(&mut *connection)
                    .await?,
                expected
            );
        }
        connections.push(connection);
    }
    assert!(
        tokio::time::timeout(Duration::from_millis(/*millis*/ 100), pool.acquire())
            .await
            .is_err()
    );
    drop(connections);
    pool.close().await;
    drop(pool);
    for name in [
        "authority.sqlite3",
        "authority.sqlite3-wal",
        "authority.sqlite3-shm",
    ] {
        assert!(fixture.root.join(name).is_file());
    }
    let reopened = fixture
        .config
        .open_private_windows_durable_evidence_pool(&fixture.path)
        .await?;
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT value FROM retained")
            .fetch_one(&reopened)
            .await?,
        17
    );
    reopened.close().await;
    drop(reopened);
    Ok(())
}

#[tokio::test]
async fn private_windows_pool_rejects_foreign_home_and_hard_links_without_writes()
-> anyhow::Result<()> {
    let fixture = PrivateDatabaseFixture::new()?;
    let other = PrivateDatabaseFixture::new()?;
    let original = std::fs::read(&fixture.path)?;
    assert!(
        other
            .config
            .open_private_windows_durable_evidence_pool(&fixture.path)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(&fixture.path)?, original);
    assert_eq!(std::fs::read_dir(&fixture.root)?.count(), 1);
    std::fs::hard_link(&fixture.path, fixture.root.join("alias.sqlite3"))?;
    assert!(
        fixture
            .config
            .open_private_windows_durable_evidence_pool(&fixture.path)
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(&fixture.path)?, original);
    assert_eq!(std::fs::read_dir(&fixture.root)?.count(), 2);
    Ok(())
}

#[tokio::test]
async fn detached_windows_sqlite_connection_retains_names_until_native_close() -> anyhow::Result<()>
{
    let mut fixture = PrivateDatabaseFixture::new()?;
    let pool = fixture
        .config
        .open_private_windows_durable_evidence_pool(&fixture.path)
        .await?;
    let mut connection = pool.acquire().await?.detach();
    drop(pool);
    for name in [
        "authority.sqlite3",
        "authority.sqlite3-wal",
        "authority.sqlite3-shm",
    ] {
        let path = fixture.root.join(name);
        assert!(std::fs::rename(&path, path.with_extension("moved")).is_err());
    }
    let moved = fixture.root.with_extension("released");
    assert!(std::fs::rename(&fixture.root, &moved).is_err());
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT 17")
            .fetch_one(&mut connection)
            .await?,
        17
    );
    connection.close().await?;
    // An options clone can briefly outlive pool drop, but must also release.
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            match std::fs::rename(&fixture.root, &moved) {
                Ok(()) => break,
                Err(_) => tokio::time::sleep(Duration::from_millis(/*millis*/ 10)).await,
            }
        }
    })
    .await?;
    fixture.root = moved;
    Ok(())
}
