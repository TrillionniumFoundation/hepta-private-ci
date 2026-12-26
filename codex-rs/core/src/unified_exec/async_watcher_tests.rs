use std::sync::Arc;

use super::Buffer;
use super::Emitter;
use super::TRAILING_OUTPUT_GRACE;
use super::spawn_exit_watcher;
use super::start_streaming_output;
use super::utf8_boundary;
use crate::session::tests::make_session_and_context_with_rx;
use crate::unified_exec::UNIFIED_EXEC_OUTPUT_MAX_BYTES;
use crate::unified_exec::UnifiedExecContext;
use crate::unified_exec::head_tail_buffer::HeadTailBuffer;
use crate::unified_exec::process::NoopSpawnLifecycle;
use crate::unified_exec::process::UnifiedExecProcess;
use crate::unified_exec::process::capture_output_chunk;
use codex_protocol::items::CommandExecutionStatus;
use codex_protocol::items::TurnItem;
use codex_protocol::protocol::Event;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::ExecCommandOutputDeltaEvent;
use codex_protocol::protocol::ExecOutputStream;
use codex_sandboxing::SandboxType;

use pretty_assertions::assert_eq;
use tokio::sync::broadcast;
use tokio::time::Duration;
use tokio::time::Instant;

struct StreamingOutputHarness {
    process: Arc<UnifiedExecProcess>,
    stdout_tx: tokio::sync::broadcast::Sender<Vec<u8>>,
    exit_tx: tokio::sync::oneshot::Sender<i32>,
    transcript: Arc<tokio::sync::Mutex<HeadTailBuffer>>,
    context: UnifiedExecContext,
    rx_event: async_channel::Receiver<Event>,
}

async fn streaming_output_harness() -> anyhow::Result<StreamingOutputHarness> {
    streaming_output_harness_with_subscription(/*subscribe*/ true, /*stderr_rx*/ None).await
}

async fn streaming_output_harness_with_subscription(
    subscribe: bool,
    stderr_rx: Option<broadcast::Receiver<Vec<u8>>>,
) -> anyhow::Result<StreamingOutputHarness> {
    let (writer_tx, _writer_rx) = tokio::sync::mpsc::channel::<Vec<u8>>(1);
    let (stdout_tx, stdout_rx) = tokio::sync::broadcast::channel::<Vec<u8>>(8);
    let (exit_tx, exit_rx) = tokio::sync::oneshot::channel::<i32>();
    let spawned = codex_utils_pty::spawn_from_driver(codex_utils_pty::ProcessDriver {
        writer_tx,
        stdout_rx,
        stderr_rx,
        exit_rx,
        terminator: None,
        writer_handle: None,
        resizer: None,
        #[cfg(windows)]
        tty: false,
    });
    let process = Arc::new(
        UnifiedExecProcess::from_spawned(spawned, SandboxType::None, Box::new(NoopSpawnLifecycle))
            .await?,
    );
    let (session, turn, rx_event) = make_session_and_context_with_rx().await;
    let context = UnifiedExecContext::new(
        session,
        crate::session::step_context::StepContext::for_test(turn),
        tokio_util::sync::CancellationToken::new(),
        "streaming-output-test".to_string(),
    );
    let transcript = process.output_transcript();
    if subscribe {
        start_streaming_output(&process, &context);
    }

    Ok(StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        context,
        rx_event,
    })
}

