//! Real pipes, bounded overflow, and an inherited-writer equivalent.
#![cfg(test)]

use std::fs::File;
use std::io;
use std::io::Write;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

use super::CapturedPipe;
use super::HelperProcess;
use super::MAX_OUTPUT_BYTES;
use super::POLL_INTERVAL;
use super::remaining;

const REPETITIONS: usize = 4096;

#[test]
fn drains_both_full_reports_while_the_child_is_running() -> io::Result<()> {
    let mut command = Command::new("/bin/sh");
    command.arg("-c").arg(
        "n=0; while [ \"$n\" -lt 4096 ]; do \
         printf 0123456789abcdef; printf fedcba9876543210 >&2; n=$((n+1)); done",
    );
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 10);
    let mut child = HelperProcess::spawn(command, deadline)?;
    let output = child.finish()?;
    assert!(output.status.success());
    assert_eq!(output.stdout, b"0123456789abcdef".repeat(REPETITIONS));
    assert_eq!(output.stderr, b"fedcba9876543210".repeat(REPETITIONS));
    Ok(())
}

#[test]
fn rejects_continuous_output_at_the_cap_and_reaps_only_its_child() -> io::Result<()> {
    for script in [
        "while :; do printf 0123456789abcdef; done",
        "while :; do printf fedcba9876543210 >&2; done",
    ] {
        let mut command = Command::new("/bin/sh");
        command.arg("-c").arg(script);
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 10);
        let mut child = HelperProcess::spawn(command, deadline)?;
        let error = child.finish().expect_err("unbounded helper output");
        assert_eq!(error.kind(), io::ErrorKind::InvalidData);
        assert!(child.stdout().len() <= MAX_OUTPUT_BYTES);
        assert!(child.stderr().len() <= MAX_OUTPUT_BYTES);
        assert!(child.abort().is_some(), "the spawned child is reaped");
    }
    Ok(())
}

#[test]
fn retained_writer_cannot_extend_the_deadline_or_block_cleanup() -> io::Result<()> {
    let mut command = Command::new("/bin/sh");
    command.arg("-c").arg("exit 0");
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 1);
    let mut child = HelperProcess::spawn(command, deadline)?;
    let (reader, mut retained_writer) = UnixStream::pair()?;
    // An owned peer models a descendant retaining the output writer, without
    // launching or signalling a second process. The reader has no EOF.
    child.stdout = CapturedPipe::new(File::from(OwnedFd::from(reader)))?;
    loop {
        if child.poll()?.is_some() {
            break;
        }
        std::thread::sleep(remaining(deadline)?.min(POLL_INTERVAL));
    }
    let error = child
        .finish()
        .expect_err("writer is still open at the deadline");
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    drop(child);
    assert!(retained_writer.write_all(b"after cleanup").is_err());
    Ok(())
}
