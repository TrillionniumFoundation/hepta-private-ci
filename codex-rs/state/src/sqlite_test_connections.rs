//! Shared connection policy for private observation and fault-injection fixtures.
//!
//! Cargo exposes these helpers only with tests or `test-support`; Bazel includes
//! the same source in its test-only State facade. No production owner or recovery
//! authority is created here.

use sqlx::Connection;
use sqlx::Error;
use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

/// Open a private test pool with the fixture's exact connection policy.
#[expect(
    clippy::disallowed_methods,
    reason = "this is the test-only centralized SQLite connection shim"
)]
pub async fn open_test_fixture_pool(
    pool_options: SqlitePoolOptions,
    connection_options: SqliteConnectOptions,
) -> Result<SqlitePool, Error> {
    pool_options.connect_with(connection_options).await
}

/// Open a private test connection with the fixture's exact connection policy.
#[expect(
    clippy::disallowed_methods,
    reason = "this is the test-only centralized SQLite connection shim"
)]
pub async fn open_test_fixture_connection(
    connection_options: &SqliteConnectOptions,
) -> Result<SqliteConnection, Error> {
    SqliteConnection::connect_with(connection_options).await
}