#[tokio::test]
async fn terminal_capture_survives_late_subscription_and_polling() -> anyhow::Result<()> {
    for chunk_count in [1, 80] {
        let (stderr_tx, stderr_rx) = broadcast::channel(/*capacity*/ 8);
        let StreamingOutputHarness {
            process,
            stdout_tx,
            exit_tx,
            transcript,
            context,
            rx_event,
        } = streaming_output_harness_with_subscription(/*subscribe*/ false, Some(stderr_rx))
            .await?;
        let mut lagging_live_output = process.output_receiver();
        let mut all_bytes = Vec::new();
        for index in 0..chunk_count {
            let mut chunk = vec![b'a' + (index % 26) as u8; 16 * 1024];
            if index == 0 {
                chunk[..5].copy_from_slice(b"HEAD\n");
            }
            if index + 1 == chunk_count {
                let end = chunk.len();
                chunk[end - 5..].copy_from_slice(b"TAIL\n");
            }
            all_bytes.extend_from_slice(&chunk);
            stdout_tx.send(chunk)?;
            // Keep the source transport lossless while no streaming consumer exists.
            tokio::time::timeout(Duration::from_secs(5), async {
                while process
                    .output_handles()
                    .output_buffer
                    .lock()
                    .await
                    .total_bytes()
                    < all_bytes.len()
                {
                    tokio::task::yield_now().await;
                }
            })
            .await?;
        }

        let omitted = all_bytes
            .len()
            .saturating_sub(UNIFIED_EXEC_OUTPUT_MAX_BYTES);
        {
            let captured = transcript.lock().await;
            assert_eq!(captured.total_bytes(), all_bytes.len());
            assert_eq!(captured.omitted_bytes(), omitted);
            assert_eq!(
                captured.retained_bytes(),
                all_bytes.len().min(UNIFIED_EXEC_OUTPUT_MAX_BYTES)
            );
        }
        if chunk_count > 1 {
            assert!(matches!(
                lagging_live_output.try_recv(),
                Err(broadcast::error::TryRecvError::Lagged(_))
            ));
        }
        // Reading a tool response must not consume the independent terminal transcript.
        let _ = std::mem::take(&mut *process.output_handles().output_buffer.lock().await);
        start_streaming_output(&process, &context);
        #[allow(deprecated)]
        let cwd = context.step_context.turn.cwd.clone().into();
        spawn_exit_watcher(
            Arc::clone(&process),
            Arc::clone(&context.session),
            Arc::clone(&context.step_context.turn),
            context.call_id.clone(),
            vec!["proof".to_string()],
            cwd,
            /*process_id*/ 123,
            /*plugin_attribution*/ None,
            transcript,
            Instant::now(),
            /*network_denial_monitor*/ None,
            /*plugin_metrics_sidecar*/ None,
        );
        exit_tx
            .send(0)
            .map_err(|code| anyhow::anyhow!("exit receiver closed before status {code}"))?;
        tokio::time::timeout(
            Duration::from_secs(/*secs*/ 5),
            process.cancellation_token().cancelled(),
        )
        .await?;
        let trailing_stderr = b"LATE-STDERR\n";
        stderr_tx.send(trailing_stderr.to_vec())?;
        drop(stdout_tx);
        drop(stderr_tx);
        let item = tokio::time::timeout(Duration::from_secs(5), async {
            loop {
                if let EventMsg::ItemCompleted(completed) = rx_event.recv().await?.msg
                    && let TurnItem::CommandExecution(item) = completed.item
                {
                    break anyhow::Ok(item);
                }
            }
        })
        .await??;
        assert_eq!(item.status, CommandExecutionStatus::Completed);
        assert_eq!(item.exit_code, Some(0));
        let actual = item
            .aggregated_output
            .ok_or_else(|| anyhow::anyhow!("terminal output is missing"))?;
        all_bytes.extend_from_slice(trailing_stderr);
        let omitted = all_bytes
            .len()
            .saturating_sub(UNIFIED_EXEC_OUTPUT_MAX_BYTES);
        let expected = if omitted == 0 {
            all_bytes
        } else {
            let head = UNIFIED_EXEC_OUTPUT_MAX_BYTES / 2;
            let tail = UNIFIED_EXEC_OUTPUT_MAX_BYTES - head;
            let mut expected = all_bytes[..head].to_vec();
            expected.extend_from_slice(format!("\n... {omitted} bytes omitted ...\n").as_bytes());
            expected.extend_from_slice(&all_bytes[all_bytes.len() - tail..]);
            expected
        };
        assert!(
            actual.as_bytes() == expected,
            "terminal capture differs for {chunk_count} chunks: {} vs {} bytes",
            actual.len(),
            expected.len()
        );
    }
    Ok(())
}

#[tokio::test]
async fn streaming_output_preserves_multibyte_characters_across_chunks() -> anyhow::Result<()> {
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        rx_event,
        ..
    } = streaming_output_harness().await?;
    let output_drained = process.output_drained_notify();
    let drained = output_drained.notified();
    tokio::pin!(drained);

    stdout_tx.send(vec![0xc3]).expect("send UTF-8 lead byte");
    stdout_tx
        .send(vec![0xa9])
        .expect("send UTF-8 continuation byte");
    drop(stdout_tx);
    exit_tx.send(0).expect("send exit");
    (&mut drained).await;

    let event = rx_event.recv().await.expect("receive output delta");
    let EventMsg::ExecCommandOutputDelta(delta) = event.msg else {
        panic!("expected ExecCommandOutputDelta");
    };
    assert_eq!(
        delta,
        ExecCommandOutputDeltaEvent {
            call_id: "streaming-output-test".to_string(),
            stream: ExecOutputStream::Stdout,
            chunk: "é".as_bytes().to_vec(),
        }
    );
    assert_eq!(
        transcript.lock().await.to_bytes_with_omission_marker(),
        "é".as_bytes()
    );
    assert!(rx_event.try_recv().is_err());

    Ok(())
}

