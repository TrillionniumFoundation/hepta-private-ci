//! Keep the real helper executable in Cargo/nextest's integration metadata.
#![cfg(target_os = "linux")]

use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

struct ProposalChild(Option<Child>);

impl Drop for ProposalChild {
    fn drop(&mut self) {
        if let Some(child) = &mut self.0 {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

#[test]
fn empty_input_is_rejected_without_emitting_a_proposal() -> Result<(), Box<dyn std::error::Error>> {
    let executable = std::env::var_os("NEXTEST_BIN_EXE_hepta-joint-propose-qualification")
        .or_else(|| std::env::var_os("NEXTEST_BIN_EXE_hepta_joint_propose_qualification"))
        .unwrap_or_else(|| env!("CARGO_BIN_EXE_hepta-joint-propose-qualification").into());
    let mut process = ProposalChild(Some(
        Command::new(executable)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?,
    ));
    let child = process
        .0
        .as_mut()
        .ok_or_else(|| std::io::Error::other("original proposal child is absent"))?;
    let started = Instant::now();
    while child.try_wait()?.is_none() {
        if started.elapsed() >= Duration::from_secs(5) {
            return Err(std::io::Error::other(
                "original proposal helper did not reject empty input",
            )
            .into());
        }
        std::thread::sleep(Duration::from_millis(2));
    }
    let output = process
        .0
        .take()
        .ok_or_else(|| std::io::Error::other("completed proposal child is absent"))?
        .wait_with_output()?;
    assert_eq!(output.status.code(), Some(2));
    assert!(output.stdout.is_empty());
    assert!(String::from_utf8(output.stderr)?.starts_with("hepta-joint-propose: "));
    Ok(())
}
