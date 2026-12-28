//! Connection resource retention below async pool acquisition and cancellation.

use super::SqliteConfig;
use super::commit_guard;
use super::durable_evidence_path_options;
use super::observe_sqlite_startup_phase;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;
use std::path::Path;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

#[cfg(all(test, unix))]
#[path = "sqlite_resource_custody_tests.rs"]
mod tests;

impl SqliteConfig {
    /// Preserve the existing commit predicate and retain a caller-owned resource
    /// in every actual SQLite connection, including an unfinished first connect.
    pub async fn open_durable_evidence_pool_guarded_with_custody<F, T>(
        &self,
        path: &Path,
        commit_allowed: F,
        resource: Arc<T>,
    ) -> Result<SqlitePool, Error>
    where
        F: Fn() -> bool + Send + Sync + 'static,
        T: Send + Sync + 'static,
    {
        let options = durable_evidence_path_options(path).retain_connection_resource(&resource);
        observe_sqlite_startup_phase("evidence-pool-enter", Duration::ZERO);
        let startup_started = Instant::now();
        let result = commit_guard::pool_options(commit_allowed)
            .connect_with(options)
            .await;
        observe_sqlite_startup_phase("evidence-pool-return", startup_started.elapsed());
        // Keep the caller's strong reference through connect. Saved options are
        // weak; actual worker handles own independent strong references.
        drop(resource);
        result
    }

    /// Open the same physically read-only pool while retaining this resource in
    /// each SQLite worker until its handle has closed.
    pub async fn open_read_only_pool_with_custody<T>(
        &self,
        path: &Path,
        resource: Arc<T>,
    ) -> Result<SqlitePool, Error>
    where
        T: Send + Sync + 'static,
    {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(/*create*/ false)
            .read_only(/*read_only*/ true)
            .log_statements(LevelFilter::Off)
            .retain_connection_resource(&resource);
        let result = SqlitePoolOptions::new()
            .max_connections(/*max*/ 1)
            .connect_with(options)
            .await;
        drop(resource);
        result
    }
}
