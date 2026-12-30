//! Real File-lock lifetime checks for the envelope used by material jobs and
//! responses. These tests do not replace the actual Root/SQLite qualifications.

use super::WriterHeld;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::OpenOptionsExt;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

fn original_writer() -> anyhow::Result<(tempfile::TempDir, Arc<File>, File)> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("original-writer.lock");
    let writer = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)?;
    writer.try_lock().map_err(std::io::Error::other)?;
    let competitor = OpenOptions::new().read(true).write(true).open(path)?;
    Ok((directory, Arc::new(writer), competitor))
}

#[test]
fn queued_material_work_retains_the_same_original_writer_file() -> anyhow::Result<()> {
    let (_directory, writer, competitor) = original_writer()?;
    let allocation = Arc::as_ptr(&writer);
    let weak = Arc::downgrade(&writer);
    let (sender, receiver) = mpsc::sync_channel(/*bound*/ 1);
    sender
        .send(WriterHeld {
            value: (),
            writer_custody: Some(writer),
        })
        .map_err(|_| anyhow::anyhow!("queued original work was not retained"))?;
    assert!(matches!(
        competitor.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    let queued = receiver.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
    assert_eq!(
        queued.writer_custody.as_ref().map(Arc::as_ptr),
        Some(allocation)
    );
    assert!(matches!(
        competitor.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(queued);
    assert!(weak.upgrade().is_none());
    competitor.try_lock().map_err(std::io::Error::other)?;
    Ok(())
}

#[test]
fn timed_out_material_wait_keeps_writer_until_running_work_finishes() -> anyhow::Result<()> {
    let (_directory, writer, competitor) = original_writer()?;
    let weak = Arc::downgrade(&writer);
    let work = WriterHeld {
        value: (),
        writer_custody: Some(writer),
    };
    let (started, ready) = mpsc::sync_channel(/*bound*/ 1);
    let (release, continue_work) = mpsc::sync_channel(/*bound*/ 1);
    let (response, receiver) = mpsc::sync_channel(/*bound*/ 1);
    let worker = std::thread::spawn(move || {
        let completed = work.map(|(), custody| -> anyhow::Result<()> {
            anyhow::ensure!(
                custody.is_some(),
                "original writer missing during actual work"
            );
            started.send(())?;
            continue_work.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
            Ok(())
        });
        assert!(
            completed.value.is_ok(),
            "material work failed: {:?}",
            completed.value
        );
        // The timed-out caller has discarded its response channel. Dropping
        // this original result must retire its payload before the File share.
        let discarded = response.send(completed);
        assert!(discarded.is_err());
    });
    ready.recv_timeout(Duration::from_secs(/*secs*/ 5))?;
    assert!(matches!(
        receiver.recv_timeout(Duration::from_millis(/*millis*/ 20)),
        Err(mpsc::RecvTimeoutError::Timeout)
    ));
    drop(receiver);
    assert!(weak.upgrade().is_some());
    assert!(matches!(
        competitor.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    release.send(())?;
    worker
        .join()
        .map_err(|_| anyhow::anyhow!("material worker panicked"))?;
    assert!(weak.upgrade().is_none());
    competitor.try_lock().map_err(std::io::Error::other)?;
    Ok(())
}

struct PayloadCleanup {
    competitor: File,
    observed_original_lock: Arc<AtomicBool>,
}

impl Drop for PayloadCleanup {
    fn drop(&mut self) {
        self.observed_original_lock.store(
            matches!(
                self.competitor.try_lock(),
                Err(std::fs::TryLockError::WouldBlock)
            ),
            Ordering::SeqCst,
        );
    }
}

#[test]
fn unread_material_response_retires_payload_before_original_writer() -> anyhow::Result<()> {
    let (directory, writer, competitor) = original_writer()?;
    let allocation = Arc::as_ptr(&writer);
    let weak = Arc::downgrade(&writer);
    let observed_original_lock = Arc::new(AtomicBool::new(/*v*/ false));
    let original_path = directory.path().join("original-writer.lock");
    let cleanup_competitor = OpenOptions::new()
        .read(true)
        .write(true)
        .open(original_path)?;
    let completed = WriterHeld {
        value: (),
        writer_custody: Some(writer),
    }
    .map(|(), custody| {
        assert_eq!(custody.map(Arc::as_ptr), Some(allocation));
        PayloadCleanup {
            competitor: cleanup_competitor,
            observed_original_lock: Arc::clone(&observed_original_lock),
        }
    });
    let (sender, receiver) = mpsc::sync_channel(/*bound*/ 1);
    sender
        .send(completed)
        .map_err(|_| anyhow::anyhow!("original result channel closed early"))?;
    // The production worker drops this per-job sender after its single send.
    drop(sender);
    assert!(matches!(
        competitor.try_lock(),
        Err(std::fs::TryLockError::WouldBlock)
    ));
    drop(receiver);
    assert!(observed_original_lock.load(Ordering::SeqCst));
    assert!(weak.upgrade().is_none());
    competitor.try_lock().map_err(std::io::Error::other)?;
    Ok(())
}