#[tokio::test]
async fn streaming_output_finishes_on_close_without_waiting_for_grace() -> anyhow::Result<()> {
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        ..
    } = streaming_output_harness().await?;
    let output_drained = process.output_drained_notify();
    let drained = output_drained.notified();
    tokio::pin!(drained);

    tokio::time::pause();
    let exited_at = Instant::now();
    exit_tx.send(0).expect("send exit");
    tokio::spawn(async move {
        tokio::time::sleep(Duration::from_millis(50)).await;
        stdout_tx
            .send(b"LATE-OUTPUT-MARKER\xc3".to_vec())
            .expect("send late output");
    });

    (&mut drained).await;
    let elapsed = Instant::now().saturating_duration_since(exited_at);
    tokio::time::resume();

    assert!(
        elapsed >= Duration::from_millis(50) && elapsed < TRAILING_OUTPUT_GRACE,
        "output close should finish before the grace fallback: {elapsed:?}"
    );
    assert_eq!(
        transcript.lock().await.to_bytes_with_omission_marker(),
        b"LATE-OUTPUT-MARKER\xc3"
    );

    Ok(())
}

#[tokio::test]
async fn streaming_output_keeps_grace_as_fallback_without_close() -> anyhow::Result<()> {
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        rx_event,
        ..
    } = streaming_output_harness().await?;
    let output_drained = process.output_drained_notify();
    let drained = output_drained.notified();
    tokio::pin!(drained);

    tokio::time::pause();
    let exited_at = Instant::now();
    stdout_tx.send(vec![0xc3]).expect("send UTF-8 lead byte");
    exit_tx.send(0).expect("send exit");
    (&mut drained).await;
    let elapsed = Instant::now().saturating_duration_since(exited_at);
    tokio::time::resume();

    assert!(
        elapsed >= TRAILING_OUTPUT_GRACE
            && elapsed <= TRAILING_OUTPUT_GRACE + Duration::from_millis(10),
        "missing output close should use the grace fallback: {elapsed:?}"
    );
    assert_eq!(
        transcript.lock().await.to_bytes_with_omission_marker(),
        vec![0xc3]
    );
    let event = rx_event.try_recv().expect("receive final output delta");
    let EventMsg::ExecCommandOutputDelta(delta) = event.msg else {
        panic!("expected ExecCommandOutputDelta");
    };
    assert_eq!(
        delta,
        ExecCommandOutputDeltaEvent {
            call_id: "streaming-output-test".to_string(),
            stream: ExecOutputStream::Stdout,
            chunk: vec![0xc3],
        }
    );
    assert!(rx_event.try_recv().is_err());

    Ok(())
}

#[tokio::test]
async fn exit_watcher_waits_for_late_network_denial_before_classifying_end() -> anyhow::Result<()> {
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        context,
        rx_event,
    } = streaming_output_harness().await?;

    tokio::time::pause();
    let process_for_late_denial = Arc::clone(&process);
    let (late_denial_armed_tx, late_denial_armed_rx) = tokio::sync::oneshot::channel();
    let network_denial_monitor = tokio::spawn(async move {
        let sleep = tokio::time::sleep(Duration::from_millis(10));
        tokio::pin!(sleep);
        late_denial_armed_tx.send(()).expect("arm late denial");
        sleep.await;
        process_for_late_denial.fail_and_terminate("LATE_DENIAL".to_string());
    });
    late_denial_armed_rx.await.expect("late denial armed");

    #[allow(deprecated)]
    let cwd = context.step_context.turn.cwd.clone().into();
    spawn_exit_watcher(
        Arc::clone(&process),
        Arc::clone(&context.session),
        Arc::clone(&context.step_context.turn),
        context.call_id,
        vec!["proof".to_string()],
        cwd,
        /*process_id*/ 123,
        /*plugin_attribution*/ None,
        transcript,
        Instant::now(),
        Some(network_denial_monitor),
        /*plugin_metrics_sidecar*/ None,
    );

    let exited_at = Instant::now();
    exit_tx.send(0).expect("send exit");
    drop(stdout_tx);

    let event = rx_event.recv().await.expect("command end event");
    let elapsed = Instant::now().saturating_duration_since(exited_at);
    tokio::time::resume();
    let EventMsg::ItemCompleted(completed) = event.msg else {
        panic!("expected ItemCompleted");
    };
    let TurnItem::CommandExecution(item) = completed.item else {
        panic!("expected CommandExecution");
    };
    assert_eq!(
        (
            item.status,
            item.exit_code,
            item.aggregated_output.as_deref()
        ),
        (CommandExecutionStatus::Failed, Some(0), Some("LATE_DENIAL"))
    );
    assert!(
        elapsed >= Duration::from_millis(10) && elapsed < TRAILING_OUTPUT_GRACE,
        "completion should wait for denial without falling back to the output grace: {elapsed:?}"
    );

    Ok(())
}

