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

/// Results returned only after the owned barrier task has awaited cleanup.
///
/// An operation result alone is not a completion acknowledgement. Callers must
/// retain their real owner guards and require both rollback and close to succeed.
/// This carries no write, effect, or recovery authority.
pub struct SqliteReadBarrierCompletion<T> {
    pub operation: Result<T, Error>,
    pub rollback: Result<(), Error>,
    pub close: Result<(), Error>,
}

impl SqliteReadBarrier {
    /// Borrow the existing read-only transaction inside an owning task.
    ///
    /// The raw checked-out connection never leaves this helper. The callback
    /// begins only after BEGIN IMMEDIATE and query_only=ON, under the original
    /// rejecting commit hook. Every post-BEGIN failure awaits rollback, and
    /// every acquired connection is directly closed before results return.
    /// A caller must use an owned task to protect this future from cancellation
    /// and keep its original owner guards until all returned results are known.
    pub async fn with_owned_transaction<F, T>(&self, action: F) -> SqliteReadBarrierCompletion<T>
    where
        F: for<'a, 'c> FnOnce(
                &'a mut Transaction<'c, Sqlite>,
            ) -> std::pin::Pin<
                Box<dyn std::future::Future<Output = T> + Send + 'a>,
            > + Send,
        T: Send,
    {
        let mut connection = match self.pool.acquire().await {
            Ok(connection) => connection,
            Err(error) => {
                return SqliteReadBarrierCompletion {
                    operation: Err(error),
                    rollback: Ok(()),
                    close: Ok(()),
                };
            }
        };
        connection.close_on_drop();
        let work = async {
            sqlx::query("PRAGMA query_only=OFF")
                .execute(&mut *connection)
                .await?;
            let mut transaction =
                sqlx::Connection::begin_with(&mut *connection, "BEGIN IMMEDIATE").await?;
            let operation = match sqlx::query("PRAGMA query_only=ON")
                .execute(&mut *transaction)
                .await
            {
                Ok(_) => Ok(action(&mut transaction).await),
                Err(error) => Err(error),
            };
            let rollback = transaction.rollback().await;
            Ok::<_, Error>((operation, rollback))
        }
        .await;
        let (operation, rollback) = match work {
            Ok(results) => results,
            Err(error) => (Err(error), Ok(())),
        };
        // A failed BEGIN/rollback may have queued SQLx's Drop rollback.
        // Direct close drains this exact worker; close_on_drop is only fallback.
        let close = connection.close().await;
        SqliteReadBarrierCompletion {
            operation,
            rollback,
            close,
        }
    }
}
