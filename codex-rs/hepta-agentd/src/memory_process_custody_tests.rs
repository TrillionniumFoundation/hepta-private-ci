//! Real owned Child/File lifetimes with an injected wait-error result. These
//! tests do not claim a kernel wait fault or model-quality qualification.

use super::*;
use std::fs::OpenOptions;
use std::process::Stdio;
use std::sync::Weak;
use std::time::Duration;
use std::time::Instant;

use tokio::sync::Semaphore;

struct TestTable(Mutex<Vec<Slot>>);

impl Drop for TestTable {
    fn drop(&mut self) {
        let slots = self
            .0
            .get_mut()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        for slot in slots.drain(..) {
            if let Slot::Retained {
                mut child,
                _resources: resources,
                ..
            } = slot
            {
                let _ = child.kill();
                let _ = child.wait();
                drop(resources);
            }
        }
    }
}

fn locked_writer(root: &std::path::Path) -> anyhow::Result<(Arc<File>, File)> {
    let path = root.join("writer.lock");
    let writer = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)?;
    writer.lock()?;
    let observer = OpenOptions::new().read(true).write(true).open(path)?;
    Ok((Arc::new(writer), observer))
}

fn resources(
    root: &std::path::Path,
    name: &str,
    writer: Option<Arc<File>>,
    permit: Option<OwnedSemaphorePermit>,
) -> anyhow::Result<MemoryProcessResources> {
    let scratch = root.join(name);
    fs::create_dir(&scratch)?;
    Ok(MemoryProcessResources {
        _scratch: MemoryProcessScratch(scratch),
        _permit: permit,
        _entered: None,
        _writer: writer,
    })
}

fn command(program: &str, args: &[&str]) -> Command {
    let mut command = Command::new(program);
    command
        .args(args)
        .env_clear()
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    command
}

fn actual_reap_retained(table: &TestTable) -> anyhow::Result<()> {
    let retained = {
        let mut slots = table
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        std::mem::take(&mut *slots)
    };
    for slot in retained {
        if let Slot::Retained {
            mut child,
            _resources: resources,
            ..
        } = slot
        {
            let _ = child.kill();
            child.wait()?;
            drop(resources);
        }
    }
    Ok(())
}

#[test]
fn failed_wait_retains_original_child_file_scratch_and_both_capacity_permits() -> anyhow::Result<()>
{
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let slots = Arc::new(Semaphore::new(/*permits*/ 2));
    let (writer, observer) = locked_writer(root.path())?;
    let original: Weak<File> = Arc::downgrade(&writer);
    let mut first = MemoryProcessCustody::from_table(
        &table.0,
        &closed,
        resources(
            root.path(),
            "first",
            Some(Arc::clone(&writer)),
            Some(Arc::clone(&slots).try_acquire_owned()?),
        )?,
    )
    .map_err(anyhow::Error::msg)?;
    let mut second = MemoryProcessCustody::from_table(
        &table.0,
        &closed,
        resources(
            root.path(),
            "second",
            Some(Arc::clone(&writer)),
            Some(Arc::clone(&slots).try_acquire_owned()?),
        )?,
    )
    .map_err(anyhow::Error::msg)?;
    first
        .spawn(&mut command("/bin/sleep", &["30"]))
        .map_err(anyhow::Error::msg)?;
    second
        .spawn(&mut command("/bin/sleep", &["30"]))
        .map_err(anyhow::Error::msg)?;
    assert!(first.try_wait()?.is_none());
    assert!(second.try_wait()?.is_none());
    assert!(
        first
            .observe(Err(io::Error::other("injected wait failure")))
            .is_err()
    );
    assert!(
        second
            .observe(Err(io::Error::other("injected wait failure")))
            .is_err()
    );
    drop(writer);
    drop(first);
    drop(second);
    assert!(closed.load(Ordering::Acquire));
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    assert_eq!(slots.available_permits(), 0);
    assert!(Arc::clone(&slots).try_acquire_owned().is_err());
    assert!(root.path().join("first").is_dir());
    assert!(root.path().join("second").is_dir());
    {
        let mut retained = table
            .0
            .lock()
            .map_err(|_| anyhow::anyhow!("test table poisoned"))?;
        assert_eq!(retained.len(), 2);
        for slot in retained.iter_mut() {
            let Slot::Retained {
                child,
                wait_failed,
                _resources: resources,
            } = slot
            else {
                anyhow::bail!("original child was not retained");
            };
            assert!(*wait_failed);
            assert!(
                child.try_wait()?.is_none(),
                "Drop signalled an unconfirmed wait identity"
            );
            let held = resources
                ._writer
                .as_ref()
                .ok_or_else(|| anyhow::anyhow!("writer lost"))?;
            assert!(Weak::ptr_eq(&Arc::downgrade(held), &original));
        }
    }
    assert!(
        MemoryProcessCustody::from_table(
            &table.0,
            &closed,
            resources(root.path(), "closed", None, None)?,
        )
        .is_err()
    );
    // Test-only cleanup uses the still-retained exact Child and obtains a real
    // wait result. Production never clears its failed-wait identity to retry.
    actual_reap_retained(&table)?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert_eq!(slots.available_permits(), 2);
    assert!(!root.path().join("first").exists());
    assert!(!root.path().join("second").exists());
    Ok(())
}

