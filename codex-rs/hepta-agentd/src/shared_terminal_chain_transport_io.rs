//! Bounded output collection for this test's one explicitly spawned helper.
#![cfg(test)]

use std::fs::File;
use std::io;
use std::io::Read;
use std::os::fd::OwnedFd;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use rustix::fs::OFlags;
use rustix::fs::fcntl_getfl;
use rustix::fs::fcntl_setfl;

use super::remaining;

const MAX_OUTPUT_BYTES: usize = 65_536;
const POLL_INTERVAL: Duration = Duration::from_millis(/*millis*/ 10);

#[derive(Default)]
struct CapturedPipe {
    reader: Option<File>,
    bytes: Vec<u8>,
}

impl CapturedPipe {
    fn new(reader: File) -> io::Result<Self> {
        let flags = fcntl_getfl(&reader)?;
        fcntl_setfl(&reader, flags | OFlags::NONBLOCK)?;
        Ok(Self {
            reader: Some(reader),
            bytes: Vec::new(),
        })
    }

    fn drain(&mut self, deadline: Instant) -> io::Result<()> {
        let mut buffer = [0_u8; 8_192];
        loop {
            remaining(deadline)?;
            let Some(reader) = self.reader.as_mut() else {
                return Ok(());
            };
            // Probe one byte beyond the cap, without retaining an oversized
            // report or allowing one continuously writing stream to run forever.
            let available = MAX_OUTPUT_BYTES - self.bytes.len();
            let count = buffer.len().min(available + 1);
            match reader.read(&mut buffer[..count]) {
                Ok(0) => {
                    self.reader = None;
                    return Ok(());
                }
                Ok(read) if read > available => {
                    self.bytes.extend_from_slice(&buffer[..available]);
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        "Chain helper stdout or stderr exceeds 65536 bytes",
                    ));
                }
                Ok(read) => self.bytes.extend_from_slice(&buffer[..read]),
                Err(error) if error.kind() == io::ErrorKind::WouldBlock => return Ok(()),
                Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
                Err(error) => return Err(error),
            }
        }
    }
}

pub(super) struct HelperProcess {
    child: Option<Child>,
    stdout: CapturedPipe,
    stderr: CapturedPipe,
    status: Option<ExitStatus>,
    deadline: Instant,
}

impl HelperProcess {
    pub(super) fn spawn(mut command: Command, deadline: Instant) -> io::Result<Self> {
        remaining(deadline)?;
        let child = command
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        // Establish ownership before any fallible pipe setup, so every error
        // closes our read handles and terminates only this exact child.
        let mut process = Self {
            child: Some(child),
            stdout: CapturedPipe::default(),
            stderr: CapturedPipe::default(),
            status: None,
            deadline,
        };
        let child = process
            .child
            .as_mut()
            .ok_or_else(|| io::Error::other("missing Chain child"))?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| io::Error::other("missing Chain stdout"))?;
        let stderr = child
            .stderr
            .take()
            .ok_or_else(|| io::Error::other("missing Chain stderr"))?;
        process.stdout = CapturedPipe::new(File::from(OwnedFd::from(stdout)))?;
        process.stderr = CapturedPipe::new(File::from(OwnedFd::from(stderr)))?;
        Ok(process)
    }

    pub(super) fn poll(&mut self) -> io::Result<Option<ExitStatus>> {
        remaining(self.deadline)?;
        self.stdout.drain(self.deadline)?;
        self.stderr.drain(self.deadline)?;
        if self.status.is_none() {
            self.status = self
                .child
                .as_mut()
                .ok_or_else(|| io::Error::other("missing Chain child"))?
                .try_wait()?;
        }
        Ok(self.status)
    }

    pub(super) fn finish(&mut self) -> io::Result<Output> {
        if let Some(child) = &mut self.child {
            drop(child.stdin.take());
        }
        loop {
            if let Some(status) = self.poll()?
                && self.stdout.reader.is_none()
                && self.stderr.reader.is_none()
            {
                // try_wait has already reaped this child. Never wait for a
                // descendant that kept one of the output writers open.
                drop(self.child.take());
                return Ok(Output {
                    status,
                    stdout: std::mem::take(&mut self.stdout.bytes),
                    stderr: std::mem::take(&mut self.stderr.bytes),
                });
            }
            std::thread::sleep(remaining(self.deadline)?.min(POLL_INTERVAL));
        }
    }

    pub(super) fn stdout(&self) -> &[u8] {
        &self.stdout.bytes
    }

    pub(super) fn stderr(&self) -> &[u8] {
        &self.stderr.bytes
    }

    pub(super) fn abort(&mut self) -> Option<ExitStatus> {
        // Closing our readers does not wait for EOF from inherited writers.
        self.stdout.reader = None;
        self.stderr.reader = None;
        let Some(mut child) = self.child.take() else {
            return self.status;
        };
        drop(child.stdin.take());
        drop(child.stdout.take());
        drop(child.stderr.take());
        if let Ok(Some(status)) = child.try_wait() {
            self.status = Some(status);
            return self.status;
        }
        let _ = child.kill();
        loop {
            match child.try_wait() {
                Ok(Some(status)) => {
                    self.status = Some(status);
                    break;
                }
                Err(_) => break,
                Ok(None) => {}
            }
            let Ok(budget) = remaining(self.deadline) else {
                break;
            };
            std::thread::sleep(budget.min(POLL_INTERVAL));
        }
        self.status
    }
}

impl Drop for HelperProcess {
    fn drop(&mut self) {
        let _ = self.abort();
    }
}

#[path = "shared_terminal_chain_transport_io_tests.rs"]
mod tests;
