//! Scoped pauses inside actual SQLite VM execution. Never compiled into production.

use sqlx::SqliteConnection;
use sqlx::SqlitePool;
use std::collections::BTreeMap;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;
use tokio::sync::oneshot;

pub(super) const WAIT_LIMIT: Duration = Duration::from_secs(/*secs*/ 5);
pub(super) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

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

pub(super) struct Pause {
    entered: oneshot::Receiver<()>,
    release: Option<mpsc::Sender<()>>,
    resumed: Arc<AtomicBool>,
    armed_path: Option<PathBuf>,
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
                armed_path: None,
            },
            WorkerPause {
                entered: Some(entered),
                release: worker_release,
                resumed,
            },
        )
    }

    pub(super) async fn entered(&mut self) -> TestResult {
        tokio::time::timeout(WAIT_LIMIT, &mut self.entered).await??;
        Ok(())
    }

    pub(super) fn resume(&mut self) -> TestResult {
        self.release
            .take()
            .ok_or_else(|| io::Error::other("pause already resumed"))?
            .send(())?;
        Ok(())
    }

    pub(super) fn verify_resumed(&self) -> TestResult {
        if !self.resumed.load(Ordering::Acquire) {
            return Err(
                io::Error::other("SQLite worker timed out instead of receiving release").into(),
            );
        }
        Ok(())
    }
}

impl Drop for Pause {
    fn drop(&mut self) {
        // Cleanup on an assertion/error also releases the actual waiting worker.
        if let Some(release) = self.release.take() {
            let _ = release.send(());
        }
        if let Some(path) = self.armed_path.take()
            && let Ok(mut pauses) = pauses().lock()
        {
            pauses.remove(&path);
        }
    }
}

fn pauses() -> &'static Mutex<BTreeMap<PathBuf, WorkerPause>> {
    static PAUSES: OnceLock<Mutex<BTreeMap<PathBuf, WorkerPause>>> = OnceLock::new();
    PAUSES.get_or_init(|| Mutex::new(BTreeMap::new()))
}

pub(super) fn arm(path: &Path) -> TestResult<Pause> {
    let (mut control, worker) = Pause::new();
    let mut pauses = pauses()
        .lock()
        .map_err(|_| io::Error::other("SQLite pause map poisoned"))?;
    if pauses.contains_key(path) {
        return Err(io::Error::other("duplicate SQLite pause path").into());
    }
    pauses.insert(path.to_path_buf(), worker);
    control.armed_path = Some(path.to_path_buf());
    Ok(control)
}

pub(super) async fn pause_if_armed(pool: &SqlitePool, path: &Path) -> Result<(), sqlx::Error> {
    let worker = take_armed(path)?;
    let Some(worker) = worker else {
        return Ok(());
    };
    let mut connection = pool.acquire().await?;
    pause_acquired(&mut connection, worker).await
}

pub(super) async fn pause_acquired_if_armed(
    connection: &mut SqliteConnection,
    path: &Path,
) -> Result<(), sqlx::Error> {
    let Some(worker) = take_armed(path)? else {
        return Ok(());
    };
    pause_acquired(connection, worker).await
}

fn take_armed(path: &Path) -> Result<Option<WorkerPause>, sqlx::Error> {
    Ok(pauses()
        .lock()
        .map_err(|_| sqlx::Error::Protocol("SQLite pause map poisoned".into()))?
        .remove(path))
}

async fn pause_acquired(
    connection: &mut SqliteConnection,
    mut worker: WorkerPause,
) -> Result<(), sqlx::Error> {
    connection
        .lock_handle()
        .await?
        .set_progress_handler(/*num_ops*/ 1, move || worker.wait());
    let result = sqlx::query("SELECT 1").execute(&mut *connection).await;
    connection.lock_handle().await?.remove_progress_handler();
    result.map(|_| ())
}
