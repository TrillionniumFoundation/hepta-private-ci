//! Actual Child/File ownership with injected observation/reaper failures.
//! This does not claim that the kernel produced an actual wait fault.

use super::*;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

struct Resources {
    directory: tempfile::TempDir,
    writer: Arc<File>,
}

struct TestTable<const N: usize>(&'static ChildCustodyTable<Resources, N>);

impl<const N: usize> TestTable<N> {
    fn new() -> Self {
        Self(Box::leak(Box::new(ChildCustodyTable::new())))
    }

    fn reap_for_test(&self) -> io::Result<()> {
        for index in 0..N {
            let retained = self
                .0
                .slots
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)[index]
                .clone();
            let Some(retained) = retained else {
                continue;
            };
            {
                let mut state = retained
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                if let Some(child) = state.child.as_mut() {
                    // Only test teardown bypasses the injected result. The
                    // exact original Child must still yield a real status.
                    let _ = child.kill();
                    state.terminal = Some(child.wait()?);
                }
            }
            ChildCustody::<Resources, N>::release_observed(self.0, index, &retained);
        }
        Ok(())
    }
}

impl<const N: usize> Drop for TestTable<N> {
    fn drop(&mut self) {
        // A genuine teardown wait error still leaves the static slot populated.
        let _ = self.reap_for_test();
    }
}

fn resources(root: &std::path::Path) -> TestResult<(Resources, File)> {
    let directory = tempfile::tempdir_in(root)?;
    let path = directory.path().join("writer.lock");
    let writer = OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(&path)?;
    writer.lock()?;
    let observer = OpenOptions::new().read(true).write(true).open(path)?;
    Ok((
        Resources {
            directory,
            writer: Arc::new(writer),
        },
        observer,
    ))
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

fn no_signal_after_unknown(_: &mut Child) -> io::Result<()> {
    panic!("a failed wait must not authorize another signal to the old PID");
}

fn inject_wait_failure<const N: usize>(custody: &mut ChildCustody<Resources, N>) {
    let mut state = custody
        .state
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert!(
        ChildCustody::<Resources, N>::record_observation(
            &mut state,
            Err(io::Error::other("injected wait result")),
        )
        .is_err()
    );
}

#[test]
fn unknown_wait_retains_same_child_file_and_directory_without_resignal() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let directory = resources.directory.path().to_path_buf();
    let mut custody = ChildCustody::reserve(table.0, resources, no_signal_after_unknown)?;
    custody.spawn(&mut command("/bin/sleep", &["30"]))?;
    let pid = custody.id()?;
    assert!(custody.try_wait()?.is_none());
    inject_wait_failure(&mut custody);
    assert!(custody.try_wait().is_err());
    drop(custody);
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    assert!(directory.is_dir());
    {
        let slots = table.0.slots.lock().map_err(|_| "table poisoned")?;
        let retained = slots[0].as_ref().ok_or("original slot missing")?;
        let mut state = retained.lock().map_err(|_| "child state poisoned")?;
        assert!(state.wait_unknown);
        assert!(Arc::ptr_eq(
            &state._resources.writer,
            &original.upgrade().ok_or("writer lost")?
        ));
        let child = state.child.as_mut().ok_or("original child missing")?;
        assert_eq!(child.id(), pid);
        assert!(
            child.try_wait()?.is_none(),
            "Drop signalled an unknown child"
        );
    }
    table.reap_for_test()?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert!(!directory.exists());
    Ok(())
}

#[test]
fn full_retained_table_refuses_another_admission_without_losing_existing_owner() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (first, observer) = resources(root.path())?;
    let original = Arc::downgrade(&first.writer);
    let mut custody = ChildCustody::reserve(table.0, first, no_signal_after_unknown)?;
    custody.spawn(&mut command("/bin/sleep", &["30"]))?;
    inject_wait_failure(&mut custody);
    drop(custody);
    let (second, other_observer) = resources(root.path())?;
    let other = Arc::downgrade(&second.writer);
    assert!(ChildCustody::reserve(table.0, second, Child::kill).is_err());
    assert!(other.upgrade().is_none());
    other_observer.try_lock()?;
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    table.reap_for_test()?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    Ok(())
}

#[test]
fn poisoned_table_and_child_state_do_not_drop_a_running_owner() -> TestResult<()> {
    for poison_child in [false, true] {
        let root = tempfile::tempdir()?;
        let table = TestTable::<1>::new();
        let (owned_resources, observer) = resources(root.path())?;
        let original = Arc::downgrade(&owned_resources.writer);
        let mut custody = ChildCustody::reserve(table.0, owned_resources, no_signal_after_unknown)?;
        custody.spawn(&mut command("/bin/sleep", &["30"]))?;
        inject_wait_failure(&mut custody);
        let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            if poison_child {
                let _guard = custody
                    .state
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                panic!("injected per-child poison");
            } else {
                let _guard = table
                    .0
                    .slots
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                panic!("injected table poison");
            }
        }));
        assert!(result.is_err());
        drop(custody);
        assert!(original.upgrade().is_some());
        assert!(observer.try_lock().is_err());
        let (rejected, _) = resources(root.path())?;
        assert!(ChildCustody::reserve(table.0, rejected, Child::kill).is_err());
        table.reap_for_test()?;
        assert!(original.upgrade().is_none());
        observer.try_lock()?;
    }
    Ok(())
}

