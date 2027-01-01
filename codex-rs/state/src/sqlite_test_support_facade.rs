//! Test-only Bazel facade preserving the production State crate's type identity.

pub use codex_state_owner::*;

mod sqlite_test_connections;

pub use sqlite_test_connections::open_test_fixture_connection;
pub use sqlite_test_connections::open_test_fixture_pool;
