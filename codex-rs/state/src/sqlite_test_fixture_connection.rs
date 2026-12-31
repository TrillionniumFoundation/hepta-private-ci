//! Shared connection constructor for private SQLite test fixtures.
//!
//! State and Agentd reuse this through the fixture module. Memory includes only
//! this connection source in unit tests.

#![expect(
    clippy::disallowed_methods,
    reason = "this is the shared connection shim for private SQLite test fixtures"
)]

use sqlx::Connection;
use sqlx::Error;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteConnectOptions;

/// Open a private test connection with the fixture's exact connection policy.
pub(crate) async fn open_test_fixture_connection(
    connection_options: &SqliteConnectOptions,
) -> Result<SqliteConnection, Error> {
    SqliteConnection::connect_with(connection_options).await
}
