//! Fixture-only IPC forwarding. The real owner handles original frames; the
//! first completed append reply is discarded without replaying the request.

use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::net::UnixStream;
use tokio::task::JoinSet;

use crate::TestResult;

pub(super) struct ReplyLoss {
    original: PathBuf,
    forwarded: PathBuf,
    pub commits: Arc<AtomicUsize>,
    pub prepares: Arc<AtomicUsize>,
    pub decisions: Arc<AtomicUsize>,
    task: tokio::task::JoinHandle<()>,
}

impl ReplyLoss {
    pub async fn start(original: &Path) -> TestResult<Self> {
        Self::with_dropped_reply(original, true).await
    }

    pub async fn observe(original: &Path) -> TestResult<Self> {
        Self::with_dropped_reply(original, false).await
    }

    async fn with_dropped_reply(original: &Path, drop_reply: bool) -> TestResult<Self> {
        let forwarded = original.with_file_name("native-capture-forward.sock");
        std::fs::rename(original, &forwarded)?;
        let listener = UnixListener::bind(original)?;
        std::fs::set_permissions(original, std::fs::Permissions::from_mode(0o600))?;
        let commits = Arc::new(AtomicUsize::new(0));
        let prepares = Arc::new(AtomicUsize::new(0));
        let decisions = Arc::new(AtomicUsize::new(0));
        let count = Arc::clone(&commits);
        let preparing = Arc::clone(&prepares);
        let admitting = Arc::clone(&decisions);
        let target = forwarded.clone();
        let task = tokio::spawn(async move {
            let drop_next = Arc::new(AtomicBool::new(drop_reply));
            let mut tasks = JoinSet::new();
            loop {
                let accepted = tokio::select! {
                    _ = tasks.join_next(), if !tasks.is_empty() => continue,
                    accepted = listener.accept() => accepted,
                };
                let Ok((stream, _)) = accepted else {
                    break;
                };
                let target = target.clone();
                let drop_next = Arc::clone(&drop_next);
                let count = Arc::clone(&count);
                let preparing = Arc::clone(&preparing);
                let admitting = Arc::clone(&admitting);
                tasks.spawn(async move {
                    let _ = tokio::time::timeout(
                        Duration::from_secs(10),
                        forward(stream, target, drop_next, count, preparing, admitting),
                    )
                    .await;
                });
            }
        });
        Ok(Self {
            original: original.to_path_buf(),
            forwarded,
            commits,
            prepares,
            decisions,
            task,
        })
    }

    pub async fn stop(self) -> TestResult<()> {
        self.task.abort();
        let _ = self.task.await;
        std::fs::remove_file(&self.original)?;
        std::fs::rename(&self.forwarded, &self.original)?;
        Ok(())
    }
}

async fn read(stream: &mut UnixStream) -> TestResult<Vec<u8>> {
    let size = usize::try_from(stream.read_u32().await?)?;
    if size == 0 || size > 65_536 {
        return Err("fixture IPC bound".into());
    }
    let mut bytes = vec![0; size];
    stream.read_exact(&mut bytes).await?;
    Ok(bytes)
}

async fn write(stream: &mut UnixStream, bytes: &[u8]) -> TestResult<()> {
    stream.write_u32(u32::try_from(bytes.len())?).await?;
    stream.write_all(bytes).await?;
    stream.flush().await?;
    Ok(())
}

async fn forward(
    mut producer: UnixStream,
    target: PathBuf,
    drop_next: Arc<AtomicBool>,
    commits: Arc<AtomicUsize>,
    prepares: Arc<AtomicUsize>,
    decisions: Arc<AtomicUsize>,
) -> TestResult<()> {
    let mut owner = UnixStream::connect(target).await?;
    let request = read(&mut producer).await?;
    let decoded: serde_json::Value = serde_json::from_slice(&request)?;
    let admitting = decoded["value"]["operation"] == "admit_decision";
    write(&mut owner, &request).await?;
    if decoded["value"]["operation"] == "prepare" {
        prepares.fetch_add(1, Ordering::SeqCst);
    }
    let reply = read(&mut owner).await?;
    let decoded: serde_json::Value = serde_json::from_slice(&reply)?;
    let prepared = decoded["value"]["state"] == "prepared";
    if admitting && decoded["value"]["state"] == "appended" {
        decisions.fetch_add(1, Ordering::SeqCst);
        if drop_next.swap(false, Ordering::SeqCst) {
            return Ok(());
        }
    }
    write(&mut producer, &reply).await?;
    if prepared {
        write(&mut owner, &read(&mut producer).await?).await?;
        let reply = read(&mut owner).await?;
        let decoded: serde_json::Value = serde_json::from_slice(&reply)?;
        if decoded["value"]["state"] == "appended" {
            commits.fetch_add(1, Ordering::SeqCst);
            if drop_next.swap(false, Ordering::SeqCst) {
                return Ok(());
            }
        }
        write(&mut producer, &reply).await?;
    }
    Ok(())
}
