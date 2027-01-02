use std::sync::mpsc::TryRecvError;
use std::time::Duration;
use std::time::Instant;

use super::UnixManagedProcess;
use super::UnixProcessHandle;
use super::process_ref::ProcessRef;
use super::query_agent_drain_once;
#[cfg(any(not(target_os = "macos"), test))]
use super::send_signal;
use crate::ManagedProcess;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessObservation;
use crate::ProcessState;

/// A descendant can retain a pipe after the owned child exits. Capture stays
/// best effort and bounded; it must not hold a lifecycle slot indefinitely.
const EXIT_LOG_DRAIN_TIMEOUT: Duration = Duration::from_secs(1);

pub(super) struct ReapedExit {
    exit: ProcessExit,
    first_observed: Instant,
}

impl ManagedProcess for UnixManagedProcess {
    fn poll(&mut self, max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut logs = Vec::with_capacity(max_logs);
        let mut capture_complete = false;
        for _ in 0..max_logs {
            match self.logs.try_recv() {
                Ok(log) => logs.push(log),
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => {
                    capture_complete = true;
                    break;
                }
            }
        }
        if self.reaped_exit.is_none() {
            let exit = match &mut self.handle {
                #[cfg(any(not(target_os = "macos"), test))]
                UnixProcessHandle::Child(child) => child.try_wait()?.map(|status| ProcessExit {
                    success: status.success(),
                    code: status.code(),
                }),
                #[cfg(target_os = "macos")]
                UnixProcessHandle::OwnedChild(child) => {
                    child.try_wait()?.map(|status| ProcessExit {
                        success: status.success(),
                        code: status.code(),
                    })
                }
                #[cfg(target_os = "linux")]
                UnixProcessHandle::Adopted(reference) => reference.poll_exit()?,
                #[cfg(target_os = "linux")]
                UnixProcessHandle::Precreated(child) => child.poll()?,
                #[cfg(not(target_os = "linux"))]
                UnixProcessHandle::Adopted(reference) => {
                    reference.exited()?.then_some(ProcessExit {
                        success: false,
                        code: None,
                    })
                }
            };
            if let Some(exit) = exit {
                self.reaped_exit = Some(ReapedExit {
                    exit,
                    first_observed: Instant::now(),
                });
                self.health_probe.shutdown();
            }
        }
        if let Some(reaped) = &self.reaped_exit {
            let state =
                if capture_complete || reaped.first_observed.elapsed() >= EXIT_LOG_DRAIN_TIMEOUT {
                    ProcessState::Exited(reaped.exit)
                } else {
                    ProcessState::ExitedPendingLogs(reaped.exit)
                };
            return Ok(ProcessObservation { state, logs });
        }
        let drained = if self.drain_requested {
            match self.agent_control.as_ref() {
                Some(identity) => {
                    let request_id = self.next_drain_request_id;
                    self.next_drain_request_id = self.next_drain_request_id.wrapping_add(1).max(1);
                    query_agent_drain_once(identity, self.handle.reference(), request_id)?
                }
                None => false,
            }
        } else {
            false
        };
        Ok(ProcessObservation {
            state: ProcessState::Running {
                healthy: self.health_probe.ready(),
                drained,
            },
            logs,
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        if self.reaped_exit.is_some() {
            return Err(ProcessDriverError::new(
                "an exited process cannot acknowledge a drain",
            ));
        }
        let Some(identity) = self.agent_control.as_ref() else {
            return Err(ProcessDriverError::new(
                "managed process does not expose the Agentd drain protocol",
            ));
        };
        let request_id = self.next_drain_request_id;
        self.next_drain_request_id = self.next_drain_request_id.wrapping_add(1).max(1);
        let _ = query_agent_drain_once(identity, self.handle.reference(), request_id)?;
        self.drain_requested = true;
        Ok(())
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        if self.reaped_exit.is_some() {
            return Ok(());
        }
        self.handle.signal(libc::SIGTERM)
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        if self.reaped_exit.is_some() {
            return Ok(());
        }
        self.handle.signal(libc::SIGKILL)
    }
}

impl UnixProcessHandle {
    fn reference(&self) -> Option<&ProcessRef> {
        match self {
            #[cfg(any(not(target_os = "macos"), test))]
            Self::Child(_) => None,
            #[cfg(target_os = "macos")]
            Self::OwnedChild(_) => None,
            Self::Adopted(reference) => Some(reference),
            #[cfg(target_os = "linux")]
            Self::Precreated(_) => None,
        }
    }

    fn signal(&mut self, signal: i32) -> Result<(), ProcessDriverError> {
        match self {
            #[cfg(any(not(target_os = "macos"), test))]
            Self::Child(child) => {
                // An unreaped owned child cannot have its PID reassigned. Once
                // wait observes exit, there is no remaining signal authority.
                if child.try_wait()?.is_some() {
                    return Ok(());
                }
                send_signal(child.id(), signal)
            }
            #[cfg(target_os = "macos")]
            Self::OwnedChild(child) => child.signal(signal),
            Self::Adopted(reference) => reference.signal(signal).map_err(Into::into),
            #[cfg(target_os = "linux")]
            Self::Precreated(child) => child.signal(signal),
        }
    }
}

#[cfg(all(test, target_os = "linux"))]
#[path = "unix_process_adopted_exit_tests.rs"]
mod adopted_exit_tests;
