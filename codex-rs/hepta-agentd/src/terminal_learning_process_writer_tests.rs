//! Exercise the actual native work envelope with an independently probed File.
//! These are custody regressions, not an inference or learning qualification.

use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;

use super::OriginalProcessWork;
use super::TerminalLearningErrorV1;

const WATCHDOG: Duration = Duration::from_secs(/*secs*/ 5);

fn locked_writer(path: &Path) -> io::Result<Arc<File>> {
    let file = OpenOptions::new()
        .read(/*read*/ true)
        .write(/*write*/ true)
        .create_new(/*create_new*/ true)
        .open(path)?;
    file.try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(Arc::new(file))
}

fn is_locked(path: &Path) -> io::Result<bool> {
    let probe = OpenOptions::new()
        .read(/*read*/ true)
        .write(/*write*/ true)
        .open(path)?;
    match probe.try_lock() {
        Err(std::fs::TryLockError::WouldBlock) => Ok(true),
        Err(std::fs::TryLockError::Error(error)) => Err(error),
        Ok(()) => {
            probe.unlock()?;
            Ok(false)
        }
    }
}

struct ObservedResources {
    original: Weak<File>,
    path: PathBuf,
    retired_while_held: Arc<AtomicBool>,
}

impl Drop for ObservedResources {
    fn drop(&mut self) {
        self.retired_while_held.store(
            self.original.upgrade().is_some() && matches!(is_locked(&self.path), Ok(true)),
            Ordering::SeqCst,
        );
    }
}

#[test]
fn unstarted_terminal_native_work_retires_resources_before_original_file() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("original-writer");
    let writer = locked_writer(&path)?;
    let original = Arc::downgrade(&writer);
    let retired_while_held = Arc::new(AtomicBool::default());
    let resources = ObservedResources {
        original: original.clone(),
        path: path.clone(),
        retired_while_held: Arc::clone(&retired_while_held),
    };
    let native = OriginalProcessWork {
        work: move || -> super::JobResult {
            drop(resources);
            Err(TerminalLearningErrorV1::CommitUncertain)
        },
        process_writer_lifetime: Some(Arc::clone(&writer)),
    };
    let same = native
        .process_writer_lifetime
        .as_ref()
        .is_some_and(|held| Arc::ptr_eq(held, &writer));
    drop(writer);
    let held_before = is_locked(&path);
    drop(native);
    assert!(same);
    assert!(held_before?);
    assert!(retired_while_held.load(Ordering::SeqCst));
    assert!(original.upgrade().is_none());
    assert!(!is_locked(&path)?);
    Ok(())
}

#[tokio::test]
async fn cancelled_terminal_wait_keeps_original_file_until_native_work_retires()
-> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("original-writer");
    let writer = locked_writer(&path)?;
    let original = Arc::downgrade(&writer);
    let retired_while_held = Arc::new(AtomicBool::default());
    let resources = ObservedResources {
        original: original.clone(),
        path: path.clone(),
        retired_while_held: Arc::clone(&retired_while_held),
    };
    let (entered, entry) = tokio::sync::oneshot::channel();
    let (release, released) = std::sync::mpsc::sync_channel::<()>(/*bound*/ 1);
    let native = OriginalProcessWork {
        work: move || -> super::JobResult {
            let _resources = resources;
            let _ = entered.send(());
            let _ = released.recv_timeout(WATCHDOG);
            Err(TerminalLearningErrorV1::CommitUncertain)
        },
        process_writer_lifetime: Some(Arc::clone(&writer)),
    };
    let (retired, retirement) = tokio::sync::oneshot::channel();
    let native = tokio::task::spawn_blocking(move || {
        let result = native.run();
        let _ = retired.send(());
        result
    });
    let observer = tokio::spawn(async move { native.await });
    drop(writer);
    let entered = tokio::time::timeout(WATCHDOG, entry).await;
    observer.abort();
    let observation = observer.await;
    let held_after_cancel = is_locked(&path);
    let same_file_alive = original.upgrade().is_some();
    // Always unblock native work and observe retirement before any assertion.
    let release_result = release.send(());
    let retired = tokio::time::timeout(WATCHDOG, retirement).await;
    entered??;
    release_result?;
    retired??;
    assert!(matches!(observation, Err(error) if error.is_cancelled()));
    assert!(held_after_cancel?);
    assert!(same_file_alive);
    assert!(retired_while_held.load(Ordering::SeqCst));
    assert!(original.upgrade().is_none());
    assert!(!is_locked(&path)?);
    Ok(())
}
