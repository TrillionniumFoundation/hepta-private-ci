//! One fixed worker prepared by the host before acquiring a Memory read lease.
//! The 30-second session and the helper's original cumulative CPU/memory bounds
//! are never renewed. Every count has an independent one-second parent ceiling.

use std::io;
#[cfg(target_os = "linux")]
use std::io::Write;
use std::process::Command;
use std::sync::atomic::AtomicBool;
#[cfg(target_os = "linux")]
use std::sync::atomic::Ordering;
#[cfg(target_os = "linux")]
use std::time::Duration;
use std::time::Instant;

#[cfg(target_os = "linux")]
use super::process;
#[cfg(target_os = "linux")]
use crate::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;

#[cfg(target_os = "linux")]
#[derive(Debug)]
pub(super) struct Worker {
    owner: process::OwnedChild,
    input: std::process::ChildStdin,
    output: std::process::ChildStdout,
    errors: std::process::ChildStderr,
    deadline: Instant,
    closed: bool,
    cleanup_failure: Option<(io::ErrorKind, String)>,
}

#[cfg(target_os = "linux")]
enum Request<'a> {
    Startup,
    Observe,
    Count(&'a [u8]),
}

#[cfg(target_os = "linux")]
impl Worker {
    #[cfg(test)]
    pub(super) fn start(command: &mut Command) -> io::Result<(Self, Vec<u8>)> {
        Self::start_until(
            command,
            Instant::now() + Duration::from_secs(30),
            &AtomicBool::new(false),
        )
    }

    pub(super) fn start_until(
        command: &mut Command,
        preparation_deadline: Instant,
        cancelled: &AtomicBool,
    ) -> io::Result<(Self, Vec<u8>)> {
        if cancelled.load(Ordering::Acquire) || Instant::now() >= preparation_deadline {
            return Err(io::Error::new(
                io::ErrorKind::Interrupted,
                "generation-tokenizer preparation is no longer owned",
            ));
        }
        let deadline = Instant::now() + Duration::from_secs(30);
        let mut owner = process::OwnedChild::spawn(command)?;
        let (input, output, errors) = match owner.take_pipes() {
            Ok(pipes) => pipes,
            Err(error) => {
                owner.cleanup()?;
                return Err(error);
            }
        };
        let mut worker = Self {
            owner,
            input,
            output,
            errors,
            deadline,
            closed: false,
            cleanup_failure: None,
        };
        let observation = worker.exchange_with_cancellation(
            Request::Startup,
            deadline.min(preparation_deadline),
            Some(cancelled),
        )?;
        Ok((worker, observation))
    }

