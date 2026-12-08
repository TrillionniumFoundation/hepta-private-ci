//! Deadline-bound output capture for synchronous marketplace Git commands.

use std::fs::File;
use std::io::Read;
use std::process::Command;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;
use tempfile::NamedTempFile;

const MAX_STREAM_BYTES: u64 = 16 * 1024 * 1024;

pub(crate) fn run_git_command_with_timeout(
    command: &mut Command,
    context: &str,
    timeout: Duration,
) -> Result<Output, String> {
    // A polled child cannot write into bounded pipes unless both are drained
    // concurrently. Private files also avoid waiting for EOF from an inherited
    // descriptor after the command itself exits. Reopen gives each child writer
    // an independent offset, so later output cannot move the readback cursor.
    let mut stdout =
        NamedTempFile::new().map_err(|err| format!("failed to capture {context} stdout: {err}"))?;
    let mut stderr =
        NamedTempFile::new().map_err(|err| format!("failed to capture {context} stderr: {err}"))?;
    let stdout_writer = stdout
        .reopen()
        .map_err(|err| format!("failed to capture {context} stdout: {err}"))?;
    let stderr_writer = stderr
        .reopen()
        .map_err(|err| format!("failed to capture {context} stderr: {err}"))?;
    let mut child = command
        .stdin(Stdio::null())
        .stdout(stdout_writer)
        .stderr(stderr_writer)
        .spawn()
        .map_err(|err| format!("failed to run {context}: {err}"))?;
    let start = Instant::now();
    let completion = loop {
        match child.try_wait() {
            Ok(Some(status)) => break Ok(Some(status)),
            Ok(None) => {}
            Err(err) => break Err(format!("failed to poll {context}: {err}")),
        }
        let sizes = stdout.as_file().metadata().and_then(|out| {
            stderr
                .as_file()
                .metadata()
                .map(|err| (out.len(), err.len()))
        });
        match sizes {
            Ok((out, err)) if out > MAX_STREAM_BYTES || err > MAX_STREAM_BYTES => {
                break Err(format!(
                    "{context} output exceeded {MAX_STREAM_BYTES} bytes per stream"
                ));
            }
            Ok(_) => {}
            Err(err) => break Err(format!("failed to inspect {context} output: {err}")),
        }
        if start.elapsed() >= timeout {
            // Preserve the startup owner's final completion check at its
            // deadline instead of timing out a command that already exited.
            break child
                .try_wait()
                .map_err(|err| format!("failed to poll {context}: {err}"));
        }
        std::thread::sleep(
            Duration::from_millis(/*millis*/ 100).min(timeout.saturating_sub(start.elapsed())),
        );
    };
    let status = match completion {
        Ok(Some(status)) => status,
        stopped => {
            let _ = child.kill();
            let reaped = child.wait();
            stopped?;
            reaped.map_err(|err| format!("failed to wait for {context} after timeout: {err}"))?;
            let captured = read_capture(stderr.as_file_mut(), context)?;
            let diagnostic = String::from_utf8_lossy(&captured);
            let diagnostic = diagnostic.trim();
            return if diagnostic.is_empty() {
                Err(format!("{context} timed out after {}s", timeout.as_secs()))
            } else {
                Err(format!(
                    "{context} timed out after {}s: {diagnostic}",
                    timeout.as_secs()
                ))
            };
        }
    };
    Ok(Output {
        status,
        stdout: read_capture(stdout.as_file_mut(), context)?,
        stderr: read_capture(stderr.as_file_mut(), context)?,
    })
}

fn read_capture(file: &mut File, context: &str) -> Result<Vec<u8>, String> {
    let mut bytes = Vec::new();
    file.take(MAX_STREAM_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(|err| format!("failed to read {context} output: {err}"))?;
    if bytes.len() as u64 > MAX_STREAM_BYTES {
        return Err(format!(
            "{context} output exceeded {MAX_STREAM_BYTES} bytes per stream"
        ));
    }
    Ok(bytes)
}