#[tokio::test]
async fn cleanup_failure_preserves_a_subsequently_observed_exit() -> anyhow::Result<()> {
    for exit_code in [0, 23] {
        let StreamingOutputHarness {
            process,
            stdout_tx,
            exit_tx,
            transcript,
            context,
            rx_event,
        } = streaming_output_harness().await?;
        process.terminate();
        assert!(!process.has_exited());
        assert!(process.failure_message().is_some());

        // Keep publication behind the real exit observer, as an asynchronous
        // cleanup can finish after termination was requested but before output ends.
        let (publish_tx, publish_rx) = tokio::sync::oneshot::channel::<()>();
        let publication_gate = tokio::spawn(async move {
            let _ = publish_rx.await;
        });
        #[allow(deprecated)]
        let cwd = context.step_context.turn.cwd.clone().into();
        spawn_exit_watcher(
            Arc::clone(&process),
            Arc::clone(&context.session),
            Arc::clone(&context.step_context.turn),
            context.call_id.clone(),
            vec!["cleanup-exit".to_string()],
            cwd,
            /*process_id*/ 123,
            /*plugin_attribution*/ None,
            transcript,
            Instant::now(),
            Some(publication_gate),
            /*plugin_metrics_sidecar*/ None,
        );
        exit_tx
            .send(exit_code)
            .map_err(|code| anyhow::anyhow!("exit receiver closed before status {code}"))?;
        tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
            while process.exit_code() != Some(exit_code) {
                tokio::task::yield_now().await;
            }
        })
        .await?;
        drop(stdout_tx);
        publish_tx
            .send(())
            .map_err(|_| anyhow::anyhow!("publication gate closed before release"))?;
        let item = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
            loop {
                if let EventMsg::ItemCompleted(completed) = rx_event.recv().await?.msg
                    && let TurnItem::CommandExecution(item) = completed.item
                {
                    break anyhow::Ok(item);
                }
            }
        })
        .await??;
        assert_eq!(
            (item.status, item.exit_code),
            (CommandExecutionStatus::Failed, Some(exit_code))
        );
        assert!(
            item.aggregated_output
                .as_deref()
                .is_some_and(|text| text.contains("termination requested"))
        );
        assert!(process.has_exited());
        assert_eq!(process.exit_code(), Some(exit_code));
    }
    Ok(())
}

#[test]
fn utf8_boundary_preserves_complete_characters() {
    assert_eq!(utf8_boundary(b"hello"), 5);

    let bytes = "ééé".as_bytes();
    assert_eq!(utf8_boundary(&bytes[..3]), 2);

    let bytes = "😀".as_bytes();
    assert_eq!(utf8_boundary(bytes), bytes.len());
    for len in 1..bytes.len() {
        assert_eq!(utf8_boundary(&bytes[..len]), 0);
    }
    assert_eq!(utf8_boundary(&[0xf0, 0x9f, 0x98, 0x80, 0xc3]), 4);
}

#[test]
fn utf8_boundary_batches_malformed_output() {
    assert_eq!(utf8_boundary(&[0xff, b'a', b'b']), 3);
    assert_eq!(utf8_boundary(&[0xff, 0xc3]), 1);
    assert_eq!(utf8_boundary(&[0xff, 0xc3, 0xa9]), 3);
    assert_eq!(utf8_boundary(&[0xe0, 0x80]), 2);

    assert_eq!(utf8_boundary(b"a\xffbbb"), 5);
}

