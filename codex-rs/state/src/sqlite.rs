//! Shared SQLite connection configuration.

#![expect(
    clippy::disallowed_methods,
    reason = "this is the centralized SQLite connection shim"
)]

use crate::DbTelemetry;
use crate::migrations::repair_legacy_recency_migration_version;
use crate::runtime::RuntimeDbInitError;
use crate::telemetry;
use crate::telemetry::DbKind;
use codex_utils_absolute_path::AbsolutePathBuf;
use log::LevelFilter;
use sqlx::ConnectOptions;
use sqlx::Connection;
use sqlx::Error;
use sqlx::SqlitePool;
use sqlx::migrate::Migrator;
use sqlx::sqlite::SqliteAutoVacuum;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqliteJournalMode;
use sqlx::sqlite::SqlitePoolOptions;
use sqlx::sqlite::SqliteSynchronous;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::Arc;
use std::time::Duration;
use std::time::Instant;

fn durable_evidence_path_options(path: &Path) -> SqliteConnectOptions {
    SqliteConnectOptions::new()
        .filename(path)
        .journal_mode(SqliteJournalMode::Wal)
        .synchronous(SqliteSynchronous::Full)
        .foreign_keys(true)
        // REPLACE performs an implicit DELETE. Its delete triggers run only
        // with recursive triggers enabled; do not depend on build defaults.
        // Set this on connection creation so every pool reconnect is fenced.
        .pragma("recursive_triggers", "ON")
        .busy_timeout(Duration::from_secs(5))
        .log_statements(LevelFilter::Off)
}

fn durable_evidence_url_options(database_url: &str) -> Result<SqliteConnectOptions, Error> {
    Ok(SqliteConnectOptions::from_str(database_url)?
        .foreign_keys(true)
        .journal_mode(SqliteJournalMode::Wal)
        .synchronous(SqliteSynchronous::Full)
        .pragma("recursive_triggers", "ON"))
}

const LOGS_DB_FILENAME: &str = "logs_2.sqlite";
const GOALS_DB_FILENAME: &str = "goals_1.sqlite";
const MEMORIES_DB_FILENAME: &str = "memories_1.sqlite";
const QUEUE_DB_FILENAME: &str = "queue_1.sqlite";
const STATE_DB_FILENAME: &str = "state_5.sqlite";
const THREAD_HISTORY_DB_FILENAME: &str = "thread_history_1.sqlite";

#[derive(Clone, Copy)]
struct RuntimeDbSpec {
    label: &'static str,
    filename: &'static str,
    kind: DbKind,
    open_phase: &'static str,
    migrate_phase: &'static str,
}

impl RuntimeDbSpec {
    fn path(self, codex_home: &Path) -> PathBuf {
        codex_home.join(self.filename)
    }
}

const STATE_DB: RuntimeDbSpec = RuntimeDbSpec {
    label: "state DB",
    filename: STATE_DB_FILENAME,
    kind: DbKind::State,
    open_phase: "open_state",
    migrate_phase: "migrate_state",
};

const LOGS_DB: RuntimeDbSpec = RuntimeDbSpec {
    label: "log DB",
    filename: LOGS_DB_FILENAME,
    kind: DbKind::Logs,
    open_phase: "open_logs",
    migrate_phase: "migrate_logs",
};

const GOALS_DB: RuntimeDbSpec = RuntimeDbSpec {
    label: "goals DB",
    filename: GOALS_DB_FILENAME,
    kind: DbKind::Goals,
    open_phase: "open_goals",
    migrate_phase: "migrate_goals",
};

const MEMORIES_DB: RuntimeDbSpec = RuntimeDbSpec {
    label: "memories DB",
    filename: MEMORIES_DB_FILENAME,
    kind: DbKind::Memories,
    open_phase: "open_memories",
    migrate_phase: "migrate_memories",
};

const QUEUE_DB: RuntimeDbSpec = RuntimeDbSpec {
    label: "queue DB",
    filename: QUEUE_DB_FILENAME,
    kind: DbKind::Queue,
    open_phase: "open_queue",
    migrate_phase: "migrate_queue",
};

const THREAD_HISTORY_DB: RuntimeDbSpec = RuntimeDbSpec {
    label: "thread history DB",
    filename: THREAD_HISTORY_DB_FILENAME,
    kind: DbKind::ThreadHistory,
    open_phase: "open_thread_history",
    migrate_phase: "migrate_thread_history",
};

