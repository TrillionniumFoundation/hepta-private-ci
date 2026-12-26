use super::open_durable_pool;

use pretty_assertions::assert_eq;

pub(crate) async fn assert_operation_policy(pool: &sqlx::SqlitePool) -> Result<(), sqlx::Error> {
    assert_eq!(pool.options().get_max_connections(), 4);
    let mut connections = Vec::new();
    for _ in 0..4 {
        let mut connection = pool.acquire().await?;
        let journal: String = sqlx::query_scalar("PRAGMA journal_mode")
            .fetch_one(&mut *connection)
            .await?;
        let sync: i64 = sqlx::query_scalar("PRAGMA synchronous")
            .fetch_one(&mut *connection)
            .await?;
        let foreign: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
            .fetch_one(&mut *connection)
            .await?;
        let busy: i64 = sqlx::query_scalar("PRAGMA busy_timeout")
            .fetch_one(&mut *connection)
            .await?;
        let recursive: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
            .fetch_one(&mut *connection)
            .await?;
        assert_eq!((journal.as_str(), sync, foreign, busy), ("wal", 2, 1, 5000));
        assert_eq!(recursive, 1);
        connections.push(connection);
    }
    assert!(
        pool.try_acquire().is_none(),
        "fifth connection must not escape owner bound"
    );
    Ok(())
}

#[tokio::test]
async fn shared_pool_keeps_full_sync_foreign_keys_and_persisted_owner_rows()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("operations.sqlite");
    let pool = open_durable_pool(&path).await?;
    let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
        .fetch_one(&pool)
        .await?;
    let foreign_keys: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&pool)
        .await?;
    let journal_mode: String = sqlx::query_scalar("PRAGMA journal_mode")
        .fetch_one(&pool)
        .await?;
    assert_eq!(
        (synchronous, foreign_keys, journal_mode.as_str()),
        (2, 1, "wal")
    );
    sqlx::query("CREATE TABLE owner_record (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        .execute(&pool)
        .await?;
    sqlx::query("INSERT INTO owner_record VALUES (1, 'persisted')")
        .execute(&pool)
        .await?;
    pool.close().await;
    let pool = open_durable_pool(&path).await?;
    let value: String = sqlx::query_scalar("SELECT value FROM owner_record WHERE id = 1")
        .fetch_one(&pool)
        .await?;
    assert_eq!(value, "persisted");
    pool.close().await;
    Ok(())
}
