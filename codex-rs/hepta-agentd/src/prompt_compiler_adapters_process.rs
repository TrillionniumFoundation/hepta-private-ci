//! Bounded I/O ownership for the Source16d pinned tokenizer process.
//!
//! One deadline covers input backpressure, both output streams and direct-child
//! exit. There are no detached pipe-reader threads. A result does not claim that
//! unrelated descendants have stopped.

use std::process::Child;
use std::process::ExitStatus;
use std::time::Duration;

use super::AgentdPromptCompilerAdapterErrorV3;
use super::terminate_child;

pub(super) struct TokenizerProcessOutput {
    pub(super) status: ExitStatus,
    pub(super) stdout: Vec<u8>,
    pub(super) stderr: Vec<u8>,
}

struct OwnedTokenizerChild {
    child: Child,
    reaped: bool,
}

impl Drop for OwnedTokenizerChild {
    fn drop(&mut self) {
        if !self.reaped {
            terminate_child(&mut self.child);
        }
    }
}

pub(super) fn exchange(
    child: Child,
    input: &[u8],
    timeout: Duration,
) -> Result<TokenizerProcessOutput, AgentdPromptCompilerAdapterErrorV3> {
    let mut owner = OwnedTokenizerChild {
        child,
        reaped: false,
    };
    exchange_owned(&mut owner, input, timeout)
}

#[cfg(not(unix))]
fn exchange_owned(
    _owner: &mut OwnedTokenizerChild,
    _input: &[u8],
    _timeout: Duration,
) -> Result<TokenizerProcessOutput, AgentdPromptCompilerAdapterErrorV3> {
    // Public constructors already refuse unsupported file-custody platforms.
    Err(AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable)
}

#[cfg(unix)]
fn exchange_owned(
    owner: &mut OwnedTokenizerChild,
    input: &[u8],
    timeout: Duration,
) -> Result<TokenizerProcessOutput, AgentdPromptCompilerAdapterErrorV3> {
    use std::io::ErrorKind;
    use std::io::Write;
    use std::time::Instant;

    let deadline = Instant::now()
        .checked_add(timeout)
        .ok_or(AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable)?;
    let mut stdin = Some(
        owner
            .child
            .stdin
            .take()
            .ok_or(AgentdPromptCompilerAdapterErrorV3::TokenizerProtocolInvalid)?,
    );
    let mut stdout = Some(
        owner
            .child
            .stdout
            .take()
            .ok_or(AgentdPromptCompilerAdapterErrorV3::TokenizerProtocolInvalid)?,
    );
    let mut stderr = Some(
        owner
            .child
            .stderr
            .take()
            .ok_or(AgentdPromptCompilerAdapterErrorV3::TokenizerProtocolInvalid)?,
    );
    if let Some(pipe) = &stdin {
        set_nonblocking(pipe)?;
    }
    if let Some(pipe) = &stdout {
        set_nonblocking(pipe)?;
    }
    if let Some(pipe) = &stderr {
        set_nonblocking(pipe)?;
    }
    let mut written = 0;
    let mut stdout_bytes = Vec::new();
    let mut stderr_bytes = Vec::new();
    let mut status = None;

    loop {
        if Instant::now() >= deadline {
            return Err(AgentdPromptCompilerAdapterErrorV3::TokenizerTimedOut);
        }
        let mut progressed = false;
        if written == input.len() {
            drop(stdin.take());
        }
        if let Some(pipe) = stdin.as_mut() {
            let end = input.len().min(written.saturating_add(16 * 1024));
            match pipe.write(&input[written..end]) {
                Ok(0) => {
                    return Err(AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable);
                }
                Ok(count) => {
                    written += count;
                    progressed = true;
                }
                Err(error)
                    if matches!(error.kind(), ErrorKind::Interrupted | ErrorKind::WouldBlock) => {}
                Err(_) => {
                    return Err(AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable);
                }
            }
        }
        if written == input.len() {
            drop(stdin.take());
        }
        progressed |= read_ready(
            &mut stdout,
            &mut stdout_bytes,
            super::MAX_TOKENIZER_STDOUT_BYTES,
        )?;
        progressed |= read_ready(
            &mut stderr,
            &mut stderr_bytes,
            super::MAX_TOKENIZER_STDERR_BYTES,
        )?;
        if status.is_none() {
            status = owner
                .child
                .try_wait()
                .map_err(|_| AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable)?;
            if status.is_some() {
                owner.reaped = true;
            }
        }
        if stdin.is_none()
            && stdout.is_none()
            && stderr.is_none()
            && let Some(status) = status
        {
            if Instant::now() >= deadline {
                return Err(AgentdPromptCompilerAdapterErrorV3::TokenizerTimedOut);
            }
            return Ok(TokenizerProcessOutput {
                status,
                stdout: stdout_bytes,
                stderr: stderr_bytes,
            });
        }
        if !progressed {
            std::thread::sleep(
                super::TOKENIZER_POLL_INTERVAL
                    .min(deadline.saturating_duration_since(Instant::now())),
            );
        }
    }
}

#[cfg(unix)]
fn set_nonblocking(
    pipe: &impl std::os::fd::AsFd,
) -> Result<(), AgentdPromptCompilerAdapterErrorV3> {
    let flags = rustix::fs::fcntl_getfl(pipe)
        .map_err(|_| AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable)?;
    rustix::fs::fcntl_setfl(pipe, flags | rustix::fs::OFlags::NONBLOCK)
        .map_err(|_| AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable)
}

#[cfg(unix)]
fn read_ready<R: std::io::Read>(
    reader: &mut Option<R>,
    output: &mut Vec<u8>,
    maximum_bytes: u64,
) -> Result<bool, AgentdPromptCompilerAdapterErrorV3> {
    use std::io::ErrorKind;

    let Some(pipe) = reader.as_mut() else {
        return Ok(false);
    };
    let maximum = usize::try_from(maximum_bytes)
        .map_err(|_| AgentdPromptCompilerAdapterErrorV3::TokenizerProtocolInvalid)?;
    let mut buffer = [0_u8; 8192];
    let length = buffer
        .len()
        .min(maximum.saturating_sub(output.len()).saturating_add(1));
    match pipe.read(&mut buffer[..length]) {
        Ok(0) => {
            *reader = None;
            Ok(true)
        }
        Ok(count) => {
            output.extend_from_slice(&buffer[..count]);
            if output.len() > maximum {
                return Err(AgentdPromptCompilerAdapterErrorV3::TokenizerProtocolInvalid);
            }
            Ok(true)
        }
        Err(error) if matches!(error.kind(), ErrorKind::Interrupted | ErrorKind::WouldBlock) => {
            Ok(false)
        }
        Err(_) => Err(AgentdPromptCompilerAdapterErrorV3::TokenizerUnavailable),
    }
}