const RUNTIME_DBS: [RuntimeDbSpec; 6] = [
    STATE_DB,
    LOGS_DB,
    GOALS_DB,
    MEMORIES_DB,
    QUEUE_DB,
    THREAD_HISTORY_DB,
];

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeDbPath {
    pub label: &'static str,
    pub path: PathBuf,
}

/// Resolved configuration shared by all Codex SQLite connections.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SqliteConfig {
    sqlite_home: AbsolutePathBuf,
}

impl SqliteConfig {
    pub fn from_sqlite_home(sqlite_home: AbsolutePathBuf) -> Self {
        Self { sqlite_home }
    }

    pub fn new_for_testing(sqlite_home: AbsolutePathBuf) -> Self {
        Self::from_sqlite_home(sqlite_home)
    }

    /// Open a private in-memory SQLite pool for isolated schema test fixtures.
    ///
    /// The single connection preserves SQLite's per-connection in-memory state.
    /// This never supplies durable storage or production authority.
    pub async fn open_in_memory_pool_for_testing() -> Result<SqlitePool, Error> {
        SqlitePoolOptions::new()
            .max_connections(1)
            .connect("sqlite::memory:")
            .await
    }

    pub fn home(&self) -> &Path {
        self.sqlite_home.as_path()
    }

    /// Return the path to the primary state database.
    pub fn state_db_path(&self) -> PathBuf {
        STATE_DB.path(self.home())
    }

    /// Return the path to the logs database.
    pub fn logs_db_path(&self) -> PathBuf {
        LOGS_DB.path(self.home())
    }

    /// Return the path to the goals database.
    pub fn goals_db_path(&self) -> PathBuf {
        GOALS_DB.path(self.home())
    }

    /// Return the path to the memories database.
    pub fn memories_db_path(&self) -> PathBuf {
        MEMORIES_DB.path(self.home())
    }

    /// Return the path to the durable user-message queue database.
    pub fn queue_db_path(&self) -> PathBuf {
        QUEUE_DB.path(self.home())
    }

    /// Return the path to the paginated thread-history database.
    pub fn thread_history_db_path(&self) -> PathBuf {
        THREAD_HISTORY_DB.path(self.home())
    }

    /// Return the paths to every database managed by the state runtime.
    pub fn runtime_db_paths(&self) -> Vec<RuntimeDbPath> {
        RUNTIME_DBS
            .iter()
            .map(|spec| RuntimeDbPath {
                label: spec.label,
                path: spec.path(self.home()),
            })
            .collect()
    }

    pub(super) async fn open_state_db(
        &self,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        // New state DBs should use incremental auto-vacuum, but retrofitting an
        // existing DB requires a full VACUUM. Do not attempt that during process
        // startup: it is maintenance work that can contend with foreground writers.
        self.open_runtime_db(STATE_DB, migrator, telemetry_override)
            .await
    }

    pub(super) async fn open_logs_db(
        &self,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        self.open_runtime_db(LOGS_DB, migrator, telemetry_override)
            .await
    }

    pub(super) async fn open_goals_db(
        &self,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        self.open_runtime_db(GOALS_DB, migrator, telemetry_override)
            .await
    }

    pub(super) async fn open_memories_db(
        &self,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        self.open_runtime_db(MEMORIES_DB, migrator, telemetry_override)
            .await
    }

    pub(super) async fn open_queue_db(
        &self,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        self.open_runtime_db(QUEUE_DB, migrator, telemetry_override)
            .await
    }

    pub(super) async fn open_thread_history_db(
        &self,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        self.open_runtime_db(THREAD_HISTORY_DB, migrator, telemetry_override)
            .await
    }

    async fn open_runtime_db(
        &self,
        spec: RuntimeDbSpec,
        migrator: &Migrator,
        telemetry_override: Option<&dyn DbTelemetry>,
    ) -> anyhow::Result<SqlitePool> {
        let path = spec.path(self.home());
        let started = Instant::now();
        let pool_result = self
            .open_read_write_pool(&path)
            .await
            .map_err(anyhow::Error::from);
        telemetry::record_init_result(
            telemetry_override,
            spec.kind,
            spec.open_phase,
            started.elapsed(),
            &pool_result,
        );
        let pool = pool_result.map_err(|source| {
            RuntimeDbInitError::new(spec.label, "open", path.as_path(), source)
        })?;
        let started = Instant::now();
        let migrate_result = async {
            if matches!(spec.kind, DbKind::State) {
                repair_legacy_recency_migration_version(&pool, migrator).await?;
            }
            migrator.run(&pool).await.map_err(anyhow::Error::from)
        }
        .await;
        telemetry::record_init_result(
            telemetry_override,
            spec.kind,
            spec.migrate_phase,
            started.elapsed(),
            &migrate_result,
        );
        if let Err(source) = migrate_result {
            pool.close().await;
            return Err(
                RuntimeDbInitError::new(spec.label, "migrate", path.as_path(), source).into(),
            );
        }
        Ok(pool)
    }

