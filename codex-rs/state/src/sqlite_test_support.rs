//! Connections for private SQLite observation and fault-injection fixtures.
//!
//! This module is available only to tests and the explicit `test-support`
//! feature. It preserves fixture connection options without creating a
//! production owner or a recovery authority.

use super::SqliteConfig;
use sqlx::Error;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

#[path = "sqlite_test_fixture.rs"]
mod fixture;

impl SqliteConfig {
    /// Open a private test pool with the fixture's exact connection policy.
    pub async fn open_test_fixture_pool(
        pool_options: SqlitePoolOptions,
        connection_options: SqliteConnectOptions,
    ) -> Result<SqlitePool, Error> {
        fixture::open_test_fixture_pool(pool_options, connection_options).await
    }

    /// Open a private test connection with the fixture's exact connection policy.
    pub async fn open_test_fixture_connection(
        connection_options: &SqliteConnectOptions,
    ) -> Result<SqliteConnection, Error> {
        fixture::open_test_fixture_connection(connection_options).await
    }
}

#[cfg(test)]
#[path = "sqlite_test_support_tests.rs"]
mod tests;
