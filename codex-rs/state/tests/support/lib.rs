//! Private SQLite observation and fault-injection fixtures.
//!
//! Depend on this crate only from test targets. It preserves the caller's exact
//! connection options without creating a production owner or recovery authority.

#![expect(
    clippy::disallowed_methods,
    reason = "this is the test-only SQLite connection shim"
)]

use sqlx::Connection;
use sqlx::Error;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

/// Open a private test pool with the fixture's exact connection policy.
pub async fn open_test_fixture_pool(
    pool_options: SqlitePoolOptions,
    connection_options: SqliteConnectOptions,
) -> Result<SqlitePool, Error> {
    pool_options.connect_with(connection_options).await
}

/// Open a private test connection with the fixture's exact connection policy.
pub async fn open_test_fixture_connection(
    connection_options: &SqliteConnectOptions,
) -> Result<SqliteConnection, Error> {
    SqliteConnection::connect_with(connection_options).await
}