    /// Open a single in-memory database for fixture-level migration checks.
    ///
    /// Keep foreign keys enabled and the original single-connection pool.
    /// This non-durable fixture pool must not hold production evidence.
    pub async fn open_in_memory_test_pool() -> Result<SqlitePool, Error> {
        SqlitePoolOptions::new()
            .max_connections(1)
            .connect_with(
                SqliteConnectOptions::new()
                    .in_memory(true)
                    .foreign_keys(true)
                    .log_statements(LevelFilter::Off),
            )
            .await
    }

    /// Open the compact owner's four-connection durable database from its URL.
    ///
    /// Preserve the compact URL parser and WAL/FULL/foreign-key profile. The
    /// caller still owns migrations, authorization fences, and transactions.
    pub async fn open_compaction_pool(database_url: &str) -> Result<SqlitePool, Error> {
        let options = durable_evidence_url_options(database_url)?.create_if_missing(true);
        SqlitePoolOptions::new()
            .max_connections(4)
            .connect_with(options)
            .await
    }

    /// Open a writable Codex SQLite database, creating it if necessary.
    pub async fn open_read_write_pool(&self, path: &Path) -> Result<SqlitePool, Error> {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(true)
            .journal_mode(SqliteJournalMode::Wal)
            .synchronous(SqliteSynchronous::Normal)
            .auto_vacuum(SqliteAutoVacuum::Incremental)
            .busy_timeout(Duration::from_secs(5))
            .log_statements(LevelFilter::Off);
        SqlitePoolOptions::new()
            .max_connections(5)
            .connect_with(options)
            .await
    }

