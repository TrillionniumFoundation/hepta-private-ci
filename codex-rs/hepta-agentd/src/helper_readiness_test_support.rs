//! Real child stdout fixtures for the unchanged production READY functions.
//! These exercise the pipe and real BOOTTIME budget. They do not identify an
//! application helper binary, qualify Root authority or produce durable evidence.
use pretty_assertions::assert_eq;
use std::io;
use std::process::Child;
use std::process::ChildStdout;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;

type WaitReady = fn(ChildStdout, &mut Child) -> io::Result<()>;

struct ChildFixture(Child);

impl Drop for ChildFixture {
    fn drop(&mut self) {
        if !matches!(self.0.try_wait(), Ok(Some(_))) {
            let _ = self.0.kill();
        }
        let _ = self.0.wait();
    }
}

fn observe(
    wait_ready: WaitReady,
    output: &[u8],
) -> io::Result<(io::Result<()>, Duration)> {
    let output = std::str::from_utf8(output).map_err(io::Error::other)?;
    // The fixed shell only writes this argument, then blocks on inherited stdin.
    // Keeping the parent stdin handle prevents premature child exit after READY.
    let mut child = ChildFixture(
        Command::new("/bin/sh")
            .arg("-c")
            .arg("printf '%s' \"$1\"; IFS= read -r ignored")
            .arg("hepta-ready-pipe-fixture")
            .arg(output)
            .env_clear()
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()?,
    );
    let pipe = child
        .0
        .stdout
        .take()
        .ok_or_else(|| io::Error::other("fixture child stdout missing"))?;
    let started = crate::root_observation_cache::boottime_ns()
        .map_err(|_| io::Error::other("fixture BOOTTIME unavailable"))?;
    let result = wait_ready(pipe, &mut child.0);
    // Observe the wait itself before the cleanup guard kills/reaps the fixture.
    let ended = crate::root_observation_cache::boottime_ns()
        .map_err(|_| io::Error::other("fixture BOOTTIME unavailable"))?;
    let elapsed = ended
        .checked_sub(started)
        .ok_or_else(|| io::Error::other("fixture BOOTTIME regressed"))?;
    Ok((result, Duration::from_nanos(elapsed)))
}

pub(crate) fn accepts_original_marker(wait_ready: WaitReady, marker: &[u8]) -> io::Result<()> {
    observe(wait_ready, marker)?.0
}

pub(crate) fn rejects_wrong_marker(wait_ready: WaitReady, marker: &[u8]) -> io::Result<()> {
    let mut wrong = marker.to_vec();
    let first = wrong
        .first_mut()
        .ok_or_else(|| io::Error::other("empty fixture marker"))?;
    *first ^= 1;
    let (result, _) = observe(wait_ready, &wrong)?;
    let Err(error) = result else {
        panic!("production helper accepted a different READY marker");
    };
    assert_eq!(error.kind(), io::ErrorKind::InvalidData);
    Ok(())
}

pub(crate) fn incomplete_marker_keeps_original_total_budget(
    wait_ready: WaitReady,
    marker: &[u8],
) -> io::Result<()> {
    let (_, partial) = marker
        .split_last()
        .ok_or_else(|| io::Error::other("empty fixture marker"))?;
    let (result, elapsed) = observe(wait_ready, partial)?;
    let Err(error) = result else {
        panic!("production helper accepted an incomplete READY marker");
    };
    assert_eq!(error.kind(), io::ErrorKind::TimedOut);
    assert!(
        elapsed >= Duration::from_secs(/*secs*/ 2),
        "the original two-second READY budget was shortened: {elapsed:?}",
    );
    Ok(())
}
