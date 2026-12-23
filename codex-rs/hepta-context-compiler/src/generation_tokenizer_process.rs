//! A parent-owned deadline and bounded nonblocking pipes for the pinned helper.
//! The leader stays unreaped until the one owned process group is stopped;
//! cleanup never signals a PID after this owner has released it by reaping.

use std::io;
use std::io::Read;
#[cfg(test)]
use std::io::Write;
use std::os::fd::AsFd;
use std::os::unix::process::CommandExt;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
#[cfg(test)]
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use rustix::fs::OFlags;
use rustix::fs::fcntl_getfl;
use rustix::fs::fcntl_setfl;
use rustix::io::Errno;
use rustix::process::Pid;
use rustix::process::Signal;
use rustix::process::WaitId;
use rustix::process::WaitIdOptions;
use rustix::process::kill_process_group;
use rustix::process::test_kill_process_group;
use rustix::process::waitid;

#[cfg(test)]
use crate::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;

pub(super) const MAX_STREAM_BYTES: usize = 16 * 1024;
const CLEANUP_LIMIT: Duration = Duration::from_secs(2);
pub(super) const POLL_INTERVAL: Duration = Duration::from_millis(2);

pub(super) fn nonblocking(pipe: &impl AsFd) -> io::Result<()> {
    fcntl_setfl(pipe, fcntl_getfl(pipe)? | OFlags::NONBLOCK)?;
    Ok(())
}

pub(super) fn drain_once(
    pipe: &mut impl Read,
    bytes: &mut Vec<u8>,
    eof: &mut bool,
) -> io::Result<bool> {
    if *eof {
        return Ok(false);
    }
    let mut block = [0_u8; 4096];
    match pipe.read(&mut block) {
        Ok(0) => {
            *eof = true;
            Ok(true)
        }
        Ok(count) => {
            if bytes.len() + count > MAX_STREAM_BYTES {
                return Err(io::Error::other(
                    "generation-tokenizer stream exceeded its bound",
                ));
            }
            bytes.extend_from_slice(&block[..count]);
            Ok(true)
        }
        Err(error)
            if matches!(
                error.kind(),
                io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
            ) =>
        {
            Ok(false)
        }
        Err(error) => Err(error),
    }
}

#[derive(Debug)]
pub(super) struct OwnedChild {
    child: Child,
    group: Pid,
    reaped: Option<ExitStatus>,
    ownership_lost: bool,
    cleanup_attempted: bool,
}

impl OwnedChild {
    pub(super) fn spawn(command: &mut Command) -> io::Result<Self> {
        let child = command
            .process_group(/*pgroup*/ 0)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        let group = Pid::from_child(&child);
        Ok(Self {
            child,
            group,
            reaped: None,
            ownership_lost: false,
            cleanup_attempted: false,
        })
    }

    pub(super) fn take_pipes(
        &mut self,
    ) -> io::Result<(
        std::process::ChildStdin,
        std::process::ChildStdout,
        std::process::ChildStderr,
    )> {
        let input = self
            .child
            .stdin
            .take()
            .ok_or_else(|| io::Error::other("helper stdin missing"))?;
        let output = self
            .child
            .stdout
            .take()
            .ok_or_else(|| io::Error::other("helper stdout missing"))?;
        let errors = self
            .child
            .stderr
            .take()
            .ok_or_else(|| io::Error::other("helper stderr missing"))?;
        nonblocking(&input)?;
        nonblocking(&output)?;
        nonblocking(&errors)?;
        Ok((input, output, errors))
    }

    pub(super) fn exited_unreaped(&mut self) -> io::Result<bool> {
        match waitid(
            WaitId::Pid(self.group),
            WaitIdOptions::EXITED | WaitIdOptions::NOHANG | WaitIdOptions::NOWAIT,
        ) {
            Ok(status) => Ok(status.is_some()),
            Err(Errno::INTR) => Ok(false),
            Err(Errno::CHILD) => {
                self.ownership_lost = true;
                Err(io::Error::other(
                    "generation-tokenizer child was reaped outside its owner",
                ))
            }
            Err(error) => Err(error.into()),
        }
    }

