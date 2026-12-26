use super::process::UnifiedExecProcess;
use crate::unified_exec::UnifiedExecError;
use codex_exec_server::ExecProcess;
use codex_exec_server::ExecProcessEventReceiver;
use codex_exec_server::ExecProcessFuture;
use codex_exec_server::ExecServerError;
use codex_exec_server::ProcessId;
use codex_exec_server::ProcessSignal;
use codex_exec_server::ReadResponse;
use codex_exec_server::StartedExecProcess;
use codex_exec_server::WriteResponse;
use codex_exec_server::WriteStatus;
use pretty_assertions::assert_eq;
use std::collections::VecDeque;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use tokio::sync::Mutex;
use tokio::sync::watch;

struct MockExecProcess {
    process_id: ProcessId,
    write_response: WriteResponse,
    read_responses: Mutex<VecDeque<ReadResponse>>,
    terminate_error: Option<String>,
    observed_exit_after_terminate: Option<i32>,
    termination_accepted: AtomicBool,
    block_read_after_terminate: bool,
    read_calls: std::sync::atomic::AtomicUsize,
    wake_tx: watch::Sender<u64>,
}

impl MockExecProcess {
    async fn read(&self) -> Result<ReadResponse, ExecServerError> {
        self.read_calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if self.block_read_after_terminate && self.termination_accepted.load(Ordering::Acquire) {
            return std::future::pending().await;
        }
        let observed_exit = self
            .termination_accepted
            .load(Ordering::Acquire)
            .then_some(self.observed_exit_after_terminate)
            .flatten();
        Ok(self
            .read_responses
            .lock()
            .await
            .pop_front()
            .unwrap_or(ReadResponse {
                chunks: Vec::new(),
                next_seq: 1,
                exited: observed_exit.is_some(),
                exit_code: observed_exit,
                closed: false,
                failure: None,
                indeterminate: None,
                sandbox_denied: false,
            }))
    }

    async fn terminate(&self) -> Result<(), ExecServerError> {
        if let Some(message) = &self.terminate_error {
            return Err(ExecServerError::Protocol(message.clone()));
        }
        self.termination_accepted
            .store(/*val*/ true, Ordering::Release);
        Ok(())
    }
}

impl ExecProcess for MockExecProcess {
    fn process_id(&self) -> &ProcessId {
        &self.process_id
    }

    fn subscribe_wake(&self) -> watch::Receiver<u64> {
        self.wake_tx.subscribe()
    }

    fn subscribe_events(&self) -> ExecProcessEventReceiver {
        ExecProcessEventReceiver::empty()
    }

    fn read(
        &self,
        _after_seq: Option<u64>,
        _max_bytes: Option<usize>,
        _wait_ms: Option<u64>,
    ) -> ExecProcessFuture<'_, ReadResponse> {
        Box::pin(MockExecProcess::read(self))
    }

    fn write(&self, _chunk: Vec<u8>) -> ExecProcessFuture<'_, WriteResponse> {
        Box::pin(async { Ok(self.write_response.clone()) })
    }

    fn signal(&self, _signal: ProcessSignal) -> ExecProcessFuture<'_, ()> {
        Box::pin(async { Ok(()) })
    }

    fn terminate(&self) -> ExecProcessFuture<'_, ()> {
        Box::pin(MockExecProcess::terminate(self))
    }
}

pub(super) async fn remote_process(
    write_status: WriteStatus,
    terminate_error: Option<String>,
    sandbox_type: codex_sandboxing::SandboxType,
) -> UnifiedExecProcess {
    remote_process_with_observation(write_status, terminate_error, sandbox_type, Some(0)).await
}

async fn remote_process_with_observation(
    write_status: WriteStatus,
    terminate_error: Option<String>,
    sandbox_type: codex_sandboxing::SandboxType,
    observed_exit_after_terminate: Option<i32>,
) -> UnifiedExecProcess {
    let (wake_tx, _wake_rx) = watch::channel(0);
    let started = StartedExecProcess {
        process: Arc::new(MockExecProcess {
            process_id: "test-process".to_string().into(),
            write_response: WriteResponse {
                status: write_status,
            },
            read_responses: Mutex::new(VecDeque::new()),
            terminate_error,
            observed_exit_after_terminate,
            termination_accepted: AtomicBool::new(/*v*/ false),
            block_read_after_terminate: false,
            read_calls: std::sync::atomic::AtomicUsize::new(/*v*/ 0),
            wake_tx,
        }),
        sandbox_type: Some(sandbox_type),
    };

    UnifiedExecProcess::from_exec_server_started(started)
        .await
        .expect("remote process should start")
}

#[tokio::test]
async fn remote_write_unknown_process_marks_process_exited() {
    // Preserve the existing regression identity while correcting its old
    // assumption: losing a remote process ID is not native exit evidence.
    let process = remote_process(
        WriteStatus::UnknownProcess,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::None,
    )
    .await;

    let err = process
        .write(b"hello")
        .await
        .expect_err("expected write failure");

    assert!(matches!(err, UnifiedExecError::ProcessFailed { .. }));
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
}

#[tokio::test]
async fn remote_write_closed_stdin_marks_process_exited() {
    // Keep the original test identity: stdin EOF alone does not prove exit.
    let process = remote_process(
        WriteStatus::StdinClosed,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::None,
    )
    .await;

    let err = process
        .write(b"hello")
        .await
        .expect_err("expected write failure");

    assert!(matches!(err, UnifiedExecError::WriteToStdin));
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
}

