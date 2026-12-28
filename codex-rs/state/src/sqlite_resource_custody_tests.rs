//! Actual SQLite worker lifetime tests; no Root identity or authority is supplied.

use super::SqliteConfig;
use crate::runtime::test_support::unique_temp_dir;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;
use sqlx::ConnectOptions;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;
use std::collections::BTreeMap;
use std::ffi::CStr;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::future::Future;
use std::future::poll_fn;
use std::io;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::task::Poll;
use std::time::Duration;
use tokio::sync::oneshot;

const WAIT_LIMIT: Duration = Duration::from_secs(/*secs*/ 5);

struct Fixture {
    home: scopeguard::ScopeGuard<PathBuf, fn(PathBuf)>,
    config: SqliteConfig,
    database: PathBuf,
    writer_path: PathBuf,
}

impl Fixture {
    fn new() -> anyhow::Result<Self> {
        let path = unique_temp_dir();
        std::fs::DirBuilder::new()
            .mode(/*mode*/ 0o700)
            .create(&path)?;
        let path = path.canonicalize()?;
        let home = scopeguard::guard(path, cleanup as fn(PathBuf));
        let config = SqliteConfig::new_for_testing(home.as_path().abs());
        let database = home.join("custody.sqlite3");
        let writer_path = home.join("original-writer.lock");
        Ok(Self {
            home,
            config,
            database,
            writer_path,
        })
    }

    fn writer(&self) -> io::Result<Arc<File>> {
        let writer = OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .mode(/*mode*/ 0o600)
            .open(&self.writer_path)?;
        writer.try_lock().map_err(io::Error::other)?;
        Ok(Arc::new(writer))
    }

    fn assert_held(&self) -> anyhow::Result<()> {
        let other = OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.writer_path)?;
        anyhow::ensure!(
            matches!(other.try_lock(), Err(TryLockError::WouldBlock)),
            "the original file must stay locked while SQLite is paused"
        );
        Ok(())
    }

    async fn await_released(&self) -> anyhow::Result<()> {
        let other = OpenOptions::new()
            .read(true)
            .write(true)
            .open(&self.writer_path)?;
        tokio::time::timeout(WAIT_LIMIT, async {
            loop {
                match other.try_lock() {
                    Ok(()) => return Ok::<(), io::Error>(()),
                    Err(TryLockError::WouldBlock) => tokio::task::yield_now().await,
                    Err(TryLockError::Error(error)) => return Err(error),
                }
            }
        })
        .await??;
        Ok(())
    }
}

fn cleanup(path: PathBuf) {
    let _ = std::fs::remove_dir_all(path);
}

struct WorkerPause {
    entered: Option<oneshot::Sender<()>>,
    release: mpsc::Receiver<()>,
    resumed: Arc<AtomicBool>,
}

impl WorkerPause {
    fn wait(&mut self) -> bool {
        if let Some(entered) = self.entered.take() {
            let _ = entered.send(());
            let resumed = self.release.recv_timeout(WAIT_LIMIT).is_ok();
            self.resumed.store(resumed, Ordering::Release);
        }
        self.resumed.load(Ordering::Acquire)
    }
}

struct Pause {
    entered: oneshot::Receiver<()>,
    release: Option<mpsc::Sender<()>>,
    resumed: Arc<AtomicBool>,
    first_connect_path: Option<Vec<u8>>,
}

impl Pause {
    fn new() -> (Self, WorkerPause) {
        let (entered, receiver) = oneshot::channel();
        let (release, worker_release) = mpsc::channel();
        let resumed = Arc::new(AtomicBool::new(/*v*/ false));
        (
            Self {
                entered: receiver,
                release: Some(release),
                resumed: Arc::clone(&resumed),
                first_connect_path: None,
            },
            WorkerPause {
                entered: Some(entered),
                release: worker_release,
                resumed,
            },
        )
    }

    async fn entered(&mut self) -> anyhow::Result<()> {
        tokio::time::timeout(WAIT_LIMIT, &mut self.entered).await??;
        Ok(())
    }

    fn resume(&mut self) -> anyhow::Result<()> {
        self.release
            .take()
            .ok_or_else(|| io::Error::other("pause already resumed"))?
            .send(())?;
        Ok(())
    }

    fn assert_resumed(&self) -> anyhow::Result<()> {
        anyhow::ensure!(
            self.resumed.load(Ordering::Acquire),
            "worker timed out instead of receiving release"
        );
        Ok(())
    }
}

