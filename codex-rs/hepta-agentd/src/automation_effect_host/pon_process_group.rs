//! Hold the child leader waitable until group cleanup has happened. The owner
//! never polls Tokio Child::wait/try_wait before this guard is disarmed.

use std::time::Duration;

use rustix::process::Pid;
use rustix::process::Signal;
use rustix::process::WaitId;
use rustix::process::WaitIdOptions;

pub(super) struct OwnedProcessGroup {
    pid: Option<Pid>,
}

impl OwnedProcessGroup {
    pub(super) fn from_child(child: &tokio::process::Child) -> Option<Self> {
        let pid = child
            .id()
            .and_then(|value| i32::try_from(value).ok())
            .and_then(Pid::from_raw)?;
        Some(Self { pid: Some(pid) })
    }

    pub(super) async fn wait_for_exit(&self) -> std::io::Result<()> {
        let pid = self
            .pid
            .ok_or_else(|| std::io::Error::other("native process ownership is closed"))?;
        loop {
            let status = rustix::process::waitid(
                WaitId::Pid(pid),
                WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
            )
            .map_err(std::io::Error::from)?;
            if status.is_some() {
                return Ok(());
            }
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    }

    pub(super) fn terminate_before_reap(&mut self) -> bool {
        let Some(pid) = self.pid.take() else {
            return true;
        };
        // ECHILD means the leader is no longer ours to wait for. In particular,
        // do not signal a possibly reused PGID after an outside reaper acted.
        if rustix::process::waitid(
            WaitId::Pid(pid),
            WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
        )
        .is_err()
        {
            return false;
        }
        matches!(
            rustix::process::kill_process_group(pid, Signal::KILL),
            Ok(()) | Err(rustix::io::Errno::SRCH)
        )
    }
}

impl Drop for OwnedProcessGroup {
    fn drop(&mut self) {
        // On async cancellation this guard drops before its still-owned Child.
        // On normal completion terminate_before_reap already removed the PID.
        let _ = self.terminate_before_reap();
    }
}