    /// Open an append-only evidence database with full synchronous durability.
    ///
    /// Evidence owners remain responsible for their own migrations and must
    /// not route authoritative corruption through the rebuildable state-DB
    /// recovery path.
    pub async fn open_durable_evidence_pool(&self, path: &Path) -> Result<SqlitePool, Error> {
        let options = durable_evidence_path_options(path).create_if_missing(true);
        SqlitePoolOptions::new()
            .max_connections(5)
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
        let commit_allowed = Arc::new(commit_allowed);
        let before_checkout = Arc::new(before_checkout);
        let before_reuse = Arc::clone(&before_checkout);
        let options = durable_evidence_path_options(path).create_if_missing(true);
        SqlitePoolOptions::new()
            .max_connections(5)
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

    /// Open an existing evidence database for normal production runtime writes.
    ///
    /// This constructor never creates a database and never runs migrations. The
    /// caller must first verify the complete migration ledger and schema through
    /// a read-only connection. The installed authorizer is defense in depth on
    /// top of the evidence schema's immutable-row triggers: application DML is
    /// allowed, while control-plane mutations fail during statement preparation.
    pub async fn open_existing_durable_evidence_runtime_pool(
        &self,
        path: &Path,
    ) -> Result<SqlitePool, Error> {
        if path.parent() != Some(self.home()) || path.file_name().is_none() {
            return Err(Error::Protocol(
                "evidence runtime database must be a direct child of the configured SQLite home"
                    .to_string(),
            ));
        }
        let options = durable_evidence_path_options(path)
            .create_if_missing(false)
            .pragma("trusted_schema", "OFF");
        SqlitePoolOptions::new()
            .max_connections(5)
            .after_connect(|connection, _metadata| {
                Box::pin(async move {
                    let mut handle = connection.lock_handle().await?;
                    // SAFETY: `lock_handle` excludes SQLx's worker for this
                    // connection. The callback and user-data pointer are static,
                    // retain no connection-owned references, allocate no SQLite
                    // resources, and remain valid for the connection lifetime.
                    let result = unsafe {
                        libsqlite3_sys::sqlite3_set_authorizer(
                            handle.as_raw_handle().as_ptr(),
                            Some(crate::sqlite_evidence_runtime::evidence_runtime_authorizer),
                            std::ptr::null_mut(),
                        )
                    };
                    if result != libsqlite3_sys::SQLITE_OK {
                        return Err(Error::Protocol(format!(
                            "failed to install evidence SQLite authorizer: {result}"
                        )));
                    }
                    Ok(())
                })
            })
            .connect_with(options)
            .await
    }

    /// Open an owner-scoped durable evidence database specified by a SQLite URL.
    /// This preserves URI connection modes while enforcing WAL, full sync, and foreign keys.
    pub async fn open_durable_evidence_url(database_url: &str) -> Result<SqlitePool, Error> {
        let options = durable_evidence_url_options(database_url)?.create_if_missing(true);
        SqlitePoolOptions::new()
            .max_connections(4)
            .connect_with(options)
            .await
    }

    /// Configure a lazy pool for an existing owner database, preserving any
    /// connection lifecycle callbacks supplied by the caller.
    pub fn open_existing_lazy_durable_evidence_url(
        database_url: &str,
        pool_options: SqlitePoolOptions,
    ) -> Result<SqlitePool, Error> {
        let options = durable_evidence_url_options(database_url)?.create_if_missing(false);
        Ok(pool_options.connect_lazy_with(options))
    }

    /// Checkpoint a private recovery candidate after all validation handles close.
    ///
    /// The owner must hold its recovery fence and pass a newly materialized copy,
    /// never the suspect source. A single connection permits the journal-mode
    /// switch that a pool's other live handles would otherwise block.
    pub async fn checkpoint_private_recovery_database(&self, path: &Path) -> Result<(), Error> {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(false)
            .synchronous(SqliteSynchronous::Full)
            .foreign_keys(true)
            .busy_timeout(Duration::from_secs(5))
            .log_statements(LevelFilter::Off);
        let mut connection = options.connect().await?;
        let checkpoint = async {
            let (busy, _, _): (i32, i32, i32) = sqlx::query_as("PRAGMA wal_checkpoint(TRUNCATE)")
                .fetch_one(&mut connection)
                .await?;
            if busy != 0 {
                return Err(Error::Protocol(
                    "recovery candidate checkpoint is busy".to_string(),
                ));
            }
            let journal_mode: String = sqlx::query_scalar("PRAGMA journal_mode=DELETE")
                .fetch_one(&mut connection)
                .await?;
            if !journal_mode.eq_ignore_ascii_case("delete") {
                return Err(Error::Protocol(
                    "recovery candidate could not checkpoint to a single-file cut".to_string(),
                ));
            }
            Ok(())
        }
        .await;
        let close = connection.close().await;
        checkpoint?;
        close
    }

    /// Retained only so callers fail closed instead of reopening a suspect
    /// lexical source path with a reconnect-capable writer pool.
    ///
    /// Writable recovery binds [`Self::bind_existing_recovery_database`],
    /// captures an identity-checked copy from retained descriptors, validates
    /// that copy against an independently retained current-cut witness, and
    /// opens only the new generation. This path-based source reopen therefore
    /// remains deliberately unavailable.
    pub async fn open_existing_durable_evidence_pool(
        &self,
        path: &Path,
    ) -> Result<SqlitePool, Error> {
        let _ = (self, path);
        Err(Error::Protocol(
            "path-based SQLite recovery is disabled".to_string(),
        ))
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
            .create_if_missing(false)
            .read_only(true)
            .synchronous(SqliteSynchronous::Full)
            .foreign_keys(true)
            .busy_timeout(Duration::from_secs(5))
            .log_statements(LevelFilter::Off);
        SqlitePoolOptions::new()
            .max_connections(5)
            .after_connect(|connection, _metadata| {
                Box::pin(async move {
                    connection.lock_handle().await?.set_commit_hook(|| false);
                    Ok(())
                })
            })
            .connect_with(options)
            .await
    }

    /// Open an existing Codex SQLite database without creating or modifying it.
    pub async fn open_read_only_pool(&self, path: &Path) -> Result<SqlitePool, Error> {
        let options = SqliteConnectOptions::new()
            .filename(path)
            .create_if_missing(false)
            .read_only(true)
            .log_statements(LevelFilter::Off);
        SqlitePoolOptions::new()
            .max_connections(1)
            .connect_with(options)
            .await
    }
}

#[cfg(test)]
mod tests {
    use super::SqliteConfig;
    use crate::runtime::test_support::unique_temp_dir;
    use codex_utils_absolute_path::test_support::PathExt;
    use pretty_assertions::assert_eq;