    pub(super) fn request(&mut self, payload: &[u8], deadline: Instant) -> io::Result<Vec<u8>> {
        if payload.is_empty() || payload.len() > MAX_PROVIDER_FINAL_REQUEST_BYTES_V2 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "invalid generation-tokenizer complete payload",
            ));
        }
        self.exchange(
            Request::Count(payload),
            self.deadline
                .min(deadline)
                .min(Instant::now() + Duration::from_secs(1)),
        )
    }

    pub(super) fn observation(&mut self, deadline: Instant) -> io::Result<Vec<u8>> {
        self.exchange(
            Request::Observe,
            self.deadline
                .min(deadline)
                .min(Instant::now() + Duration::from_secs(1)),
        )
    }

    pub(super) fn observation_until(
        &mut self,
        deadline: Instant,
        cancelled: &AtomicBool,
    ) -> io::Result<Vec<u8>> {
        self.exchange_with_cancellation(
            Request::Observe,
            self.deadline
                .min(deadline)
                .min(Instant::now() + Duration::from_secs(1)),
            Some(cancelled),
        )
    }

    pub(super) fn abort(&mut self) -> io::Result<()> {
        if let Some((kind, message)) = &self.cleanup_failure {
            return Err(io::Error::new(*kind, message.clone()));
        }
        if !self.closed {
            self.closed = true;
            if let Err(error) = self.owner.cleanup() {
                self.cleanup_failure = Some((error.kind(), error.to_string()));
                return Err(error);
            }
        }
        Ok(())
    }

    pub(super) fn assert_ready(&mut self) -> io::Result<Instant> {
        if self.closed
            || Instant::now() + Duration::from_secs(1) >= self.deadline
            || self.owner.exited_unreaped()?
        {
            self.abort()?;
            return Err(io::Error::other(
                "generation-tokenizer worker cannot cover the unchanged Memory read window",
            ));
        }
        Ok(self.deadline)
    }

    fn exchange(&mut self, request: Request<'_>, deadline: Instant) -> io::Result<Vec<u8>> {
        self.exchange_with_cancellation(request, deadline, None)
    }

    fn exchange_with_cancellation(
        &mut self,
        request: Request<'_>,
        deadline: Instant,
        cancelled: Option<&AtomicBool>,
    ) -> io::Result<Vec<u8>> {
        if self.closed {
            return Err(io::Error::other("generation-tokenizer worker is closed"));
        }
        let result = self.exchange_inner(request, deadline, cancelled);
        if result.is_err() {
            self.abort()?;
        }
        result
    }

    fn exchange_inner(
        &mut self,
        request: Request<'_>,
        deadline: Instant,
        cancelled: Option<&AtomicBool>,
    ) -> io::Result<Vec<u8>> {
        let (header, payload, write_length) = match request {
            Request::Startup => (None, None, 0),
            Request::Observe => (Some(u32::MAX.to_be_bytes()), None, 4),
            Request::Count(bytes) => (
                Some((bytes.len() as u32).to_be_bytes()),
                Some(bytes),
                bytes.len() + 4,
            ),
        };
        let (mut stdout, mut stderr) = (Vec::new(), Vec::new());
        let (mut out_eof, mut err_eof, mut written) = (false, false, 0);
        loop {
            if cancelled.is_some_and(|value| value.load(Ordering::Acquire)) {
                return Err(io::Error::new(
                    io::ErrorKind::Interrupted,
                    "generation-tokenizer preparation was cancelled",
                ));
            }
            if Instant::now() >= deadline {
                return Err(io::Error::new(
                    io::ErrorKind::TimedOut,
                    "generation-tokenizer worker deadline expired",
                ));
            }
            let mut progressed = process::drain_once(&mut self.output, &mut stdout, &mut out_eof)?;
            progressed |= process::drain_once(&mut self.errors, &mut stderr, &mut err_eof)?;
            if !stderr.is_empty() {
                return Err(io::Error::other(
                    "generation-tokenizer worker rejected its request",
                ));
            }
            if written < write_length {
                let bytes = if written < 4 {
                    &header
                        .as_ref()
                        .ok_or_else(|| io::Error::other("missing request header"))?[written..]
                } else {
                    let bytes =
                        payload.ok_or_else(|| io::Error::other("missing request payload"))?;
                    &bytes[written - 4..(written - 4 + 4096).min(bytes.len())]
                };
                match self.input.write(bytes) {
                    Ok(0) => {
                        return Err(io::Error::new(
                            io::ErrorKind::WriteZero,
                            "generation-tokenizer request write closed",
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
            if out_eof || err_eof || self.owner.exited_unreaped()? {
                return Err(io::Error::other("generation-tokenizer fixed worker exited"));
            }
            if stdout.len() >= 4 {
                let length =
                    u32::from_be_bytes([stdout[0], stdout[1], stdout[2], stdout[3]]) as usize;
                if length == 0
                    || length > process::MAX_STREAM_BYTES - 4
                    || stdout.len() > length + 4
                {
                    return Err(io::Error::other(
                        "invalid generation-tokenizer response frame",
                    ));
                }
                if stdout.len() == length + 4 {
                    if written != write_length {
                        return Err(io::Error::other(
                            "generation-tokenizer response preceded the complete request",
                        ));
                    }
                    return Ok(stdout.split_off(4));
                }
            }
            if !progressed {
                std::thread::sleep(
                    process::POLL_INTERVAL.min(deadline.saturating_duration_since(Instant::now())),
                );
            }
        }
    }
}

#[cfg(not(target_os = "linux"))]
#[derive(Debug)]
pub(super) struct Worker;

#[cfg(not(target_os = "linux"))]
impl Worker {
    pub(super) fn start_until(
        _command: &mut Command,
        _deadline: Instant,
        _cancelled: &AtomicBool,
    ) -> io::Result<(Self, Vec<u8>)> {
        Err(io::Error::other(
            "generation-tokenizer fixed worker requires Linux",
        ))
    }

    pub(super) fn request(&mut self, _payload: &[u8], _deadline: Instant) -> io::Result<Vec<u8>> {
        Err(io::Error::other(
            "generation-tokenizer fixed worker requires Linux",
        ))
    }

    pub(super) fn observation(&mut self, _deadline: Instant) -> io::Result<Vec<u8>> {
        Err(io::Error::other(
            "generation-tokenizer fixed worker requires Linux",
        ))
    }

    pub(super) fn observation_until(
        &mut self,
        _deadline: Instant,
        _cancelled: &AtomicBool,
    ) -> io::Result<Vec<u8>> {
        Err(io::Error::other(
            "generation-tokenizer fixed worker requires Linux",
        ))
    }

    pub(super) fn abort(&mut self) -> io::Result<()> {
        Ok(())
    }

    pub(super) fn assert_ready(&mut self) -> io::Result<Instant> {
        Err(io::Error::other(
            "generation-tokenizer fixed worker requires Linux",
        ))
    }
}

#[cfg(all(test, target_os = "linux"))]
#[path = "generation_tokenizer_worker_tests.rs"]
mod tests;
