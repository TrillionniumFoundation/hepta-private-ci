//! Actual Child/File ownership at the retained-slot boundary. Injected failures
//! exercise custody only; they do not claim an OS wait or kill failed natively.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::io::BufRead;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::ChildStdin;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::custody::ChildCustody;
use super::custody::ChildCustodyTable;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
const WATCHDOG: Duration = Duration::from_secs(/*secs*/ 5);
static NEXT: AtomicU64 = AtomicU64::new(0);

struct Directory(PathBuf);

impl Directory {
    fn new() -> io::Result<Self> {
        let id = NEXT.fetch_add(1, Ordering::Relaxed);
        let path =
            std::env::temp_dir().join(format!("hepta-v13-custody-{}-{id}", std::process::id()));
        fs::create_dir(&path)?;
        Ok(Self(path))
    }
}

impl Drop for Directory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn locked_file(path: &Path) -> TestResult<Arc<File>> {
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(path)?;
    file.try_lock()
        .map_err(|error| io::Error::other(error.to_string()))?;
    Ok(Arc::new(file))
}

fn is_locked(path: &Path) -> io::Result<bool> {
    let file = OpenOptions::new().read(true).write(true).open(path)?;
    match file.try_lock() {
        Err(TryLockError::WouldBlock) => Ok(true),
        Err(TryLockError::Error(error)) => Err(error),
        Ok(()) => {
            file.unlock()?;
            Ok(false)
        }
    }
}

struct Pipes {
    input: ChildStdin,
    lines: mpsc::Receiver<io::Result<String>>,
    output: thread::JoinHandle<()>,
}

fn start(
    table: &'static ChildCustodyTable<1>,
    owner: Arc<dyn Send + Sync>,
) -> TestResult<(ChildCustody<1>, Pipes)> {
    let mut child = ChildCustody::reserve(table, owner)?;
    let mut command = Command::new("/usr/bin/python3");
    command.args(["-I", "-B", "-c", "import sys\nprint('ready', flush=True)\nfor line in sys.stdin:\n print(line.rstrip('\\n'), flush=True)\n"])
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    child.spawn(&mut command)?;
    let (input, output, errors) = child.take_pipes()?;
    drop(errors);
    let (send, lines) = mpsc::channel();
    let output = thread::Builder::new().spawn(move || {
        for line in io::BufReader::new(output).lines() {
            if send.send(line).is_err() {
                break;
            }
        }
    })?;
    assert_eq!(lines.recv_timeout(WATCHDOG)??, "ready");
    Ok((
        child,
        Pipes {
            input,
            lines,
            output,
        },
    ))
}

fn prove_original_child_alive(pipes: &mut Pipes) -> TestResult {
    pipes.input.write_all(b"same-child\n")?;
    pipes.input.flush()?;
    assert_eq!(pipes.lines.recv_timeout(WATCHDOG)??, "same-child");
    Ok(())
}

fn reap_fixture(table: &'static ChildCustodyTable<1>, pipes: Pipes) -> TestResult {
    drop(pipes.input);
    let (send, result) = mpsc::sync_channel(/*bound*/ 1);
    let reaper = thread::Builder::new().spawn(move || {
        let _ = send.send(table.reap_fixture_for_test());
    })?;
    result.recv_timeout(WATCHDOG)??;
    reaper
        .join()
        .map_err(|_| io::Error::other("fixture reaper panicked"))?;
    pipes
        .output
        .join()
        .map_err(|_| io::Error::other("fixture pipe reader panicked"))?;
    Ok(())
}

#[test]
fn observed_exit_releases_the_original_child_and_file_slot() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.0.join("writer");
    let file = locked_file(&path)?;
    let weak = Arc::downgrade(&file);
    let table = Box::leak(Box::new(ChildCustodyTable::<1>::new()));
    let (mut child, pipes) = start(table, file)?;
    assert!(is_locked(&path)?);
    drop(pipes.input);
    let until = Instant::now() + WATCHDOG;
    let status = loop {
        if let Some(status) = child.try_wait()? {
            break status;
        }
        assert!(Instant::now() < until, "original child did not exit");
        thread::park_timeout(Duration::from_millis(/*millis*/ 2));
    };
    assert!(status.success());
    assert!(weak.upgrade().is_some());
    drop(child);
    pipes
        .output
        .join()
        .map_err(|_| io::Error::other("fixture pipe reader panicked"))?;
    assert!(weak.upgrade().is_none());
    assert!(!is_locked(&path)?);
    drop(ChildCustody::reserve(table, Arc::new(()))?);
    Ok(())
}

#[test]
fn failed_wait_drop_capacity_and_table_poison_preserve_the_original_owner() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.0.join("writer");
    let file = locked_file(&path)?;
    let weak = Arc::downgrade(&file);
    let table = Box::leak(Box::new(ChildCustodyTable::<1>::new()));
    let (mut child, mut pipes) = start(table, file)?;
    assert!(ChildCustody::reserve(table, Arc::new(())).is_err());
    assert!(child.record_wait_failure_for_test().is_err());
    assert!(child.try_wait().is_err());
    assert!(child.request_stop().is_err());
    drop(child);
    assert!(weak.upgrade().is_some());
    assert!(is_locked(&path)?);
    prove_original_child_alive(&mut pipes)?;
    assert!(ChildCustody::reserve(table, Arc::new(())).is_err());
    table.poison_table_for_test();
    assert!(ChildCustody::reserve(table, Arc::new(())).is_err());
    assert!(weak.upgrade().is_some());
    assert!(is_locked(&path)?);
    reap_fixture(table, pipes)?;
    assert!(weak.upgrade().is_none());
    assert!(!is_locked(&path)?);
    Ok(())
}

#[test]
fn poisoned_child_state_does_not_signal_or_drop_its_owner() -> TestResult {
    let directory = Directory::new()?;
    let path = directory.0.join("writer");
    let file = locked_file(&path)?;
    let weak = Arc::downgrade(&file);
    let table = Box::leak(Box::new(ChildCustodyTable::<1>::new()));
    let (child, mut pipes) = start(table, file)?;
    child.poison_state_for_test();
    drop(child);
    assert!(is_locked(&path)?);
    assert!(ChildCustody::reserve(table, Arc::new(())).is_err());
    prove_original_child_alive(&mut pipes)?;
    reap_fixture(table, pipes)?;
    assert!(weak.upgrade().is_none());
    assert!(!is_locked(&path)?);
    Ok(())
}

#[test]
fn failed_kill_or_reaper_creation_cannot_release_the_same_file() -> TestResult {
    for failed_kill in [true, false] {
        let directory = Directory::new()?;
        let path = directory.0.join("writer");
        let file = locked_file(&path)?;
        let weak = Arc::downgrade(&file);
        let table = Box::leak(Box::new(ChildCustodyTable::<1>::new()));
        let (mut child, mut pipes) = start(table, file)?;
        if failed_kill {
            assert!(child.stop_failure_for_test().is_err());
        } else {
            child.reaper_failure_for_test();
        }
        assert!(child.try_wait().is_err());
        assert!(child.request_stop().is_err());
        drop(child);
        assert!(weak.upgrade().is_some());
        assert!(is_locked(&path)?);
        if failed_kill {
            prove_original_child_alive(&mut pipes)?;
        }
        reap_fixture(table, pipes)?;
        assert!(weak.upgrade().is_none());
        assert!(!is_locked(&path)?);
    }
    Ok(())
}
