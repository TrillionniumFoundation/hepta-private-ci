use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::SqliteConfig;

#[tokio::test]
async fn guarded_evidence_connections_preserve_recursive_delete_protection() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let home = scopeguard::guard(home, |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let canonical_home = home.canonicalize()?;
    let config = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(canonical_home.clone())?);
    let guarded = config
        .open_durable_evidence_pool_guarded(&canonical_home.join("guarded-union.sqlite3"), || true)
        .await?;
    // SQLx splits the query before percent-decoding the SQLite filename.
    let compaction_url = format!(
        "sqlite://{}",
        canonical_home
            .join("compaction-union.sqlite3")
            .to_string_lossy()
            .replace('%', "%25")
            .replace('?', "%3F")
    );
    let compaction = SqliteConfig::open_compaction_pool(&compaction_url).await?;
    for (kind, pool, connections) in [("guarded", guarded, 5), ("compaction", compaction, 4)] {
        sqlx::query("CREATE TABLE immutable_guard (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
            .execute(&pool)
            .await?;
        sqlx::query(
            "CREATE TRIGGER immutable_guard_no_delete BEFORE DELETE ON immutable_guard
         BEGIN SELECT RAISE(ABORT, 'immutable row'); END",
        )
        .execute(&pool)
        .await?;
        sqlx::query("INSERT INTO immutable_guard VALUES (1, 'original')")
            .execute(&pool)
            .await?;

        let mut held = Vec::new();
        for _ in 0..connections {
            held.push(pool.acquire().await?);
        }
        for connection in &mut held {
            let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
                .fetch_one(&mut **connection)
                .await?;
            assert_eq!(recursive, 1, "{kind} connection");
            assert!(
                sqlx::query("INSERT OR REPLACE INTO immutable_guard VALUES (1, 'replacement')")
                    .execute(&mut **connection)
                    .await
                    .is_err()
            );
            let rows: Vec<(i64, String)> =
                sqlx::query_as("SELECT id, value FROM immutable_guard ORDER BY id")
                    .fetch_all(&mut **connection)
                    .await?;
            assert_eq!(rows, vec![(1, "original".to_owned())]);
        }
        drop(held);
        pool.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn read_barrier_excludes_writers_and_observer_remains_read_only() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let home = scopeguard::guard(home, |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let canonical_home = home.canonicalize()?;
    let config = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(canonical_home.clone())?);
    let path = canonical_home.join("read-barrier-union.sqlite3");
    let pool = config
        .open_durable_evidence_pool_guarded(&path, || true)
        .await?;
    sqlx::query("CREATE TABLE barrier_probe (value INTEGER NOT NULL)")
        .execute(&pool)
        .await?;
    sqlx::query("INSERT INTO barrier_probe VALUES (1)")
        .execute(&pool)
        .await?;
    let observer = config.open_durable_observation_pool(&path).await?;
    let barrier = config.open_durable_read_barrier(&path).await?;
    let mut transaction = barrier.begin().await?;
    let mut writer = pool.acquire().await?;
    sqlx::query("PRAGMA busy_timeout=25")
        .execute(&mut *writer)
        .await?;
    assert!(
        sqlx::query("INSERT INTO barrier_probe VALUES (2)")
            .execute(&mut *writer)
            .await
            .is_err()
    );
    assert!(
        sqlx::query("INSERT INTO barrier_probe VALUES (3)")
            .execute(&observer)
            .await
            .is_err()
    );
    assert!(
        sqlx::query("INSERT INTO barrier_probe VALUES (4)")
            .execute(&mut *transaction)
            .await
            .is_err()
    );
    let rows: Vec<i64> = sqlx::query_scalar("SELECT value FROM barrier_probe ORDER BY value")
        .fetch_all(&observer)
        .await?;
    assert_eq!(rows, vec![1]);
    transaction.rollback().await?;
    sqlx::query("INSERT INTO barrier_probe VALUES (2)")
        .execute(&mut *writer)
        .await?;
    let rows: Vec<i64> = sqlx::query_scalar("SELECT value FROM barrier_probe ORDER BY value")
        .fetch_all(&observer)
        .await?;
    assert_eq!(rows, vec![1, 2]);
    drop(writer);
    observer.close().await;
    barrier.close().await;
    pool.close().await;
    Ok(())
}
