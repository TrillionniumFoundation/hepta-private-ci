use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;

use crate::runtime::test_support::unique_temp_dir;
use crate::sqlite::SqliteConfig;

fn assert_commit_hook_rejected<T>(result: Result<T, sqlx::Error>) {
    assert!(result.is_err(), "owner commit hook must reject the write");
    if let Err(error) = result {
        assert_eq!(
            error
                .as_database_error()
                .and_then(sqlx::error::DatabaseError::code)
                .as_deref(),
            Some("531"),
            "the owner commit hook must be the reason for the rejection"
        );
    }
}

#[tokio::test]
async fn guarded_pool_blocks_implicit_commits_on_existing_and_replacement_connections()
-> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let allowed = Arc::<AtomicBool>::default();
    allowed.store(/*val*/ true, Ordering::SeqCst);
    let owner = Arc::clone(&allowed);
    let pool = SqliteConfig::new_for_testing(home.as_path().abs())
        .open_durable_evidence_pool_guarded(&home.join("guarded.sqlite3"), move || {
            owner.load(Ordering::SeqCst)
        })
        .await?;
    let mut connections = Vec::new();
    for _ in 0..5 {
        connections.push(pool.acquire().await?);
    }
    assert_eq!(pool.size(), 5);
    sqlx::query("CREATE TABLE evidence (value INTEGER NOT NULL)")
        .execute(&mut *connections[0])
        .await?;
    for connection in &mut connections {
        sqlx::query("CREATE TEMP TABLE initial_connection_marker (value INTEGER)")
            .execute(&mut **connection)
            .await?;
        sqlx::query("INSERT INTO evidence (value) VALUES (1)")
            .execute(&mut **connection)
            .await?;
        let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
            .fetch_one(&mut **connection)
            .await?;
        let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
            .fetch_one(&mut **connection)
            .await?;
        let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
            .fetch_one(&mut **connection)
            .await?;
        assert_eq!((recursive, foreign_keys, synchronous), (1, 1, 2));
    }
    connections
        .pop()
        .ok_or_else(|| anyhow::anyhow!("fifth connection is missing"))?
        .close()
        .await?;
    allowed.store(/*val*/ false, Ordering::SeqCst);
    let mut replacement = pool.acquire().await?;
    let previous_marker: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_temp_schema WHERE name = 'initial_connection_marker'",
    )
    .fetch_one(&mut *replacement)
    .await?;
    assert_eq!(
        previous_marker, 0,
        "a physical replacement connection was opened"
    );
    let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&mut *replacement)
        .await?;
    assert_eq!(recursive, 1);
    for connection in connections
        .iter_mut()
        .chain(std::iter::once(&mut replacement))
    {
        assert_commit_hook_rejected(
            sqlx::query("INSERT INTO evidence (value) VALUES (2)")
                .execute(&mut **connection)
                .await,
        );
    }
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM evidence")
        .fetch_one(&mut *replacement)
        .await?;
    assert_eq!(
        rows, 5,
        "none of the five refused implicit writes committed"
    );
    drop((connections, replacement));
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn guarded_pool_discards_failed_transaction_before_reuse() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let allowed = Arc::<AtomicBool>::default();
    allowed.store(/*val*/ true, Ordering::SeqCst);
    let owner = Arc::clone(&allowed);
    let pool = SqliteConfig::new_for_testing(home.as_path().abs())
        .open_durable_evidence_pool_guarded(&home.join("transaction.sqlite3"), move || {
            owner.load(Ordering::SeqCst)
        })
        .await?;
    sqlx::query("CREATE TABLE evidence (value INTEGER NOT NULL)")
        .execute(&pool)
        .await?;
    let mut held = Vec::new();
    for _ in 0..4 {
        held.push(pool.acquire().await?);
    }
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await?;
    sqlx::query("INSERT INTO evidence (value) VALUES (1)")
        .execute(&mut *transaction)
        .await?;
    allowed.store(/*val*/ false, Ordering::SeqCst);
    assert_commit_hook_rejected(transaction.commit().await);

    // All other connections remain checked out. Reusing a stale SQLx depth
    // would reject this BEGIN instead of opening an empty transaction.
    let transaction = pool.begin_with("BEGIN IMMEDIATE").await?;
    transaction.rollback().await?;
    let rows: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM evidence")
        .fetch_one(&mut *held[0])
        .await?;
    assert_eq!(rows, 0);
    drop(held);
    pool.close().await;
    Ok(())
}
