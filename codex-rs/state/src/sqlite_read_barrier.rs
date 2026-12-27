//! Lock-only access to an existing owner database, never a second writer.

#![expect(
    clippy::disallowed_methods,
    reason = "this is part of the centralized SQLite connection shim"
)]

use crate::SqliteConfig;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Error;
use sqlx::SqlSafeStr;
use sqlx::Sqlite;
use sqlx::SqlitePool;
use sqlx::Transaction;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;
use sqlx::sqlite::SqliteSynchronous;
use std::path::Path;
use std::time::Duration;

/// The caller retains the database owner's lifetime guard. Private connections can
/// take SQLite's writer lock; their configured hook rejects write commits.
/// Ordinary observations should still use a physically read-only connection instead.
#[derive(Clone)]
pub struct SqliteReadBarrier {
    pool: SqlitePool,
}

impl SqliteConfig {
    /// Open only an existing owner database. This supplies neither an owner nor
    /// a recovery witness; the caller must retain the original recovery guard.
    pub async fn open_durable_read_barrier(&self, path: &Path) -> Result<SqliteReadBarrier, Error> {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ false)
            .synchronous(SqliteSynchronous::Full)
            .foreign_keys(/*on*/ true)
            .pragma("recursive_triggers", "ON")
            .busy_timeout(Duration::from_secs(/*secs*/ 5))
            .pragma("query_only", "ON")
            .log_statements(LevelFilter::Off);
        let pool = SqlitePoolOptions::new()
            .max_connections(/*max*/ 1)
            .after_connect(|connection, _metadata| {
                Box::pin(async move {
                    connection.lock_handle().await?.set_commit_hook(|| false);
                    Ok(())
                })
            })
            .connect_with(options)
            .await?;
        Ok(SqliteReadBarrier { pool })
    }
}

impl SqliteReadBarrier {
    /// Hold the actual SQLite writer lock while allowing reads only.
    /// Physically read-only observation does not acquire the required writer lock.
    /// This separate READWRITE connection takes it before query_only is restored.
    /// Every intermediate cancellation closes the connection, so the temporary
    /// query_only=OFF state can never return to the pool or a caller.
    pub async fn begin(&self) -> Result<Transaction<'static, Sqlite>, Error> {
        let mut connection = self.pool.acquire().await?;
        connection.close_on_drop();
        sqlx::query("PRAGMA query_only=OFF")
            .execute(&mut *connection)
            .await?;
        let mut transaction =
            Transaction::begin(connection, Some("BEGIN IMMEDIATE".into_sql_str())).await?;
        sqlx::query("PRAGMA query_only=ON")
            .execute(&mut *transaction)
            .await?;
        Ok(transaction)
    }

    /// Drain all lock-only connections before releasing the owner's guard.
    pub async fn close(&self) {
        self.pool.close().await;
    }
}

#[cfg(test)]
#[path = "sqlite_read_barrier_tests.rs"]
mod tests;