    #[cfg(test)]
    fn pump(&mut self, payload: &[u8], deadline: Instant) -> io::Result<(Vec<u8>, Vec<u8>)> {
        let mut input = Some(
            self.child
                .stdin
                .take()
                .ok_or_else(|| io::Error::other("helper stdin missing"))?,
        );
        let mut output = self
            .child
            .stdout
            .take()
            .ok_or_else(|| io::Error::other("helper stdout missing"))?;
        let mut errors = self
            .child
            .stderr
            .take()
            .ok_or_else(|| io::Error::other("helper stderr missing"))?;
        nonblocking(
            input
                .as_ref()
                .ok_or_else(|| io::Error::other("helper stdin missing"))?,
        )?;
        nonblocking(&output)?;
        nonblocking(&errors)?;
        let (mut stdout, mut stderr) = (Vec::new(), Vec::new());
        let (mut out_eof, mut err_eof, mut written) = (false, false, 0);
        loop {
            if Instant::now() >= deadline {
                return Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    "generation-tokenizer parent deadline expired",
                ));
            }
            let mut progressed = drain_once(&mut output, &mut stdout, &mut out_eof)?;
            progressed |= drain_once(&mut errors, &mut stderr, &mut err_eof)?;
            if written == payload.len() {
                drop(input.take());
            } else if let Some(pipe) = input.as_mut() {
                let end = (written + 4096).min(payload.len());
                match pipe.write(&payload[written..end]) {
                    Ok(0) => {
                        return Err(io::Error::new(
                            io::ErrorKind::WriteZero,
                            "generation-tokenizer input closed early",
                        ));
                    }
                    Ok(count) => {
                        written += count;
                        progressed = true;
                    }
                    Err(error)
                        if matches!(
                            error.kind(),
                            io::ErrorKind::WouldBlock | io::ErrorKind::Interrupted
                        ) => {}
                    Err(error) => return Err(error),
                }
            }
            let exited = self.exited_unreaped()?;
            if exited && written != payload.len() {
                return Err(io::Error::other(
                    "generation-tokenizer exited before consuming its complete input",
                ));
            }
            if exited && out_eof && err_eof {
                return Ok((stdout, stderr));
            }
            if !progressed {
                std::thread::sleep(
                    POLL_INTERVAL.min(deadline.saturating_duration_since(Instant::now())),
                );
            }
        }
    }

    pub(super) fn cleanup(&mut self) -> io::Result<ExitStatus> {
        self.cleanup_attempted = true;
        if self.group == Pid::INIT || self.ownership_lost {
            return Err(io::Error::other(
                "generation-tokenizer process ownership is unavailable",
            ));
        }
        // WNOWAIT prevents PID reuse before this signal, including when the
        // leader has exited while a descendant still holds a pipe open.
        let deadline = Instant::now() + CLEANUP_LIMIT;
        if let Err(error) = self.exited_unreaped()
            && self.ownership_lost
        {
            return Err(error);
        }
        loop {
            match kill_process_group(self.group, Signal::KILL) {
                Ok(()) | Err(Errno::SRCH) => break,
                Err(Errno::INTR) if Instant::now() < deadline => {}
                Err(error) => return Err(error.into()),
            }
        }
        loop {
            if self.reaped.is_none() {
                match self.child.try_wait() {
                    Ok(status) => self.reaped = status,
                    Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                    Err(error) => return Err(error),
                }
            }
            let absent = match test_kill_process_group(self.group) {
                Err(Errno::SRCH) => true,
                Ok(()) | Err(Errno::INTR) => false,
                Err(error) => return Err(error.into()),
            };
            if absent && let Some(status) = self.reaped {
                return Ok(status);
            }
            if Instant::now() >= deadline {
                return Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    "generation-tokenizer group cleanup or reap did not complete",
                ));
            }
            // There are no more signals after try_wait may have reaped the
            // leader. A newly reused numeric group can only cause rejection.
            std::thread::sleep(
                POLL_INTERVAL.min(deadline.saturating_duration_since(Instant::now())),
            );
        }
    }
}

impl Drop for OwnedChild {
    fn drop(&mut self) {
        if !self.cleanup_attempted {
            let _ = self.cleanup();
        }
    }
}

#[cfg(test)]
pub(super) fn bounded_output(
    command: &mut Command,
    payload: &[u8],
    wall_timeout: Duration,
) -> io::Result<Output> {
    if payload.len() > MAX_PROVIDER_FINAL_REQUEST_BYTES_V2 || wall_timeout.is_zero() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "invalid generation-tokenizer operation bound",
        ));
    }
    let deadline = Instant::now() + wall_timeout;
    let mut owner = OwnedChild::spawn(command)?;
    let operation = owner.pump(payload, deadline);
    // Every normal error path checks cleanup before returning. Drop supplies
    // bounded best-effort cleanup if unwinding bypasses this call.
    let status = owner.cleanup()?;
    let (stdout, stderr) = operation?;
    Ok(Output {
        status,
        stdout,
        stderr,
    })
}

#[cfg(test)]
#[path = "generation_tokenizer_process_tests.rs"]
mod tests;