#[test]
fn poisoned_table_drop_keeps_unknown_owner_and_rejects_new_spawn() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let (writer, observer) = locked_writer(root.path())?;
    let original = Arc::downgrade(&writer);
    let mut custody = MemoryProcessCustody::from_table(
        &table.0,
        &closed,
        resources(root.path(), "running", Some(writer), None)?,
    )
    .map_err(anyhow::Error::msg)?;
    custody
        .spawn(&mut command("/bin/sleep", &["30"]))
        .map_err(anyhow::Error::msg)?;
    assert!(
        custody
            .observe(Err(io::Error::other("injected wait failure")))
            .is_err()
    );
    let poison = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
        let _guard = table
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        panic!("injected custody-table poison");
    }));
    assert!(poison.is_err());
    drop(custody);
    assert!(table.0.is_poisoned());
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    let another_owner = Arc::new(AtomicBool::new(false));
    assert!(
        MemoryProcessCustody::from_table(
            &table.0,
            &another_owner,
            resources(root.path(), "rejected", None, None)?,
        )
        .is_err()
    );
    assert!(another_owner.load(Ordering::Acquire));
    assert!(original.upgrade().is_some());
    actual_reap_retained(&table)?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    Ok(())
}

#[test]
fn known_nonzero_exit_releases_owner_without_becoming_success() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let (writer, observer) = locked_writer(root.path())?;
    let original = Arc::downgrade(&writer);
    let mut custody = MemoryProcessCustody::from_table(
        &table.0,
        &closed,
        resources(root.path(), "known", Some(writer), None)?,
    )
    .map_err(anyhow::Error::msg)?;
    custody
        .spawn(&mut command("/bin/sh", &["-c", "exit 7"]))
        .map_err(anyhow::Error::msg)?;
    let end = Instant::now() + Duration::from_secs(/*secs*/ 2);
    let status = loop {
        if let Some(status) = custody.try_wait()? {
            break status;
        }
        assert!(Instant::now() < end, "fixture child did not exit");
        std::thread::sleep(Duration::from_millis(/*millis*/ 5));
    };
    assert_eq!(status.code(), Some(7));
    assert!(!status.success());
    drop(custody);
    assert!(!closed.load(Ordering::Acquire));
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert!(!root.path().join("known").exists());
    assert!(
        table
            .0
            .lock()
            .map_err(|_| anyhow::anyhow!("test table poisoned"))?
            .iter()
            .all(|slot| matches!(slot, Slot::Vacant))
    );
    Ok(())
}

#[test]
fn successful_kill_and_wait_releases_only_after_actual_terminal_result() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let (writer, observer) = locked_writer(root.path())?;
    let original = Arc::downgrade(&writer);
    let mut custody = MemoryProcessCustody::from_table(
        &table.0,
        &closed,
        resources(root.path(), "cancelled", Some(writer), None)?,
    )
    .map_err(anyhow::Error::msg)?;
    custody
        .spawn(&mut command("/bin/sleep", &["30"]))
        .map_err(anyhow::Error::msg)?;
    assert!(custody.try_wait()?.is_none());
    assert!(observer.try_lock().is_err());
    let status = custody.terminate_and_wait()?;
    assert!(!status.success());
    assert_eq!(custody.try_wait()?, Some(status));
    drop(custody);
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert!(!root.path().join("cancelled").exists());
    Ok(())
}

#[test]
fn failed_spawn_releases_unentered_reservation_without_closing_owner() -> anyhow::Result<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let (writer, observer) = locked_writer(root.path())?;
    let original = Arc::downgrade(&writer);
    let mut custody = MemoryProcessCustody::from_table(
        &table.0,
        &closed,
        resources(root.path(), "unstarted", Some(writer), None)?,
    )
    .map_err(anyhow::Error::msg)?;
    assert!(
        custody
            .spawn(&mut Command::new(root.path().join("absent-executable")))
            .is_err()
    );
    drop(custody);
    assert!(!closed.load(Ordering::Acquire));
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert!(!root.path().join("unstarted").exists());
    Ok(())
}