#[tokio::test]
async fn streaming_output_bounds_invalid_bytes_and_keeps_the_full_transcript() {
    let (session, turn, rx_event) = make_session_and_context_with_rx().await;
    let output_buffer = Arc::new(tokio::sync::Mutex::new(HeadTailBuffer::default()));
    let transcript = Arc::new(tokio::sync::Mutex::new(HeadTailBuffer::default()));
    let mut output = Buffer::<8> {
        pending: Vec::new(),
        emitter: Emitter {
            remaining_deltas: 2,
            session,
            turn,
            call_id: "bounded-output-test".to_string(),
        },
    };

    // The first frame splits 😀; the last allowed frame leaves é incomplete.
    let bytes = b"\xff\xff\xff\xff\xff\xff\xf0\x9f\x98\x80\xff\xff\xff\xc3\xa9";
    capture_output_chunk(&output_buffer, &transcript, bytes).await;
    output.push(bytes.to_vec()).await;
    // Polling consumes one response buffer without changing the terminal transcript.
    let _ = std::mem::take(&mut *output_buffer.lock().await);
    capture_output_chunk(&output_buffer, &transcript, &[0xfe, 0xfe]).await;
    output.push(vec![0xfe, 0xfe]).await;
    output.finish().await;

    let mut chunks = Vec::new();
    while let Ok(event) = rx_event.try_recv() {
        let EventMsg::ExecCommandOutputDelta(delta) = event.msg else {
            panic!("expected ExecCommandOutputDelta");
        };
        chunks.push(delta.chunk);
    }
    assert_eq!(
        chunks,
        vec![
            b"\xff\xff\xff\xff\xff\xff".to_vec(),
            b"\xf0\x9f\x98\x80\xff\xff\xff".to_vec(),
        ]
    );

    let mut expected_transcript = bytes.to_vec();
    expected_transcript.extend([0xfe, 0xfe]);
    assert_eq!(
        transcript.lock().await.to_bytes_with_omission_marker(),
        expected_transcript
    );
}

#[tokio::test]
async fn lost_native_exit_observer_emits_failure_without_a_known_process_exit() -> anyhow::Result<()>
{
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        context,
        rx_event,
    } = streaming_output_harness().await?;
    #[allow(deprecated)]
    let cwd = context.step_context.turn.cwd.clone().into();
    spawn_exit_watcher(
        Arc::clone(&process),
        Arc::clone(&context.session),
        Arc::clone(&context.step_context.turn),
        context.call_id.clone(),
        vec!["unknown-exit".to_string()],
        cwd,
        /*process_id*/ 123,
        /*plugin_attribution*/ None,
        transcript,
        Instant::now(),
        /*network_denial_monitor*/ None,
        /*plugin_metrics_sidecar*/ None,
    );
    drop(exit_tx);
    drop(stdout_tx);
    let item = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            if let EventMsg::ItemCompleted(completed) = rx_event.recv().await?.msg
                && let TurnItem::CommandExecution(item) = completed.item
            {
                break anyhow::Ok(item);
            }
        }
    })
    .await??;
    assert_eq!(item.status, CommandExecutionStatus::Failed);
    assert_eq!(item.exit_code, None);
    assert!(
        item.aggregated_output
            .as_deref()
            .is_some_and(|text| text.contains("unconfirmed"))
    );
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    Ok(())
}