    #[tokio::test]
    async fn durable_evidence_pool_enables_recursive_triggers_on_each_connection()
    -> anyhow::Result<()> {
        let home = unique_temp_dir();
        std::fs::create_dir(&home)?;
        let _cleanup = scopeguard::guard(home.clone(), |home| {
            let _ = std::fs::remove_dir_all(home);
        });
        let config = SqliteConfig::new_for_testing(home.as_path().abs());
        let pool = config
            .open_durable_evidence_pool(&home.join("evidence.sqlite3"))
            .await?;
        let mut first = pool.acquire().await?;
        let mut second = pool.acquire().await?;
        for connection in [&mut *first, &mut *second] {
            let enabled: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
                .fetch_one(connection)
                .await?;
            assert_eq!(enabled, 1);
        }
        drop((first, second));
        pool.close().await;
        Ok(())
    }

    #[tokio::test]
    async fn durable_evidence_url_pools_enable_recursive_triggers_on_each_connection()
    -> anyhow::Result<()> {
        let home = unique_temp_dir();
        std::fs::create_dir(&home)?;
        let _cleanup = scopeguard::guard(home.clone(), |home| {
            let _ = std::fs::remove_dir_all(home);
        });
        let database_url = format!("sqlite://{}", home.join("evidence-url.sqlite3").display());
        let eager = SqliteConfig::open_durable_evidence_url(&database_url).await?;
        let lazy = SqliteConfig::open_existing_lazy_durable_evidence_url(
            &database_url,
            sqlx::sqlite::SqlitePoolOptions::new().max_connections(2),
        )?;
        for (kind, pool) in [("eager", eager), ("lazy", lazy)] {
            let mut first = pool.acquire().await?;
            let mut second = pool.acquire().await?;
            for connection in [&mut *first, &mut *second] {
                let enabled: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
                    .fetch_one(connection)
                    .await?;
                assert_eq!(enabled, 1, "{kind} durable URL pool connection");
            }
            drop((first, second));
            pool.close().await;
        }
        Ok(())
    }

    #[tokio::test]
    async fn runtime_evidence_pool_inherits_durable_connection_invariants() -> anyhow::Result<()> {
        use sqlx::ConnectOptions;
        use sqlx::Connection;

        let home = unique_temp_dir();
        std::fs::create_dir(&home)?;
        let _cleanup = scopeguard::guard(home.clone(), |home| {
            let _ = std::fs::remove_dir_all(home);
        });
        let config = SqliteConfig::new_for_testing(home.as_path().abs());
        let path = home.join("evidence-runtime.sqlite3");
        config
            .open_durable_evidence_pool(&path)
            .await?
            .close()
            .await;
        let pool = config
            .open_existing_durable_evidence_runtime_pool(&path)
            .await?;

        // Inspect the actual options retained by the runtime pool without
        // changing the authorizer on any pooled connection. These settings
        // must be applied to every newly created SQLite connection.
        let options = pool.connect_options();
        let mut configured = options.connect().await?;
        let recursive_triggers: i64 = sqlx::query_scalar("PRAGMA recursive_triggers")
            .fetch_one(&mut configured)
            .await?;
        let busy_timeout: i64 = sqlx::query_scalar("PRAGMA busy_timeout")
            .fetch_one(&mut configured)
            .await?;
        assert_eq!(recursive_triggers, 1, "runtime pool recursive triggers");
        assert_eq!(busy_timeout, 5_000, "runtime pool busy timeout");
        configured.close().await?;

        let mut first = pool.acquire().await?;
        let mut second = pool.acquire().await?;
        for connection in [&mut *first, &mut *second] {
            for (query, expected) in [
                ("PRAGMA foreign_keys", 1_i64),
                ("PRAGMA synchronous", 2),
                ("PRAGMA trusted_schema", 0),
            ] {
                let actual: i64 = sqlx::query_scalar(query)
                    .fetch_one(&mut *connection)
                    .await?;
                assert_eq!(actual, expected, "runtime pool {query}");
            }
            let journal_mode: String = sqlx::query_scalar("PRAGMA journal_mode")
                .fetch_one(&mut *connection)
                .await?;
            assert_eq!(journal_mode, "wal");
        }
        drop((first, second));
        pool.close().await;
        Ok(())
    }
}

#[cfg(test)]
#[path = "sqlite_pool_tests.rs"]
mod pool_tests;

#[cfg(test)]
#[path = "sqlite_guarded_union_tests.rs"]
mod guarded_union_tests;
