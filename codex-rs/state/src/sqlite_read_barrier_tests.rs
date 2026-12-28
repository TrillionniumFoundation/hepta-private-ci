use super::*;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn barrier_excludes_owner_writes_and_never_publishes_mutations() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let home = scopeguard::guard(home, |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let canonical = home.canonicalize()?;
    let sqlite = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(canonical.clone())?);
    let path = canonical.join("barrier.sqlite3");
    let owner = sqlite.open_durable_evidence_pool(&path).await?;
    sqlx::query("CREATE TABLE effects (value INTEGER NOT NULL)")
        .execute(&owner)
        .await?;
    sqlx::query("INSERT INTO effects VALUES (1)")
        .execute(&owner)
        .await?;
    let mut owner_connection = owner.acquire().await?;
    // Observe a real lock conflict immediately on this independent owner handle.
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *owner_connection)
        .await?;
    let barrier = sqlite.open_durable_read_barrier(&path).await?;
    let mut observation = barrier.begin().await?;
    let values: Vec<i64> = sqlx::query_scalar("SELECT value FROM effects ORDER BY value")
        .fetch_all(&mut *observation)
        .await?;
    assert_eq!(values, vec![1]);
    let lock_error = sqlx::query("INSERT INTO effects VALUES (2)")
        .execute(&mut *owner_connection)
        .await
        .err()
        .ok_or_else(|| anyhow::anyhow!("the barrier must hold the writer lock"))?;
    assert_eq!(
        lock_error
            .as_database_error()
            .and_then(sqlx::error::DatabaseError::code)
            .as_deref(),
        Some("5")
    );
    let read_only_error = sqlx::query("INSERT INTO effects VALUES (3)")
        .execute(&mut *observation)
        .await
        .err()
        .ok_or_else(|| anyhow::anyhow!("ordinary barrier writes must be read-only"))?;
    assert_eq!(
        read_only_error
            .as_database_error()
            .and_then(sqlx::error::DatabaseError::code)
            .as_deref(),
        Some("8")
    );

    // A caller can issue PRAGMAs on a SQLx transaction. The private commit hook
    // must still prevent publication after query_only is deliberately disabled.
    sqlx::query("PRAGMA query_only=OFF")
        .execute(&mut *observation)
        .await?;
    sqlx::query("INSERT INTO effects VALUES (7)")
        .execute(&mut *observation)
        .await?;
    assert!(observation.commit().await.is_err());
    let values: Vec<i64> = sqlx::query_scalar("SELECT value FROM effects ORDER BY value")
        .fetch_all(&mut *owner_connection)
        .await?;
    assert_eq!(values, vec![1]);

    // A replacement connection restores query_only, and dropping a transaction
    // with uncommitted changes must close it without leaking a writer capability.
    let mut replacement = barrier.begin().await?;
    let query_only: i64 = sqlx::query_scalar("PRAGMA query_only")
        .fetch_one(&mut *replacement)
        .await?;
    assert_eq!(query_only, 1);
    sqlx::query("PRAGMA query_only=OFF")
        .execute(&mut *replacement)
        .await?;
    sqlx::query("INSERT INTO effects VALUES (11)")
        .execute(&mut *replacement)
        .await?;
    drop(replacement);
    barrier.close().await;
    sqlx::query("INSERT INTO effects VALUES (9)")
        .execute(&mut *owner_connection)
        .await?;
    let values: Vec<i64> = sqlx::query_scalar("SELECT value FROM effects ORDER BY value")
        .fetch_all(&mut *owner_connection)
        .await?;
    assert_eq!(values, vec![1, 9]);
    drop(owner_connection);
    owner.close().await;
    Ok(())
}

#[tokio::test]
async fn barrier_cannot_create_a_missing_owner_database() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let home = scopeguard::guard(home, |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let canonical = home.canonicalize()?;
    let sqlite = SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(canonical.clone())?);
    let path = canonical.join("missing.sqlite3");
    assert!(sqlite.open_durable_read_barrier(&path).await.is_err());
    assert!(!path.exists());
    assert!(std::fs::read_dir(canonical)?.next().is_none());
    Ok(())
}