#[tokio::test]
async fn network_denial_waits_for_observed_exit_and_pending_output_capture() -> anyhow::Result<()> {
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        context,
        rx_event,
    } = streaming_output_harness().await?;
    let pending_output = b"PENDING_CAPTURE";
    let output_buffer = Arc::clone(&process.output_handles().output_buffer);
    let output_guard = output_buffer.lock().await;
    stdout_tx.send(pending_output.to_vec())?;
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        while transcript.lock().await.to_bytes() != pending_output {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    // The real capture task has appended the transcript and is still blocked
    // before output-buffer publication and the streaming broadcast.
    tokio::time::pause();
    let process_for_denial = Arc::clone(&process);
    let (confirmation_armed_tx, confirmation_armed_rx) = tokio::sync::oneshot::channel();
    let (confirmation_done_tx, confirmation_done_rx) = tokio::sync::oneshot::channel();
    let network_denial_monitor = tokio::spawn(async move {
        process_for_denial.record_failure("NETWORK_DENIED".to_string());
        let confirmation = process_for_denial.terminate_and_observe();
        tokio::pin!(confirmation);
        assert!(futures::poll!(confirmation.as_mut()).is_pending());
        confirmation_armed_tx.send(()).expect("confirmation armed");
        confirmation.await.expect("retained exit must be observed");
        confirmation_done_tx
            .send(())
            .expect("confirmation complete");
    });
    confirmation_armed_rx.await?;
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    assert_eq!(
        process.failure_message(),
        Some("NETWORK_DENIED".to_string())
    );
    assert!(process.write(b"must remain rejected").await.is_err());

    let cwd = codex_utils_path_uri::PathUri::parse("file:///denied-retained-exit")?;
    let watcher = spawn_exit_watcher(
        Arc::clone(&process),
        Arc::clone(&context.session),
        Arc::clone(&context.step_context.turn),
        context.call_id,
        vec!["denied-retained-exit".to_string()],
        cwd,
        /*process_id*/ 123,
        /*plugin_attribution*/ None,
        transcript,
        Instant::now(),
        Some(network_denial_monitor),
        /*plugin_metrics_sidecar*/ None,
    );
    tokio::time::advance(Duration::from_millis(/*millis*/ 50)).await;
    assert!(rx_event.try_recv().is_err());
    exit_tx.send(23).expect("publish retained exit observation");
    confirmation_done_rx.await?;
    // Observation has finished while the original output task still has work.
    // Aborting that task here would lose the real output delta below.
    drop(output_guard);
    drop(stdout_tx);
    watcher.await?;

    let mut streamed = Vec::new();
    let item = loop {
        match rx_event.recv().await?.msg {
            EventMsg::ExecCommandOutputDelta(event) => streamed.extend(event.chunk),
            EventMsg::ItemCompleted(completed) => {
                let TurnItem::CommandExecution(item) = completed.item else {
                    panic!("expected command execution");
                };
                break item;
            }
            event => panic!("unexpected event: {event:?}"),
        }
    };
    assert_eq!(streamed, pending_output);
    assert_eq!(
        (
            item.status,
            item.exit_code,
            item.aggregated_output.as_deref()
        ),
        (
            CommandExecutionStatus::Failed,
            Some(23),
            Some("PENDING_CAPTURE\nNETWORK_DENIED")
        )
    );
    assert!(process.has_exited());
    assert_eq!(process.exit_code(), Some(23));
    assert_eq!(
        process.failure_message(),
        Some("NETWORK_DENIED".to_string())
    );
    Ok(())
}

#[tokio::test]
async fn network_denial_keeps_a_lost_exit_observer_unknown() -> anyhow::Result<()> {
    let StreamingOutputHarness {
        process,
        stdout_tx,
        exit_tx,
        transcript,
        context,
        rx_event,
    } = streaming_output_harness().await?;
    tokio::time::pause();
    process.record_failure("NETWORK_DENIED".to_string());

    let process_for_denial = Arc::clone(&process);
    let started_at = Instant::now();
    let network_denial_monitor = tokio::spawn(async move {
        assert!(process_for_denial.terminate_and_observe().await.is_err());
    });
    let cwd = codex_utils_path_uri::PathUri::parse("file:///denied-lost-exit")?;
    let watcher = spawn_exit_watcher(
        Arc::clone(&process),
        Arc::clone(&context.session),
        Arc::clone(&context.step_context.turn),
        context.call_id,
        vec!["denied-lost-exit".to_string()],
        cwd,
        /*process_id*/ 123,
        /*plugin_attribution*/ None,
        transcript,
        started_at,
        Some(network_denial_monitor),
        /*plugin_metrics_sidecar*/ None,
    );
    // A closed real driver exit channel is not an exit code, even after denial.
    drop(exit_tx);
    drop(stdout_tx);
    watcher.await?;
    assert_eq!(started_at.elapsed(), Duration::from_millis(/*millis*/ 150));
    let EventMsg::ItemCompleted(completed) = rx_event.recv().await?.msg else {
        panic!("expected command completion");
    };
    let TurnItem::CommandExecution(item) = completed.item else {
        panic!("expected command execution");
    };
    assert_eq!(
        (
            item.status,
            item.exit_code,
            item.aggregated_output.as_deref()
        ),
        (CommandExecutionStatus::Failed, None, Some("NETWORK_DENIED"))
    );
    assert!(!process.has_exited());
    assert_eq!(process.exit_code(), None);
    assert_eq!(
        process.failure_message(),
        Some("NETWORK_DENIED".to_string())
    );
    assert!(process.write(b"must remain rejected").await.is_err());
    assert!(
        rx_event.try_recv().is_err(),
        "no legacy end without exit evidence"
    );
    Ok(())
}
