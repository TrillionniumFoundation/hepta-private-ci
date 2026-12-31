use super::SqliteConfig;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;
use sqlx::Connection;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

#[tokio::test]
async fn fixture_pool_preserves_read_only_observation() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let path = home.join("observed.sqlite3");
    let owner = SqliteConfig::new_for_testing(home.as_path().abs())
        .open_read_write_pool(&path)
        .await?;
    sqlx::query("CREATE TABLE observed(value INTEGER NOT NULL)")
        .execute(&owner)
        .await?;
    sqlx::query("INSERT INTO observed VALUES (7)")
        .execute(&owner)
        .await?;
    owner.close().await;

    let observer = codex_sqlite_test_support::open_test_fixture_pool(
        SqlitePoolOptions::new().max_connections(/*max*/ 1),
        SqliteConnectOptions::new()
            .filename(&path)
            .create_if_missing(/*create*/ false)
            .read_only(/*read_only*/ true),
    )
    .await?;
    let before: Vec<i64> = sqlx::query_scalar("SELECT value FROM observed")
        .fetch_all(&observer)
        .await?;
    assert_eq!(before, vec![7]);
    assert!(
        sqlx::query("INSERT INTO observed VALUES (8)")
            .execute(&observer)
            .await
            .is_err()
    );
    let after: Vec<i64> = sqlx::query_scalar("SELECT value FROM observed")
        .fetch_all(&observer)
        .await?;
    assert_eq!(after, before);
    observer.close().await;
    Ok(())
}

#[tokio::test]
async fn fixture_connections_preserve_explicit_pragmas() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let path = home.join("fault.sqlite3");
    let owner = SqliteConfig::new_for_testing(home.as_path().abs())
        .open_read_write_pool(&path)
        .await?;
    owner.close().await;
    let options = SqliteConnectOptions::new()
        .filename(&path)
        .create_if_missing(/*create*/ false)
        .foreign_keys(/*on*/ false)
        .pragma("recursive_triggers", "OFF");
    let pool = codex_sqlite_test_support::open_test_fixture_pool(
        SqlitePoolOptions::new().max_connections(/*max*/ 1),
        options.clone(),
    )
    .await?;
    let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&pool)
        .await?;
    let recursive_triggers: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&pool)
        .await?;
    assert_eq!((foreign_keys, recursive_triggers), (0, 0));
    pool.close().await;
    let mut connection = codex_sqlite_test_support::open_test_fixture_connection(&options).await?;
    let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&mut connection)
        .await?;
    let recursive_triggers: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
        .fetch_one(&mut connection)
        .await?;
    assert_eq!((foreign_keys, recursive_triggers), (0, 0));
    connection.close().await?;
    Ok(())
}

#[tokio::test]
async fn fixture_connections_do_not_create_a_missing_database() -> anyhow::Result<()> {
    let home = unique_temp_dir();
    std::fs::create_dir(&home)?;
    let _cleanup = scopeguard::guard(home.clone(), |home| {
        let _ = std::fs::remove_dir_all(home);
    });
    let path = home.join("missing.sqlite3");
    let options = SqliteConnectOptions::new()
        .filename(&path)
        .create_if_missing(/*create*/ false);
    assert!(
        codex_sqlite_test_support::open_test_fixture_pool(
            SqlitePoolOptions::new().max_connections(/*max*/ 1),
            options.clone(),
        )
        .await
        .is_err()
    );
    assert!(!path.exists());
    assert!(
        codex_sqlite_test_support::open_test_fixture_connection(&options)
            .await
            .is_err()
    );
    assert!(!path.exists());
    Ok(())
}