#[test]
fn real_nonzero_exit_releases_only_after_the_original_wait_observation() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let mut custody = ChildCustody::reserve(table.0, resources, Child::kill)?;
    custody.spawn(&mut command("/bin/sh", &["-c", "exit 7"]))?;
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 2);
    let status = loop {
        if let Some(status) = custody.try_wait()? {
            break status;
        }
        assert!(Instant::now() < deadline, "fixture child did not exit");
        std::thread::sleep(Duration::from_millis(/*millis*/ 5));
    };
    assert_eq!(status.code(), Some(7));
    assert!(!status.success());
    assert!(observer.try_lock().is_err());
    drop(custody);
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert!(
        table
            .0
            .slots
            .lock()
            .map_err(|_| "table poisoned")?
            .iter()
            .all(Option::is_none)
    );
    Ok(())
}

#[test]
fn failed_reaper_creation_keeps_child_and_file_after_cleanup_signal() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let mut custody = ChildCustody::reserve(table.0, resources, Child::kill)?;
    custody.spawn(&mut command("/bin/sleep", &["30"]))?;
    assert!(custody.try_wait()?.is_none());
    custody.finish_with_reaper(|_, _, _| Err(io::Error::other("injected reaper spawn failure")));
    drop(custody);
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    {
        let slots = table.0.slots.lock().map_err(|_| "table poisoned")?;
        let state = slots[0]
            .as_ref()
            .ok_or("retained slot missing")?
            .lock()
            .map_err(|_| "child poisoned")?;
        assert!(state.wait_unknown);
        assert!(state.terminal.is_none());
    }
    table.reap_for_test()?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    Ok(())
}

#[test]
fn drop_cleanup_reaps_original_child_before_releasing_file() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let mut custody = ChildCustody::reserve(table.0, resources, Child::kill)?;
    custody.spawn(&mut command("/bin/sleep", &["30"]))?;
    assert!(custody.try_wait()?.is_none());
    assert!(observer.try_lock().is_err());
    drop(custody);
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 2);
    // Weak::upgrade may observe the final strong count drop just before File's
    // destructor has released the kernel lock. Wait for that actual release.
    while observer.try_lock().is_err() {
        assert!(
            Instant::now() < deadline,
            "original child reaper did not finish"
        );
        std::thread::sleep(Duration::from_millis(/*millis*/ 5));
    }
    assert!(original.upgrade().is_none());
    assert!(
        table
            .0
            .slots
            .lock()
            .map_err(|_| "table poisoned")?
            .iter()
            .all(Option::is_none)
    );
    Ok(())
}

#[test]
fn spawn_failure_releases_unentered_owner_without_creating_a_child() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let mut custody = ChildCustody::reserve(table.0, resources, Child::kill)?;
    assert!(
        custody
            .spawn(&mut Command::new(root.path().join("absent-executable")))
            .is_err()
    );
    assert!(custody.id().is_err());
    drop(custody);
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    assert!(
        table
            .0
            .slots
            .lock()
            .map_err(|_| "table poisoned")?
            .iter()
            .all(Option::is_none)
    );
    Ok(())
}

#[test]
fn cleanup_signal_failure_is_not_retried_by_drop() -> TestResult<()> {
    static CALLS: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    fn refused(_: &mut Child) -> io::Result<()> {
        CALLS.fetch_add(/*val*/ 1, std::sync::atomic::Ordering::SeqCst);
        Err(io::Error::other("injected signal refusal"))
    }
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let mut custody = ChildCustody::reserve(table.0, resources, refused)?;
    custody.spawn(&mut command("/bin/sleep", &["30"]))?;
    assert!(custody.terminate_and_wait().is_err());
    drop(custody);
    assert_eq!(CALLS.load(std::sync::atomic::Ordering::SeqCst), 1);
    assert!(original.upgrade().is_some());
    assert!(observer.try_lock().is_err());
    table.reap_for_test()?;
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    Ok(())
}

#[test]
fn successful_cleanup_returns_actual_status_and_releases_the_original_owner() -> TestResult<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable::<1>::new();
    let (resources, observer) = resources(root.path())?;
    let original = Arc::downgrade(&resources.writer);
    let mut custody = ChildCustody::reserve(table.0, resources, Child::kill)?;
    custody.spawn(&mut command("/bin/sleep", &["30"]))?;
    assert!(observer.try_lock().is_err());
    let status = custody.terminate_and_wait()?;
    assert!(!status.success());
    assert_eq!(custody.try_wait()?, Some(status));
    drop(custody);
    assert!(original.upgrade().is_none());
    observer.try_lock()?;
    Ok(())
}
