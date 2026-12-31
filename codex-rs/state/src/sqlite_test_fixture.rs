//! Shared constructors for private SQLite observation and fault fixtures.
//!
//! State exposes these through its existing test-support API. Agentd includes
//! this same source only in unit tests, without changing the production state
//! crate or introducing another SQLite owner.

#![expect(
    clippy::disallowed_methods,
    reason = "this is the shared connection shim for private SQLite test fixtures"
)]

use sqlx::Connection;
use sqlx::Error;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

/// Open a private test pool with the fixture's exact connection policy.
pub(crate) async fn open_test_fixture_pool(
    pool_options: SqlitePoolOptions,
    connection_options: SqliteConnectOptions,
) -> Result<SqlitePool, Error> {
    pool_options.connect_with(connection_options).await
}

/// Open a private test connection with the fixture's exact connection policy.
pub(crate) async fn open_test_fixture_connection(
    connection_options: &SqliteConnectOptions,
) -> Result<SqliteConnection, Error> {
    SqliteConnection::connect_with(connection_options).await
}
