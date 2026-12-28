//! Additional owner-coordinated SQLite pools.
//!
//! The caller retains its real owner and recovery fences. These helpers only
//! install connection policy; they do not construct or activate a Memory owner.

use super::SqliteConfig;
use super::durable_evidence_path_options;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;
use std::path::Path;
use std::time::Duration;

impl SqliteConfig {
    /// Open an owner's evidence pool without changing its concurrency budget.
    /// Schema initialization and recovery remain the original owner's responsibility.
    /// Retain the current durable profile, including recursive triggers on each
    /// new connection; this helper does not create an owner or a recovery fence.
    pub async fn open_owner_durable_evidence_pool(
        path: &Path,
        max_connections: u32,
    ) -> Result<SqlitePool, Error> {
        if max_connections == 0 {
            return Err(Error::Protocol(
                "SQLite pool requires a connection".to_string(),
            ));
        }
        SqlitePoolOptions::new()
            .max_connections(max_connections)
            .connect_with(durable_evidence_path_options(path))
            .await
    }

    /// Observe an existing owner database with bounded contention and concurrency.
    /// This never creates the database, initializes schema or advances an owner clock.
    pub async fn open_owner_read_only_pool(
        path: &Path,
        max_connections: u32,
        busy_timeout: Duration,
    ) -> Result<SqlitePool, Error> {
        if max_connections == 0 || busy_timeout.as_millis() > i32::MAX as u128 {
            return Err(Error::Protocol(
                "invalid SQLite reader pool limits".to_string(),
            ));
        }
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ false)
            .read_only(/*read_only*/ true)
            .busy_timeout(busy_timeout)
            .log_statements(LevelFilter::Off);
        SqlitePoolOptions::new()
            .max_connections(max_connections)
            .connect_with(options)
            .await
    }
}

#[cfg(test)]
#[path = "sqlite_owner_pool_tests.rs"]
mod tests;
