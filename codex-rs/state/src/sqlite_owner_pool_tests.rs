use super::SqliteConfig;
use crate::runtime::test_support::unique_temp_dir;
use pretty_assertions::assert_eq;
use std::time::Duration;

#[tokio::test]
async fn owner_evidence_pool_keeps_budget_and_recursive_delete_policy() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let pool = SqliteConfig::open_owner_durable_evidence_pool(
        &home.join("owner.sqlite3"),
        /*max_connections*/ 4,
    )
    .await?;
    assert_eq!(pool.options().get_max_connections(), 4);
    let mut first = pool.acquire().await?;
    let mut second = pool.acquire().await?;
    for connection in [&mut *first, &mut *second] {
        let policy: (i64, i64, i64) = sqlx::query_as(
            "SELECT (SELECT synchronous FROM pragma_synchronous),
             (SELECT foreign_keys FROM pragma_foreign_keys),
             (SELECT timeout FROM pragma_busy_timeout)",
        )
        .fetch_one(connection)
        .await?;
        assert_eq!(policy, (2, 1, 5000));
    }
    sqlx::query("CREATE TABLE records (id INTEGER PRIMARY KEY)")
        .execute(&mut *first)
        .await?;
    sqlx::query("CREATE TABLE removed (id INTEGER NOT NULL)")
        .execute(&mut *first)
        .await?;
    sqlx::query("CREATE TRIGGER record_delete AFTER DELETE ON records BEGIN INSERT INTO removed VALUES (old.id); END")
        .execute(&mut *first).await?;
    for connection in [&mut *first, &mut *second] {
        sqlx::query("INSERT OR REPLACE INTO records VALUES (1)")
            .execute(&mut *connection)
            .await?;
        sqlx::query("INSERT OR REPLACE INTO records VALUES (1)")
            .execute(&mut *connection)
            .await?;
    }
    let deletions: i64 = sqlx::query_scalar("SELECT count(*) FROM removed")
        .fetch_one(&mut *first)
        .await?;
    assert_eq!(deletions, 3);
    drop((first, second));
    pool.close().await;
    Ok(())
}

#[tokio::test]
async fn owner_reader_preserves_values_and_rejects_writes() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let path = home.join("owner.sqlite3");
    let writer =
        SqliteConfig::open_owner_durable_evidence_pool(&path, /*max_connections*/ 1).await?;
    sqlx::query("CREATE TABLE owner_clock (value INTEGER NOT NULL)")
        .execute(&writer)
        .await?;
    sqlx::query("INSERT INTO owner_clock VALUES (500)")
        .execute(&writer)
        .await?;
    let reader = SqliteConfig::open_owner_read_only_pool(
        &path,
        /*max_connections*/ 2,
        Duration::from_secs(/*secs*/ 1),
    )
    .await?;
    assert_eq!(reader.options().get_max_connections(), 2);
    let mut first = reader.acquire().await?;
    let mut second = reader.acquire().await?;
    for connection in [&mut *first, &mut *second] {
        let timeout: i64 = sqlx::query_scalar("PRAGMA busy_timeout")
            .fetch_one(&mut *connection)
            .await?;
        assert_eq!(timeout, 1000);
        assert!(
            sqlx::query("UPDATE owner_clock SET value = 600")
                .execute(&mut *connection)
                .await
                .is_err()
        );
        let value: i64 = sqlx::query_scalar("SELECT value FROM owner_clock")
            .fetch_one(&mut *connection)
            .await?;
        assert_eq!(value, 500);
    }
    drop((first, second));
    reader.close().await;
    writer.close().await;
    Ok(())
}

#[tokio::test]
async fn owner_pool_invalid_limits_and_missing_read_path_create_no_database() -> anyhow::Result<()>
{
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let path = home.join("absent.sqlite3");
    assert!(matches!(
        SqliteConfig::open_owner_durable_evidence_pool(&path, /*max_connections*/ 0).await,
        Err(sqlx::Error::Protocol(_))
    ));
    for (connections, timeout) in [
        (0, Duration::from_secs(/*secs*/ 1)),
        (1, Duration::from_millis(/*millis*/ i32::MAX as u64 + 1)),
    ] {
        assert!(matches!(
            SqliteConfig::open_owner_read_only_pool(&path, connections, timeout).await,
            Err(sqlx::Error::Protocol(_))
        ));
    }
    assert!(
        SqliteConfig::open_owner_read_only_pool(
            &path,
            /*max_connections*/ 1,
            Duration::from_secs(/*secs*/ 1),
        )
        .await
        .is_err()
    );
    assert!(!path.exists());
    Ok(())
}