impl Drop for Pause {
    fn drop(&mut self) {
        // Error unwinding still releases this test's real worker; it is never detached indefinitely.
        if let Some(release) = self.release.take() {
            let _ = release.send(());
        }
        if let Some(path) = self.first_connect_path.take()
            && let Ok(mut entries) = first_connect_pauses().lock()
        {
            entries.remove(&path);
        }
    }
}

fn first_connect_pauses() -> &'static Mutex<BTreeMap<Vec<u8>, WorkerPause>> {
    static PAUSES: OnceLock<Mutex<BTreeMap<Vec<u8>, WorkerPause>>> = OnceLock::new();
    PAUSES.get_or_init(|| Mutex::new(BTreeMap::new()))
}

unsafe extern "C" fn pause_original_sqlite_open(
    database: *mut libsqlite3_sys::sqlite3,
    _error: *mut *mut std::ffi::c_char,
    _api: *const libsqlite3_sys::sqlite3_api_routines,
) -> std::ffi::c_int {
    // SAFETY: SQLite invokes this registered callback with its live opening handle.
    // sqlite3_db_filename only borrows the named database's filename.
    let filename = unsafe { libsqlite3_sys::sqlite3_db_filename(database, c"main".as_ptr()) };
    if filename.is_null() {
        return libsqlite3_sys::SQLITE_OK;
    }
    // SAFETY: a non-null sqlite3_db_filename result is a SQLite-owned C string
    // which remains valid during this callback. No pointer escapes the call.
    let filename = unsafe { CStr::from_ptr(filename) }.to_bytes();
    let pause = match first_connect_pauses().lock() {
        Ok(mut entries) => entries.remove(filename),
        Err(_) => return libsqlite3_sys::SQLITE_ERROR,
    };
    match pause {
        Some(mut pause) => {
            if pause.wait() {
                libsqlite3_sys::SQLITE_OK
            } else {
                libsqlite3_sys::SQLITE_ERROR
            }
        }
        None => libsqlite3_sys::SQLITE_OK,
    }
}

fn pause_first_connect(path: &Path) -> anyhow::Result<Pause> {
    static REGISTRATION: OnceLock<i32> = OnceLock::new();
    let registration = *REGISTRATION.get_or_init(|| {
        // SAFETY: the static function has the exact locked libsqlite3-sys 0.39.1
        // entry-point type. It only pauses paths registered by these tests.
        unsafe { libsqlite3_sys::sqlite3_auto_extension(Some(pause_original_sqlite_open)) }
    });
    anyhow::ensure!(
        registration == libsqlite3_sys::SQLITE_OK,
        "SQLite auto-extension registration failed"
    );
    let key = path.as_os_str().as_encoded_bytes().to_vec();
    let (mut control, worker) = Pause::new();
    let mut entries = first_connect_pauses()
        .lock()
        .map_err(|_| io::Error::other("first-connect pause map poisoned"))?;
    anyhow::ensure!(!entries.contains_key(&key), "duplicate first-connect path");
    entries.insert(key.clone(), worker);
    control.first_connect_path = Some(key);
    Ok(control)
}

#[tokio::test]
async fn first_connect_cancellation_keeps_writer_until_sqlite_open_returns() -> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let writer = fixture.writer()?;
    let mut pause = pause_first_connect(&fixture.database)?;
    let mut opening = Box::pin(
        fixture
            .config
            .open_durable_evidence_pool_guarded_with_custody(
                &fixture.database,
                || true,
                Arc::clone(&writer),
            ),
    );
    tokio::select! {
        entered = pause.entered() => entered?,
        _ = &mut opening => panic!("opening returned before the actual SQLite open pause"),
    }
    assert!(fixture.database.is_file());
    drop(opening);
    drop(writer);
    fixture.assert_held()?;
    pause.resume()?;
    fixture.await_released().await?;
    pause.assert_resumed()?;
    Ok(())
}

