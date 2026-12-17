//! Actual self-reentry children; no model, Root role or application effect.
use super::*;
use pretty_assertions::assert_eq;
use std::io::Read;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::unix::process::CommandExt;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

const CHILD_ENV: &str = "HEPTA_PREVIOUS_RECOVERY_CUSTODY_CHILD";
const CHILD_ID: &str = "recovery_process_custody::tests::held_child_fixture";
const READY: &[u8] = b"PREVIOUS_RECOVERY_CUSTODY_READY\n";

#[test]
#[ignore = "self-reentry fixture; parent supplies the exact isolated mode"]
fn held_child_fixture() -> io::Result<()> {
    let mode = std::env::var(CHILD_ENV)
        .map_err(|_| io::Error::other("missing explicit custody fixture mode"))?;
    assert_eq!(mode, "hold");
    std::io::stdout().write_all(READY)?;
    std::io::stdout().flush()?;
    loop {
        std::thread::park();
    }
}

fn spawn_held_child<'a>(
    table: &'a Mutex<Vec<Slot>>,
    closed: &Arc<AtomicBool>,
) -> io::Result<RecoveryProcess<'a>> {
    assert!(std::env::var_os(CHILD_ENV).is_none());
    let mut custody = RecoveryProcess::from_table(table, closed)?;
    let mut command = Command::new(std::env::current_exe()?);
    command
        .args(["--exact", CHILD_ID, "--ignored", "--nocapture"])
        .env(CHILD_ENV, "hold")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit());
    // SAFETY: getpid has no pointer inputs or side effects.
    let parent_pid = unsafe { libc::getpid() };
    // SAFETY: the post-fork closure calls only async-signal-safe Linux syscalls.
    unsafe {
        command.pre_exec(move || {
            if libc::prctl(libc::PR_SET_PDEATHSIG, libc::SIGKILL) != 0 {
                return Err(io::Error::last_os_error());
            }
            if libc::getppid() != parent_pid {
                return Err(io::Error::from_raw_os_error(libc::ESRCH));
            }
            Ok(())
        });
    }
    custody.spawn(&mut command)?;
    let mut pipe = custody.take_stdout()?;
    let fd = pipe.as_raw_fd();
    // SAFETY: the retained pipe owns fd; the calls only update its status flags.
    let flags = unsafe { libc::fcntl(fd, libc::F_GETFL) };
    if flags < 0 || unsafe { libc::fcntl(fd, libc::F_SETFL, flags | libc::O_NONBLOCK) } < 0 {
        return Err(io::Error::last_os_error());
    }
    let end = Instant::now() + Duration::from_secs(2);
    let mut observed = Vec::new();
    loop {
        if Instant::now() >= end {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                "custody fixture readiness",
            ));
        }
        if custody.try_wait()?.is_some() {
            return Err(io::Error::other("custody fixture exited before readiness"));
        }
        let mut bytes = [0_u8; 256];
        match pipe.read(&mut bytes) {
            Ok(0) => {
                return Err(io::Error::new(
                    io::ErrorKind::UnexpectedEof,
                    "fixture stdout",
                ));
            }
            Ok(size) => {
                observed.extend_from_slice(&bytes[..size]);
                if observed.windows(READY.len()).any(|part| part == READY) {
                    return Ok(custody);
                }
                if observed.len() > 4096 {
                    return Err(io::Error::other("custody fixture output bound"));
                }
            }
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                ) => {}
            Err(error) => return Err(error),
        }
        std::thread::sleep(Duration::from_millis(5));
    }
}

#[test]
fn dropping_running_helper_closes_channel_and_retains_owned_child_until_reaped() -> io::Result<()> {
    let table = Mutex::new(Vec::new());
    let closed = Arc::new(AtomicBool::new(false));
    let custody = spawn_held_child(&table, &closed)?;
    drop(custody);
    assert!(closed.load(Ordering::Acquire));
    assert!(RecoveryProcess::from_table(&table, &closed).is_err());
    {
        let slots = table.lock().unwrap();
        assert!(matches!(
            slots.as_slice(),
            [Slot::Retained {
                wait_failed: false,
                ..
            }]
        ));
    }
    // A distinct reservation only performs nonblocking reaping. It cannot
    // reopen the closed original channel or replace its child before reaping.
    let end = Instant::now() + Duration::from_secs(2);
    loop {
        let independent = Arc::new(AtomicBool::new(false));
        drop(RecoveryProcess::from_table(&table, &independent)?);
        if table
            .lock()
            .unwrap()
            .iter()
            .all(|slot| matches!(slot, Slot::Vacant))
        {
            break;
        }
        assert!(
            Instant::now() < end,
            "terminated child must become waitable"
        );
        std::thread::sleep(Duration::from_millis(5));
    }
    assert!(closed.load(Ordering::Acquire));
    Ok(())
}

#[test]
fn confirmed_reap_releases_slot_without_fencing_a_restartable_channel() -> io::Result<()> {
    let table = Mutex::new(Vec::new());
    let closed = Arc::new(AtomicBool::new(false));
    let mut custody = spawn_held_child(&table, &closed)?;
    custody.terminate_and_reap_for_test(Duration::from_secs(2))?;
    drop(custody);
    assert!(!closed.load(Ordering::Acquire));
    assert!(
        table
            .lock()
            .unwrap()
            .iter()
            .all(|slot| matches!(slot, Slot::Vacant))
    );
    drop(RecoveryProcess::from_table(&table, &closed)?);
    assert!(!closed.load(Ordering::Acquire));
    Ok(())
}

#[test]
fn reservations_fail_closed_at_the_fixed_custody_limit_before_spawn() -> io::Result<()> {
    let table = Mutex::new(Vec::new());
    let closed = Arc::new(AtomicBool::new(false));
    let mut reservations = Vec::new();
    for _ in 0..MAX_RETAINED_HELPERS {
        reservations.push(RecoveryProcess::from_table(&table, &closed)?);
    }
    assert!(RecoveryProcess::from_table(&table, &closed).is_err());
    assert_eq!(table.lock().unwrap().len(), MAX_RETAINED_HELPERS);
    assert!(reservations.iter().all(|entry| entry.child.is_none()));
    drop(reservations);
    drop(RecoveryProcess::from_table(&table, &closed)?);
    assert!(!closed.load(Ordering::Acquire));
    Ok(())
}
