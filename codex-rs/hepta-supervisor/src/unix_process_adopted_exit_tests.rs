//! Native adopted-handle regression. The health handshake is covered by the
//! driver tests; these cases exercise the real kernel lifetime and poll path.

use std::fs::File;
use std::io;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::super::HealthProbe;
use super::ProcessRef;
use super::UnixManagedProcess;
use super::UnixProcessHandle;
use crate::ManagedProcess;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessState;

fn managed(reference: ProcessRef) -> UnixManagedProcess {
    let (sender, logs) = std::sync::mpsc::sync_channel(/*bound*/ 1);
    drop(sender);
    UnixManagedProcess {
        handle: UnixProcessHandle::Adopted(reference),
        reaped_exit: None,
        logs,
        health_probe: HealthProbe {
            ready: Arc::new(AtomicBool::new(/*v*/ true)),
            shutdown: Arc::new(AtomicBool::new(/*v*/ false)),
        },
        agent_control: None,
        drain_requested: false,
        next_drain_request_id: 1,
    }
}

struct AdoptedChild {
    child: Child,
    observer: File,
    process: UnixManagedProcess,
}

impl AdoptedChild {
    fn spawn(exit_code: i32) -> io::Result<Self> {
        let child = Command::new("/bin/sh")
            .args(["-c", "read marker; exit \"$1\"", "adopted-exit-fixture"])
            .arg(exit_code.to_string())
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()?;
        let reference = ProcessRef::open(child.id())?.ok_or_else(|| {
            io::Error::new(io::ErrorKind::NotFound, "child waits for explicit release")
        })?;
        // Keep a separate lifetime-bound descriptor so both the postcondition
        // and cleanup cannot select a later process with the same numeric PID.
        // SAFETY: valid child PID, flags zero, no caller-owned pointers.
        let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, child.id(), 0_u32) };
        if fd < 0 {
            return Err(io::Error::last_os_error());
        }
        let fd = i32::try_from(fd).map_err(io::Error::other)?;
        // SAFETY: the successful syscall transfers one newly owned descriptor.
        let observer = unsafe { File::from_raw_fd(fd) };
        Ok(Self {
            child,
            observer,
            process: managed(reference),
        })
    }

    fn release(&mut self) -> io::Result<()> {
        self.child
            .stdin
            .take()
            .ok_or_else(|| io::Error::other("release once"))?
            .write_all(b"exit\n")
    }

    fn waitable_status(&self) -> io::Result<Option<(i32, i32)>> {
        // SAFETY: siginfo_t is a C value and zero is a valid empty observation.
        let mut info: libc::siginfo_t = unsafe { std::mem::zeroed() };
        // SAFETY: owned pidfd and writable siginfo; WNOWAIT does not consume
        // the status, and WNOHANG does not block the test runner.
        let result = unsafe {
            libc::waitid(
                libc::P_PIDFD,
                self.observer.as_raw_fd() as libc::id_t,
                &mut info,
                libc::WEXITED | libc::WNOHANG | libc::WNOWAIT,
            )
        };
        if result < 0 {
            return Err(io::Error::last_os_error());
        }
        // SAFETY: waitid initialized the SIGCHLD union fields, or left zero.
        Ok(unsafe { (info.si_pid() != 0).then(|| (info.si_code, info.si_status())) })
    }

    fn observe_exit(&mut self) -> Result<ProcessExit, ProcessDriverError> {
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
        loop {
            match self.process.poll(/*max_logs*/ 4)?.state {
                ProcessState::Exited(exit) | ProcessState::ExitedPendingLogs(exit) => {
                    return Ok(exit);
                }
                ProcessState::Running { .. } => {}
            }
            assert!(
                Instant::now() < deadline,
                "child exit observation timed out"
            );
            std::thread::sleep(Duration::from_millis(/*millis*/ 1));
        }
    }

    fn assert_terminal(&mut self, expected: ProcessExit) -> Result<(), ProcessDriverError> {
        let observed = self.observe_exit()?;
        let waitable = self.waitable_status().map_err(|error| error.raw_os_error());
        // Check exact result and reaping together, even on the failing baseline.
        assert_eq!((observed, waitable), (expected, Err(Some(libc::ECHILD))));
        assert_eq!(self.observe_exit()?, expected);
        Ok(())
    }
}

