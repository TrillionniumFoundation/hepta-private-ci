//! Additional owner-guarded SQLite pools.
//!
//! The caller retains its real owner and recovery fences. This helper only
//! installs connection policy; it does not construct or activate a Memory owner.

use super::SqliteConfig;
use super::commit_guard;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteConnectionObserver;
use sqlx::sqlite::SqliteJournalMode;
use sqlx::sqlite::SqliteSynchronous;
use std::path::Path;
use std::sync::Arc;
use std::time::Duration;

impl SqliteConfig {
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
        commit_guard::pool_options(commit_allowed)
            .connect_with(guarded_options(path))
            .await
    }

    /// Preserve the original guarded five-slot pool while observing every
    /// physical handle, including reconnects and cloned connection options.
    pub async fn open_durable_evidence_pool_observed<F>(
        &self,
        path: &Path,
        commit_allowed: F,
        observer: Arc<dyn SqliteConnectionObserver>,
    ) -> Result<SqlitePool, Error>
    where
        F: Fn() -> bool + Send + Sync + 'static,
    {
        commit_guard::pool_options(commit_allowed)
            .connect_with(guarded_options(path).connection_observer(observer))
            .await
    }
}

fn guarded_options(path: &Path) -> SqliteConnectOptions {
    SqliteConnectOptions::new()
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
        .log_statements(LevelFilter::Off)
}
