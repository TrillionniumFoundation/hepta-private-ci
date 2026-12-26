use std::sync::mpsc::SyncSender;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;

use super::UnixManagedProcess;
use super::UnixProcessDriver;
use super::UnixProcessHandle;
use super::process_ref::ProcessRef;
use crate::AgentCommand;
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessExit;
use crate::ProcessLog;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::ProcessStream;
use crate::SpawnSpec;

fn exited_child_with_delayed_capture(
    temp: &tempfile::TempDir,
) -> (UnixManagedProcess, SyncSender<ProcessLog>) {
    let command =
        AgentCommand::new("/bin/sh", vec!["-c".into(), "exit 17".into()]).expect("valid command");
    let spec = SpawnSpec {
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("valid agent id"),
        generation: 1,
        fleet_root: temp.path().join("fleet"),
        workspace: temp.path().to_path_buf(),
        home_root: temp.path().join("home"),
        run_root: temp.path().join("run"),
        control_socket: temp.path().join("run/agentd-control.sock"),
        logs_root: temp.path().join("logs"),
        command,
    };
    let log_capacity = 8;
    let mut process = UnixProcessDriver::new(log_capacity)
        .expect("valid driver")
        .spawn(&spec)
        .expect("spawn real child")
        .process;
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 5);
    let status = loop {
        let status = match &mut process.handle {
            #[cfg(not(target_os = "macos"))]
            UnixProcessHandle::Child(child) => child.try_wait(),
            #[cfg(target_os = "macos")]
            UnixProcessHandle::OwnedChild(child) => child.try_wait(),
            UnixProcessHandle::Adopted(_) => panic!("the fixture must own a real child"),
            #[cfg(target_os = "linux")]
            UnixProcessHandle::Precreated(_) => panic!("the fixture must own a real child"),
        }
        .expect("reap fixture child");
        if let Some(status) = status {
            break status;
        }
        assert!(Instant::now() < deadline, "fixture child must exit");
        std::thread::yield_now();
    };
    assert_eq!(status.code(), Some(17));

    // Keep the exact production queue open while the already-exited child's
    // capture worker is unscheduled. No timing assumption or sleep is needed.
    let (sender, logs) = std::sync::mpsc::sync_channel(log_capacity);
    process.logs = logs;
    (process, sender)
}

fn stderr(bytes: &[u8]) -> ProcessLog {
    ProcessLog {
        stream: ProcessStream::Stderr,
        bytes: bytes.to_vec(),
    }
}

fn failed_exit() -> ProcessExit {
    ProcessExit {
        success: false,
        code: Some(17),
    }
}

#[test]
fn exit_retains_receiver_until_delayed_final_error_arrives() {
    let temp = tempfile::tempdir().expect("temporary directory");
    let (mut process, sender) = exited_child_with_delayed_capture(&temp);
    let first = process.poll(/*max_logs*/ 8).expect("observe real exit");
    assert!(
        !matches!(first.state, ProcessState::Exited(_)),
        "the runtime must not discard a still-open final-log receiver"
    );
    assert!(first.logs.is_empty());
    let final_error = stderr(b"critical cognitive owner unavailable\n");
    sender
        .send(final_error.clone())
        .expect("deliver captured tail");
    drop(sender);
    assert_eq!(
        process.poll(/*max_logs*/ 8).expect("complete capture"),
        ProcessObservation {
            state: ProcessState::Exited(failed_exit()),
            logs: vec![final_error],
        }
    );
}

#[test]
fn final_log_batches_are_drained_before_the_terminal_observation() {
    let temp = tempfile::tempdir().expect("temporary directory");
    let (mut process, sender) = exited_child_with_delayed_capture(&temp);
    let expected = vec![stderr(b"first"), stderr(b"second"), stderr(b"last-error")];
    for log in &expected {
        sender.send(log.clone()).expect("queue bounded tail");
    }
    drop(sender);
    let mut observed = Vec::new();
    for _ in &expected {
        let observation = process.poll(/*max_logs*/ 1).expect("drain one chunk");
        assert!(
            !matches!(observation.state, ProcessState::Exited(_)),
            "terminal exit must not discard later bounded batches"
        );
        assert_eq!(observation.logs.len(), 1);
        observed.extend(observation.logs);
    }
    assert_eq!(observed, expected);
    assert_eq!(
        process
            .poll(/*max_logs*/ 1)
            .expect("observe queue completion"),
        ProcessObservation {
            state: ProcessState::Exited(failed_exit()),
            logs: Vec::new(),
        }
    );
}

#[test]
fn retained_pipe_has_a_fixed_exit_log_deadline() {
    let temp = tempfile::tempdir().expect("temporary directory");
    let (mut process, sender) = exited_child_with_delayed_capture(&temp);
    assert!(
        !matches!(
            process
                .poll(/*max_logs*/ 8)
                .expect("first observation")
                .state,
            ProcessState::Exited(_)
        ),
        "exit must first preserve the outstanding capture"
    );
    let deadline = Instant::now() + Duration::from_secs(5);
    loop {
        let observation = process.poll(/*max_logs*/ 8).expect("bounded drain poll");
        if matches!(observation.state, ProcessState::Exited(_)) {
            assert_eq!(
                observation,
                ProcessObservation {
                    state: ProcessState::Exited(failed_exit()),
                    logs: Vec::new(),
                }
            );
            break;
        }
        assert!(
            Instant::now() < deadline,
            "polling refreshed the drain deadline"
        );
        std::thread::sleep(Duration::from_millis(10));
    }
    drop(sender);
}

#[test]
fn a_reaped_identity_is_never_signalled_or_observed_again() {
    let temp = tempfile::tempdir().expect("temporary directory");
    let (mut process, sender) = exited_child_with_delayed_capture(&temp);
    assert!(
        !matches!(
            process.poll(/*max_logs*/ 8).expect("cache real exit").state,
            ProcessState::Exited(_)
        ),
        "the owned process must remain only for final capture"
    );
    // An already-ended retained lifetime rejects every signal. If the cached
    // exit is ignored, the call fails or the original exit code is replaced.
    struct OwnedChild(std::process::Child);
    impl Drop for OwnedChild {
        fn drop(&mut self) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }
    let mut retired = OwnedChild(
        std::process::Command::new("/bin/sleep")
            .arg("30")
            .spawn()
            .expect("spawn owned lifetime fixture"),
    );
    let reference = ProcessRef::open(retired.0.id())
        .expect("open retained lifetime")
        .expect("owned fixture is live");
    retired.0.kill().expect("terminate owned fixture");
    retired.0.wait().expect("reap owned fixture");
    process.handle = UnixProcessHandle::Adopted(reference);
    process.kill().expect("already-reaped kill is a no-op");
    process
        .request_stop()
        .expect("already-reaped stop is a no-op");
    assert!(
        process
            .request_drain()
            .expect_err("an exited process cannot acknowledge a drain")
            .to_string()
            .contains("exited")
    );
    drop(sender);
    assert_eq!(
        process.poll(/*max_logs*/ 8).expect("retain original exit"),
        ProcessObservation {
            state: ProcessState::Exited(failed_exit()),
            logs: Vec::new(),
        }
    );
}

#[test]
fn a_completed_capture_publishes_the_original_exit_immediately() {
    let temp = tempfile::tempdir().expect("temporary directory");
    let (mut process, sender) = exited_child_with_delayed_capture(&temp);
    drop(sender);
    assert_eq!(
        process
            .poll(/*max_logs*/ 8)
            .expect("complete captured exit"),
        ProcessObservation {
            state: ProcessState::Exited(failed_exit()),
            logs: Vec::new(),
        }
    );
}