#[tokio::test]
async fn after_connect_failure_closes_real_connection_before_releasing_writer() -> anyhow::Result<()>
{
    let fixture = Fixture::new()?;
    let writer = fixture.writer()?;
    let options = SqliteConnectOptions::new()
        .filename(&fixture.database)
        .create_if_missing(/*create*/ true)
        .retain_connection_resource(&writer);
    let saved_options = options.clone();
    let (mut pause, worker) = Pause::new();
    let callback_pause = Arc::new(Mutex::new(Some(worker)));
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let callback_calls = Arc::clone(&calls);
    let mut opening = Box::pin(
        SqlitePoolOptions::new()
            .max_connections(/*max*/ 1)
            .acquire_timeout(WAIT_LIMIT)
            .after_connect(move |connection, _metadata| {
                let worker = Arc::clone(&callback_pause);
                let calls = Arc::clone(&callback_calls);
                Box::pin(async move {
                    calls.fetch_add(/*val*/ 1, Ordering::AcqRel);
                    let mut worker = worker
                        .lock()
                        .map_err(|_| sqlx::Error::Protocol("pause poisoned".into()))?
                        .take()
                        .ok_or_else(|| {
                            sqlx::Error::Protocol("unexpected second callback".into())
                        })?;
                    connection
                        .lock_handle()
                        .await?
                        .set_progress_handler(/*num_ops*/ 1, move || worker.wait());
                    sqlx::query("SELECT 1").execute(&mut *connection).await?;
                    Err(sqlx::Error::Protocol(
                        "intentional after_connect failure".into(),
                    ))
                })
            })
            .connect_with(options),
    );
    tokio::select! {
        entered = pause.entered() => entered?,
        _ = &mut opening => panic!("after_connect never entered the real SQLite query"),
    }
    drop(writer);
    fixture.assert_held()?;
    pause.resume()?;
    let result = tokio::time::timeout(WAIT_LIMIT, opening).await?;
    assert!(matches!(result, Err(sqlx::Error::Protocol(_))));
    assert!(calls.load(Ordering::Acquire) >= 1);
    fixture.await_released().await?;
    pause.assert_resumed()?;
    assert!(matches!(
        saved_options.connect().await,
        Err(sqlx::Error::Protocol(_))
    ));
    Ok(())
}

#[tokio::test]
async fn closed_pool_and_options_clones_do_not_keep_the_original_writer_locked()
-> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let writer = fixture.writer()?;
    let options = SqliteConnectOptions::new()
        .filename(&fixture.database)
        .create_if_missing(/*create*/ true)
        .retain_connection_resource(&writer);
    let saved_options = options.clone();
    let pool = SqlitePoolOptions::new()
        .max_connections(/*max*/ 1)
        .connect_with(options)
        .await?;
    let closed_clone = pool.clone();
    drop(writer);
    fixture.assert_held()?;
    tokio::time::timeout(WAIT_LIMIT, pool.close()).await?;
    fixture.await_released().await?;
    assert!(closed_clone.is_closed());
    assert!(matches!(
        saved_options.connect().await,
        Err(sqlx::Error::Protocol(_))
    ));
    drop((saved_options, closed_clone, pool));
    Ok(())
}

#[tokio::test]
async fn cancelled_read_only_query_and_close_retain_writer_until_sqlite_worker_stops()
-> anyhow::Result<()> {
    let fixture = Fixture::new()?;
    let initial = fixture
        .config
        .open_durable_evidence_pool(&fixture.database)
        .await?;
    sqlx::query("CREATE TABLE custody_probe (value INTEGER NOT NULL)")
        .execute(&initial)
        .await?;
    sqlx::query("INSERT INTO custody_probe VALUES (17)")
        .execute(&initial)
        .await?;
    initial.close().await;
    let writer = fixture.writer()?;
    let pool = fixture
        .config
        .open_read_only_pool_with_custody(&fixture.database, Arc::clone(&writer))
        .await?;
    let closed_clone = pool.clone();
    let mut connection = pool.acquire().await?;
    let (mut pause, mut worker) = Pause::new();
    connection
        .lock_handle()
        .await?
        .set_progress_handler(/*num_ops*/ 1, move || worker.wait());
    let mut query = Box::pin(
        sqlx::query_scalar::<_, i64>("SELECT value FROM custody_probe").fetch_one(&mut *connection),
    );
    tokio::select! {
        entered = pause.entered() => entered?,
        _ = &mut query => panic!("read-only query returned before its real SQLite pause"),
    }
    drop(query);
    drop(connection);
    let mut closing = Box::pin(pool.close());
    let pending = poll_fn(|context| Poll::Ready(closing.as_mut().poll(context).is_pending())).await;
    assert!(
        pending,
        "close must still wait for the paused actual worker"
    );
    drop(closing);
    drop(writer);
    fixture.assert_held()?;
    pause.resume()?;
    tokio::time::timeout(WAIT_LIMIT, closed_clone.close()).await?;
    fixture.await_released().await?;
    pause.assert_resumed()?;
    assert!(pool.is_closed());
    let observed = fixture
        .config
        .open_read_only_pool(&fixture.database)
        .await?;
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT value FROM custody_probe")
            .fetch_one(&observed)
            .await?,
        17
    );
    observed.close().await;
    assert!(fixture.home.is_dir());
    Ok(())
}
