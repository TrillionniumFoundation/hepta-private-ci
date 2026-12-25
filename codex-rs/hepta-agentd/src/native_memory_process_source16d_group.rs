//! Group cleanup while the original child is still held and waitable.
//!
//! WNOWAIT observes exit without releasing the leader's PID. Group signals
//! precede every reap; an uncertain wait identity permanently disables signals.

use std::path::Path;
use std::process::Command;
use std::process::ExitStatus;

use super::super::custody::Cleanup;
use super::super::custody::ProcessCustody;

pub(super) struct GroupCustody {
    pub(super) inner: ProcessCustody<'static>,
    armed: bool,
    pub(super) attempted: bool,
    pub(super) error: Option<String>,
    cancellation: tokio_util::sync::CancellationToken,
}

impl GroupCustody {
    pub(super) fn reserve(
        cancellation: &tokio_util::sync::CancellationToken,
        directory: &Path,
    ) -> Result<Self, String> {
        Ok(Self {
            inner: ProcessCustody::reserve_private(cancellation, directory)?,
            armed: false,
            attempted: false,
            error: None,
            cancellation: cancellation.clone(),
        })
    }

    pub(super) fn spawn(&mut self, command: &mut Command) -> Result<u32, String> {
        let pid = self.inner.spawn(command)?;
        self.armed = true;
        Ok(pid)
    }

    fn observe_without_reap(&self) -> std::io::Result<bool> {
        let child = self
            .inner
            .child
            .as_ref()
            .ok_or_else(|| std::io::Error::other("owned worker handle absent"))?;
        let pid = child.id();
        if pid <= 1 || pid > i32::MAX as u32 {
            return Err(std::io::Error::other(
                "owned worker process identity is invalid",
            ));
        }
        // SAFETY: zero is valid initialization for siginfo_t. waitid writes only
        // into this local value. P_PID names this retained Child, and WNOWAIT
        // leaves its terminal state and process identity available to this owner.
        let mut info: libc::siginfo_t = unsafe { std::mem::zeroed() };
        let result = unsafe {
            libc::waitid(
                libc::P_PID,
                pid as libc::id_t,
                &mut info,
                libc::WEXITED | libc::WNOHANG | libc::WNOWAIT,
            )
        };
        if result != 0 {
            return Err(std::io::Error::last_os_error());
        }
        // SAFETY: a successful WEXITED waitid initializes the child-event
        // variant; the zeroed si_pid also covers the WNOHANG no-event result.
        let observed = unsafe { info.si_pid() };
        if observed != 0 && observed != pid as libc::pid_t {
            return Err(std::io::Error::other(
                "wait observed another child identity",
            ));
        }
        Ok(observed != 0)
    }

    fn lose_wait_identity(&mut self, error: std::io::Error) -> String {
        self.inner.wait_failed = true;
        self.armed = false;
        self.cancellation.cancel();
        let message = format!("worker group wait identity is unconfirmed: {error}");
        self.error.get_or_insert_with(|| message.clone());
        message
    }

    pub(super) fn stop_group(&mut self) -> Result<(), String> {
        if !self.armed {
            return match &self.error {
                Some(error) => Err(error.clone()),
                None => Ok(()),
            };
        }
        if self.inner.wait_failed {
            return Err(self.lose_wait_identity(std::io::Error::other(
                "the retained child already has an uncertain wait identity",
            )));
        }
        if let Err(error) = self.observe_without_reap() {
            return Err(self.lose_wait_identity(error));
        }
        let pid = self
            .inner
            .child
            .as_ref()
            .ok_or("owned worker handle absent")?
            .id() as libc::pid_t;
        // Disarm before the syscall. Even a failed cleanup attempt is never
        // retried against a number after direct-child custody may have reaped it.
        self.armed = false;
        self.attempted = true;
        // SAFETY: Command::process_group(0) created this owned leader's group.
        // A successful nonreaping wait above still identifies the same child;
        // this owner has not called any consuming wait. pid is checked > 1.
        if unsafe { libc::kill(-pid, libc::SIGKILL) } != 0 {
            let error = std::io::Error::last_os_error();
            if error.raw_os_error() != Some(libc::ESRCH) {
                let message = error.to_string();
                self.error = Some(message.clone());
                self.cancellation.cancel();
                return Err(message);
            }
        }
        Ok(())
    }

    pub(super) fn poll_exit(&mut self) -> Result<Option<ExitStatus>, String> {
        if self.inner.wait_failed {
            return Err("worker wait identity is unconfirmed".to_string());
        }
        if self.armed {
            match self.observe_without_reap() {
                Ok(false) => return Ok(None),
                Ok(true) => self.stop_group()?,
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted => return Ok(None),
                Err(error) => return Err(self.lose_wait_identity(error)),
            }
        }
        let child = self
            .inner
            .child
            .as_mut()
            .ok_or("owned worker handle absent")?;
        match child.try_wait() {
            Ok(status) => Ok(status),
            Err(error) => Err(self.lose_wait_identity(error)),
        }
    }

    pub(super) fn finish(&mut self) -> Cleanup {
        if let Err(error) = self.stop_group() {
            self.error.get_or_insert(error);
        }
        if self.error.is_some() {
            self.cancellation.cancel();
        }
        self.inner.finish()
    }
}

impl Drop for GroupCustody {
    fn drop(&mut self) {
        if let Err(error) = self.stop_group() {
            self.error.get_or_insert(error);
            self.cancellation.cancel();
        }
        // ProcessCustody drops next. It retains the original Child and obeys
        // wait_failed; group cleanup never replaces that ownership with a PID.
    }
}

#[cfg(test)]
#[path = "native_memory_process_source16d_group_tests.rs"]
mod tests;