#[tokio::test]
async fn fail_and_terminate_preserves_failure_message() {
    let process = remote_process(
        WriteStatus::Accepted,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::None,
    )
    .await;

    process.fail_and_terminate("network denied".to_string());
    process.fail_and_terminate("second failure".to_string());

    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    assert_eq!(
        process.failure_message(),
        Some("network denied".to_string())
    );
}

#[tokio::test]
async fn remote_terminate_confirmed_updates_state_on_success_only() {
    let process = remote_process(
        WriteStatus::Accepted,
        Some("terminate unavailable".to_string()),
        codex_sandboxing::SandboxType::None,
    )
    .await;

    let err = process
        .terminate_confirmed()
        .await
        .expect_err("expected terminate failure");

    assert!(matches!(err, UnifiedExecError::ProcessFailed { .. }));
    assert!(!process.has_exited());

    let process = remote_process(
        WriteStatus::Accepted,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::None,
    )
    .await;

    process
        .terminate_confirmed()
        .await
        .expect("terminate should succeed");

    assert!(process.has_exited());
}

#[tokio::test]
async fn remote_process_preserves_executor_sandbox_type() {
    let process = remote_process(
        WriteStatus::Accepted,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::LinuxSeccomp,
    )
    .await;

    assert_eq!(
        process.sandbox_type(),
        codex_sandboxing::SandboxType::LinuxSeccomp
    );
}

#[tokio::test]
async fn remote_terminate_ack_without_exit_keeps_the_original_owner_unknown() {
    let process = remote_process_with_observation(
        WriteStatus::Accepted,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::None,
        /*observed_exit_after_terminate*/ None,
    )
    .await;
    assert!(
        tokio::time::timeout(
            std::time::Duration::from_secs(/*secs*/ 2),
            process.terminate_confirmed()
        )
        .await
        .expect("bounded confirmation")
        .is_err()
    );
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    assert!(
        process
            .failure_message()
            .expect("unknown failure")
            .contains("unconfirmed")
    );
}

#[tokio::test(start_paused = true)]
async fn blocked_confirmation_read_uses_the_original_absolute_grace_budget_once() {
    let (wake_tx, _wake_rx) = watch::channel(/*init*/ 0);
    let mock = Arc::new(MockExecProcess {
        process_id: "blocked-read".into(),
        write_response: WriteResponse {
            status: WriteStatus::Accepted,
        },
        read_responses: Mutex::new(VecDeque::new()),
        terminate_error: None,
        observed_exit_after_terminate: None,
        termination_accepted: AtomicBool::new(/*v*/ false),
        block_read_after_terminate: true,
        read_calls: std::sync::atomic::AtomicUsize::new(/*v*/ 0),
        wake_tx,
    });
    let retained = Arc::downgrade(&mock);
    let process = UnifiedExecProcess::from_exec_server_started(StartedExecProcess {
        process: mock.clone(),
        sandbox_type: Some(codex_sandboxing::SandboxType::None),
    })
    .await
    .expect("process");
    let started = tokio::time::Instant::now();
    assert!(process.terminate_confirmed().await.is_err());
    assert_eq!(
        started.elapsed(),
        std::time::Duration::from_millis(/*millis*/ 150)
    );
    assert_eq!(mock.read_calls.load(Ordering::SeqCst), 1);
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    drop(mock);
    assert!(retained.upgrade().is_some());
    drop(process);
}

#[tokio::test]
async fn actual_negative_one_termination_observation_remains_known() {
    let process = remote_process_with_observation(
        WriteStatus::Accepted,
        /*terminate_error*/ None,
        codex_sandboxing::SandboxType::None,
        Some(-1),
    )
    .await;
    process.terminate_confirmed().await.expect("observed exit");
    assert!(process.has_exited());
    assert_eq!(process.exit_code(), Some(-1));
}

#[tokio::test]
async fn failed_termination_ack_retains_the_original_handle_without_read_or_new_input() {
    let (wake_tx, _wake_rx) = watch::channel(/*init*/ 0);
    let mock = Arc::new(MockExecProcess {
        process_id: "failed-cleanup-ack".into(),
        write_response: WriteResponse {
            status: WriteStatus::Accepted,
        },
        read_responses: Mutex::new(VecDeque::new()),
        terminate_error: Some("ack lost".to_string()),
        observed_exit_after_terminate: None,
        termination_accepted: AtomicBool::new(/*v*/ false),
        block_read_after_terminate: false,
        read_calls: std::sync::atomic::AtomicUsize::new(/*v*/ 0),
        wake_tx,
    });
    let retained = Arc::downgrade(&mock);
    let process = UnifiedExecProcess::from_exec_server_started(StartedExecProcess {
        process: mock.clone(),
        sandbox_type: Some(codex_sandboxing::SandboxType::None),
    })
    .await
    .expect("process");
    assert!(process.terminate_confirmed().await.is_err());
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    assert!(!mock.termination_accepted.load(Ordering::Acquire));
    assert_eq!(mock.read_calls.load(Ordering::SeqCst), 0);
    let original_failure = process.failure_message().expect("failed acknowledgement");
    assert!(original_failure.contains("ack lost"));
    assert!(matches!(
        process.write(b"must-not-be-sent").await,
        Err(UnifiedExecError::ProcessFailed { .. })
    ));
    assert_eq!(process.failure_message(), Some(original_failure));
    drop(mock);
    assert!(retained.upgrade().is_some());
    drop(process);
}
