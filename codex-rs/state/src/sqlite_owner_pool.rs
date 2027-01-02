//! Additional owner-coordinated SQLite pools.
//!
//! The caller retains its real owner and recovery fences. These helpers only
//! install connection policy; they do not construct or activate a Memory owner.

use super::SqliteConfig;
use super::commit_guard;
use super::durable_evidence_path_options;
use super::observe_sqlite_startup_phase;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteJournalMode;
use sqlx::sqlite::SqlitePoolOptions;
use sqlx::sqlite::SqliteSynchronous;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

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

    /// Open a FULL-durability pool whose every connection checks the same
    /// owner-supplied guard at SQLite's commit boundary, including implicit
    /// transactions and connections created after the pool was opened.
    ///
    /// Returning false rolls the transaction back. The callback must be bounded,
    /// nonblocking, and must not access SQLite. This does not supply authority,
    /// persist a recovery fence, or cover separately opened pools.
    pub async fn open_durable_evidence_pool_guarded<F>(
        &self,
        path: &Path,
        commit_allowed: F,
    ) -> Result<SqlitePool, Error>
    where
        F: Fn() -> bool + Send + Sync + 'static,
    {
        self.open_coordinated_durable_evidence_pool(path, commit_allowed, || std::future::ready(()))
            .await
    }

    /// Asynchronously coordinate both new and reused connections before owner
    /// code receives them. The hook is still the final synchronous commit
    /// boundary. Checkout may conservatively invalidate a recovery witness even
    /// for a later read; it must never re-enter this pool or block an executor.
    pub async fn open_coordinated_durable_evidence_pool<F, C, Fut>(
        &self,
        path: &Path,
        commit_allowed: F,
        before_checkout: C,
    ) -> Result<SqlitePool, Error>
    where
        F: Fn() -> bool + Send + Sync + 'static,
        C: Fn() -> Fut + Send + Sync + 'static,
        Fut: std::future::Future<Output = ()> + Send + 'static,
    {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ true)
            .journal_mode(SqliteJournalMode::Wal)
            .synchronous(SqliteSynchronous::Full)
            .foreign_keys(/*on*/ true)
            // REPLACE performs an implicit DELETE. Its delete triggers run only
            // with recursive triggers enabled; do not depend on build defaults.
            // Set this on connection creation so every pool reconnect is fenced.
            .pragma("recursive_triggers", "ON")
            .busy_timeout(Duration::from_secs(/*secs*/ 5))
            .log_statements(LevelFilter::Off);
        observe_sqlite_startup_phase("evidence-pool-enter", Duration::ZERO);
        let startup_started = Instant::now();
        let result = commit_guard::coordinated_pool_options(commit_allowed, before_checkout)
            .connect_with(options)
            .await;
        observe_sqlite_startup_phase("evidence-pool-return", startup_started.elapsed());
        result
    }

    /// Open an existing Codex SQLite database without creating or modifying it.
    ///
    /// A live original-owner observer uses READONLY file-open flags and a
    /// permanently rejecting commit hook on every replacement connection.
    /// BEGIN IMMEDIATE on READONLY does not exclude writers. Use the separate
    /// lock-only barrier for checkpoint publication; roll back ordinary reads.
    pub async fn open_durable_observation_pool(&self, path: &Path) -> Result<SqlitePool, Error> {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ false)
            .read_only(true)
            .synchronous(SqliteSynchronous::Full)
            .foreign_keys(/*on*/ true)
            .pragma("recursive_triggers", "ON")
            .busy_timeout(Duration::from_secs(/*secs*/ 5))
            .log_statements(LevelFilter::Off);
        commit_guard::pool_options(|| false)
            .connect_with(options)
            .await
    }

    /// Open the compact owner's four-connection durable database from its URL.
    ///
    /// Preserve the compact URL parser and WAL/FULL/foreign-key profile. The
    /// caller still owns migrations, authorization fences, and transactions.
    /// Reuse the current durable URL profile, including recursive triggers.
    pub async fn open_compaction_pool(database_url: &str) -> Result<SqlitePool, Error> {
        Self::open_durable_evidence_url(database_url).await
    }
}

#[cfg(test)]
#[path = "sqlite_owner_pool_tests.rs"]
mod tests;
