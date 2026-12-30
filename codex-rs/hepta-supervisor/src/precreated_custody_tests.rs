//! Actual pidfds exercise custody; injected errors are not claimed OS failures.

use super::*;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
const CHILD_MARKER: &str = "HEPTA_PRECREATED_CUSTODY_CHILD";

struct ChildGuard(Child, Option<OwnedFd>);

impl Drop for ChildGuard {
    fn drop(&mut self) {
        if let Some(fd) = &self.1 {
            // SAFETY: this is a duplicate of the fixture's original pidfd,
            // retained before handoff. Reaping cannot retarget its signal.
            let _ = unsafe {
                libc::syscall(
                    libc::SYS_pidfd_send_signal,
                    fd.as_raw_fd(),
                    libc::SIGKILL,
                    std::ptr::null::<libc::siginfo_t>(),
                    0,
                )
            };
        } else {
            // Only acquisition failure before handoff reaches this branch;
            // the fixture still owns its unreaped original Child.
            let _ = self.0.kill();
        }
        let _ = self.0.wait();
    }
}

fn actual_child() -> TestResult<(ChildGuard, OwnedFd)> {
    let mut child = ChildGuard(
        Command::new(std::env::current_exe()?)
            .args([
                "--exact",
                "unix::precreated::custody::tests::custody_child",
                "--nocapture",
            ])
            .env(CHILD_MARKER, "1")
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?,
        None,
    );
    let pid =
        rustix::process::Pid::from_raw(child.0.id() as i32).ok_or("actual child pid is invalid")?;
    let fd = rustix::process::pidfd_open(pid, rustix::process::PidfdFlags::empty())?;
    child.1 = Some(fd.try_clone()?);
    Ok((child, fd))
}

fn private_table() -> &'static Mutex<Vec<Slot>> {
    // Each test owns its table; a deliberately unknown owner remains retained
    // until this isolated test process exits, rather than poisoning admission
    // or releasing another test's actual descriptor.
    Box::leak(Box::new(Mutex::new(Vec::new())))
}

#[test]
fn custody_child() {
    if std::env::var_os(CHILD_MARKER).is_some() {
        std::thread::park_timeout(Duration::from_secs(10));
    }
}

#[test]
fn only_observed_exit_releases_the_original_precreated_pidfd() -> TestResult {
    let (child, fd) = actual_child()?;
    let pid = child.0.id();
    let table = private_table();
    let mut pin = PinnedChild::from_table(table, fd, pid)?;
    pin.signal(libc::SIGKILL)?;
    let deadline = Instant::now() + Duration::from_secs(3);
    let exit = loop {
        if let Some(exit) = pin.poll()? {
            break exit;
        }
        if Instant::now() >= deadline {
            return Err("the original child exit was not observed".into());
        }
        std::thread::sleep(Duration::from_millis(2));
    };
    assert!(!exit.success);
    assert_eq!(exit.code, None);
    assert_eq!(pin.poll()?, Some(exit));
    drop(pin);
    let slots = table.lock().map_err(|_| "unexpected custody poison")?;
    assert!(matches!(slots.as_slice(), [Slot::Vacant]));
    Ok(())
}

#[test]
fn wait_failure_keeps_the_exact_pidfd_and_never_repolls_or_signals() -> TestResult {
    let (mut child, fd) = actual_child()?;
    let raw = fd.as_raw_fd();
    let pid = child.0.id();
    let table = private_table();
    let mut pin = PinnedChild::from_table(table, fd, pid)?;
    assert!(child.0.try_wait()?.is_none());
    let error = pin
        .observe(Err(ProcessDriverError::new("injected wait failure")))
        .err()
        .ok_or("injected wait failure was not retained")?;
    assert!(!error.process_creation_was_not_attempted());
    assert!(pin.poll().is_err());
    assert!(pin.signal(libc::SIGKILL).is_err());
    assert!(child.0.try_wait()?.is_none());
    drop(pin);
    let slots = table.lock().map_err(|_| "unexpected custody poison")?;
    let [
        Slot::Retained {
            fd,
            pid: retained_pid,
            wait_failed,
        },
    ] = slots.as_slice()
    else {
        return Err("unknown original child was not retained".into());
    };
    assert_eq!(fd.as_raw_fd(), raw);
    assert_eq!(*retained_pid, pid);
    assert!(*wait_failed);
    assert!(child.0.try_wait()?.is_none());
    Ok(())
}

#[test]
fn poisoned_custody_preserves_the_reserved_original_pidfd_and_rejects_new_admission() -> TestResult
{
    let (mut child, fd) = actual_child()?;
    let raw = fd.as_raw_fd();
    let pid = child.0.id();
    let table = private_table();
    let pin = PinnedChild::from_table(table, fd, pid)?;
    assert!(
        std::panic::catch_unwind(|| {
            let Ok(_guard) = table.lock() else {
                panic!("unexpected pre-existing custody poison");
            };
            panic!("injected custody poison while holding its original reservation");
        })
        .is_err()
    );
    drop(pin);
    assert!(table.is_poisoned());
    let slots = table
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let [
        Slot::Retained {
            fd,
            pid: retained_pid,
            wait_failed,
        },
    ] = slots.as_slice()
    else {
        return Err("poison discarded the original child's reserved slot".into());
    };
    assert_eq!(fd.as_raw_fd(), raw);
    assert_eq!(*retained_pid, pid);
    assert!(!*wait_failed);
    let another_descriptor = fd.try_clone()?;
    drop(slots);
    assert!(PinnedChild::from_table(table, another_descriptor, pid).is_err());
    assert!(table.is_poisoned());
    assert!(child.0.try_wait()?.is_none());
    Ok(())
}
