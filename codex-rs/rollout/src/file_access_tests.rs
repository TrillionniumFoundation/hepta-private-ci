use std::fs;
use std::fs::OpenOptions;
use std::io;
use std::io::Write;
use std::sync::Arc;
use std::sync::mpsc;
use std::time::Duration;

use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::oneshot;

use super::AppendFile;
use super::RolloutFileLease;

#[tokio::test]
async fn cancelled_waiter_retains_lease_until_actual_io_finishes() -> anyhow::Result<()> {
    let home = TempDir::new()?;
    let path = home.path().join("rollout.jsonl");
    fs::write(&path, b"before\n")?;
    let lease = RolloutFileLease::shared(&path)?;
    let mut sidecar = path.as_os_str().to_owned();
    sidecar.push(".access.lock");
    let original_sidecar = OpenOptions::new()
        .read(true)
        .write(true)
        .open(std::path::Path::new(&sidecar))?;
    let file = AppendFile::new(OpenOptions::new().append(true).open(&path)?, lease);
    let retained = Arc::downgrade(&file.inner);
    let (started_tx, started_rx) = oneshot::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let writer = tokio::spawn(async move {
        file.perform(move |mut output| {
            let _ = started_tx.send(());
            release_rx
                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                .map_err(io::Error::other)?;
            output.write_all(b"after cancellation\n")?;
            output.flush()
        })
        .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), started_rx).await??;
    writer.abort();
    assert!(writer.await.expect_err("waiter is cancelled").is_cancelled());

    // The cancelled future no longer owns AppendFile, but its real I/O closure does.
    let still_excluded = RolloutFileLease::try_exclusive(&path)?.is_none();
    release_tx.send(())?;
    let exclusive = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            if let Some(lease) = RolloutFileLease::try_exclusive(&path)? {
                break Ok::<_, io::Error>(lease);
            }
            tokio::task::yield_now().await;
        }
    })
    .await??;
    assert!(still_excluded);
    assert!(retained.upgrade().is_none());
    assert_eq!(fs::read(&path)?, b"before\nafter cancellation\n");

    // The old open sidecar still identifies the lock: release did not unlink it.
    assert!(matches!(
        original_sidecar.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(exclusive);
    Ok(())
}
