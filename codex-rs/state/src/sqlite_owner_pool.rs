//! Additional owner-coordinated SQLite pools.
//!
//! The caller retains its real owner and recovery fences. These helpers only
//! install connection policy; they do not construct or activate a Memory owner.

use super::SqliteConfig;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Connection;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteJournalMode;
use sqlx::sqlite::SqlitePoolOptions;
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
        let commit_allowed = Arc::new(commit_allowed);
        let before_checkout = Arc::new(before_checkout);
        let before_reuse = Arc::clone(&before_checkout);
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
        SqlitePoolOptions::new()
            .max_connections(/*max*/ 5)
            .after_connect(move |connection, _metadata| {
                let commit_allowed = Arc::clone(&commit_allowed);
                let before_checkout = Arc::clone(&before_checkout);
                Box::pin(async move {
                    connection
                        .lock_handle()
                        .await?
                        .set_commit_hook(move || commit_allowed());
                    before_checkout().await;
                    Ok(())
                })
            })
            .before_acquire(move |connection, _metadata| {
                let before_checkout = Arc::clone(&before_reuse);
                Box::pin(async move {
                    // A refused commit hook can make SQLite roll back before SQLx
                    // processes its queued rollback, leaving a stale depth. The
                    // pool has drained that queue before reuse; discard the handle
                    // before any owner checkout work instead of retrying a write.
                    if connection.is_in_transaction() {
                        return Ok(false);
                    }
                    before_checkout().await;
                    Ok(true)
                })
            })
            .connect_with(options)
            .await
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
        SqlitePoolOptions::new()
            .max_connections(/*max*/ 5)
            .after_connect(|connection, _metadata| {
                Box::pin(async move {
                    connection.lock_handle().await?.set_commit_hook(|| false);
                    Ok(())
                })
            })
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