impl Drop for AdoptedChild {
    fn drop(&mut self) {
        // SAFETY: cleanup uses the retained pidfd even when production already
        // reaped the child. There is deliberately no numeric-PID kill fallback.
        unsafe {
            libc::syscall(
                libc::SYS_pidfd_send_signal,
                self.observer.as_raw_fd(),
                libc::SIGKILL,
                std::ptr::null::<libc::siginfo_t>(),
                0_u32,
            );
        }
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
        loop {
            // SAFETY: owned pidfd, initialized writable output and nonblocking
            // wait; this reaps only this fixture if production did not do so.
            let mut info: libc::siginfo_t = unsafe { std::mem::zeroed() };
            let result = unsafe {
                libc::waitid(
                    libc::P_PIDFD,
                    self.observer.as_raw_fd() as libc::id_t,
                    &mut info,
                    libc::WEXITED | libc::WNOHANG,
                )
            };
            // SAFETY: initialized zero-or-SIGCHLD observation from waitid.
            if result < 0 || unsafe { info.si_pid() != 0 } || Instant::now() >= deadline {
                break;
            }
            std::thread::sleep(Duration::from_millis(/*millis*/ 1));
        }
    }
}

#[test]
fn adopted_child_poll_preserves_success_and_reaps() {
    let mut fixture = AdoptedChild::spawn(/*exit_code*/ 0).expect("spawn actual waitable child");
    assert!(matches!(
        fixture
            .process
            .poll(/*max_logs*/ 4)
            .expect("live child")
            .state,
        ProcessState::Running { .. }
    ));
    fixture.release().expect("release child from stdin barrier");
    fixture
        .assert_terminal(ProcessExit {
            success: true,
            code: Some(0),
        })
        .expect("poll adopted child");
}

#[test]
fn adopted_child_poll_preserves_failure_code_and_reaps() {
    let mut fixture = AdoptedChild::spawn(/*exit_code*/ 37).expect("spawn actual waitable child");
    fixture.release().expect("release child from stdin barrier");
    fixture
        .assert_terminal(ProcessExit {
            success: false,
            code: Some(37),
        })
        .expect("poll adopted child");
}

#[test]
fn adopted_child_poll_preserves_signal_exit_and_reaps() {
    let mut fixture = AdoptedChild::spawn(/*exit_code*/ 0).expect("spawn actual waitable child");
    fixture
        .process
        .kill()
        .expect("signal through stable reference");
    fixture
        .assert_terminal(ProcessExit {
            success: false,
            code: None,
        })
        .expect("poll adopted child");
}

#[test]
fn adopted_nonchild_poll_remains_live() {
    let reference = ProcessRef::open(std::process::id())
        .expect("reference for current non-child")
        .expect("test runner exists");
    let mut process = managed(reference);
    assert!(matches!(
        process
            .poll(/*max_logs*/ 4)
            .expect("ECHILD is not exit")
            .state,
        ProcessState::Running { .. }
    ));
}

#[test]
fn adopted_already_reaped_child_reports_unknown_without_reaping_another_child() {
    let mut fixture = AdoptedChild::spawn(/*exit_code*/ 0).expect("spawn actual waitable child");
    fixture.release().expect("release child from stdin barrier");
    assert!(
        fixture
            .child
            .wait()
            .expect("external owner reaps first")
            .success()
    );
    let mut unrelated =
        AdoptedChild::spawn(/*exit_code*/ 19).expect("spawn unrelated waitable child");
    fixture
        .assert_terminal(ProcessExit {
            success: false,
            code: None,
        })
        .expect("poll adopted child");
    assert_eq!(
        unrelated
            .waitable_status()
            .expect("observe unrelated child"),
        None
    );
    unrelated.release().expect("release unrelated child");
    // Keep the unrelated child cleanup lifetime-bound even on the old baseline.
}
