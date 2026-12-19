//! Real owned Child and exchange File lifetimes with an injected wait result.
//! No kernel wait fault or provider effect is manufactured by these fixtures.

use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::process::Stdio;

use super::*;

struct TestTable(Mutex<Vec<Slot>>);

impl Drop for TestTable {
    fn drop(&mut self) {
        let slots = self
            .0
            .get_mut()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        for slot in slots.drain(..) {
            let _ = reap_fixture_slot(slot);
        }
    }
}

fn reap_fixture_slot(mut slot: Slot) -> io::Result<()> {
    // The test injects the wait result into custody, not into the OS. Teardown
    // may inspect this exact fixture Child; a real teardown error still must
    // not drop its exchange files or trigger another cancellation attempt.
    let result = if let Slot::Retained { child, .. } = &mut slot {
        match child.try_wait() {
            Ok(Some(_)) => Ok(()),
            Ok(None) => child.kill().and_then(|()| child.wait().map(|_| ())),
            Err(error) => Err(error),
        }
    } else {
        Ok(())
    };
    if result.is_err() {
        std::mem::forget(slot);
    }
    result
}

fn command() -> Command {
    let mut command = Command::new("/bin/sleep");
    command
        .arg("30")
        .env_clear()
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    command
}

fn resources(root: &Path) -> io::Result<(ExchangeFiles, File, (u64, u64))> {
    let files = ExchangeFiles::create(root)?;
    let output = files
        .output
        .as_ref()
        .ok_or_else(|| io::Error::other("output file"))?;
    output.lock()?;
    let metadata = output.metadata()?;
    let observer = OpenOptions::new()
        .read(true)
        .write(true)
        .open(&files.output_path)?;
    Ok((files, observer, (metadata.dev(), metadata.ino())))
}

fn reap_fixture(table: &TestTable) -> io::Result<()> {
    let retained = {
        let mut slots = table
            .0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        std::mem::take(&mut *slots)
    };
    let mut failure = None;
    for slot in retained {
        if let Err(error) = reap_fixture_slot(slot) {
            failure.get_or_insert(error);
        }
    }
    if let Some(error) = failure {
        return Err(error);
    }
    Ok(())
}

#[test]
fn failed_wait_retains_same_exchange_files_and_never_resignals_the_rpc() -> io::Result<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let (files, observer, identity) = resources(root.path())?;
    let input = files.input_path.clone();
    let output = files.output_path.clone();
    let mut custody =
        HcsnRpcCustody::from_table(&table.0, &closed, files).map_err(io::Error::other)?;
    custody.spawn(&mut command()).map_err(io::Error::other)?;
    assert!(custody.try_wait()?.is_none());
    assert!(
        custody
            .observe(Err(io::Error::other("injected wait failure")))
            .is_err()
    );
    assert!(custody.try_wait().is_err());
    assert!(custody.terminate_and_wait().is_err());
    drop(custody);
    assert!(closed.load(Ordering::Acquire));
    assert!(input.is_file() && output.is_file());
    assert!(observer.try_lock().is_err());
    {
        let mut slots = table
            .0
            .lock()
            .map_err(|_| io::Error::other("custody lock"))?;
        assert_eq!(slots.len(), 1);
        let Slot::Retained {
            child,
            wait_failed,
            _resources: retained,
        } = &mut slots[0]
        else {
            return Err(io::Error::other("original RPC resources were not retained"));
        };
        assert!(*wait_failed);
        assert!(
            child.try_wait()?.is_none(),
            "cleanup must not signal after the unknown wait"
        );
        let held = retained
            .output
            .as_ref()
            .ok_or_else(|| io::Error::other("retained output"))?
            .metadata()?;
        assert_eq!((held.dev(), held.ino()), identity);
        assert_eq!(
            (&retained.input_path, &retained.output_path),
            (&input, &output)
        );
    }
    assert!(
        HcsnRpcCustody::from_table(&table.0, &closed, ExchangeFiles::create(root.path())?).is_err()
    );
    reap_fixture(&table)?;
    assert!(!input.exists() && !output.exists());
    observer
        .try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(())
}

#[test]
fn poisoned_table_keeps_reserved_unknown_rpc_and_rejects_new_admission() -> io::Result<()> {
    let root = tempfile::tempdir()?;
    let table = TestTable(Mutex::new(Vec::new()));
    let closed = Arc::new(AtomicBool::new(false));
    let (files, observer, _) = resources(root.path())?;
    let input = files.input_path.clone();
    let output = files.output_path.clone();
    let mut custody =
        HcsnRpcCustody::from_table(&table.0, &closed, files).map_err(io::Error::other)?;
    custody.spawn(&mut command()).map_err(io::Error::other)?;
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
        panic!("injected table poison");
    }));
    assert!(poison.is_err());
    drop(custody);
    assert!(table.0.is_poisoned());
    assert!(input.is_file() && output.is_file());
    assert!(observer.try_lock().is_err());
    let other = Arc::new(AtomicBool::new(false));
    assert!(
        HcsnRpcCustody::from_table(&table.0, &other, ExchangeFiles::create(root.path())?).is_err()
    );
    assert!(other.load(Ordering::Acquire));
    assert!(input.is_file() && output.is_file());
    reap_fixture(&table)?;
    assert!(table.0.is_poisoned());
    assert!(!input.exists() && !output.exists());
    observer
        .try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(())
}
