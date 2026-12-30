#![cfg(unix)]
//! Public daemon/config + physical App Server driver qualification.
//! Local fixture provider and keys do not establish live user usefulness.
use std::future::Future;
use std::future::poll_fn;
use std::pin::pin;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::task::Poll;
use std::time::Duration;

use codex_hepta_agentd::*;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeLearningCaptureV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTerminalLearningV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
use host::DriverHost;
use observer::Observer;

fn learning_for(
    host: &DriverHost,
    observer: Arc<Observer>,
    timeout: Duration,
) -> TestResult<NativeTerminalLearningV1> {
    NativeTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        observer,
        timeout,
    )
}

async fn mount_response(server: &wiremock::MockServer, label: &str) -> responses::ResponseMock {
    responses::mount_sse_once(
        server,
        responses::sse(vec![
            responses::ev_response_created(label),
            responses::ev_message_item_added(label, ""),
            responses::ev_output_text_delta("physical qualification result"),
            responses::ev_assistant_message(label, "physical qualification result"),
            responses::ev_completed(label),
        ]),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_driver_captures_censored_evidence_and_recovers_cancelled_reply() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let first_mock = mount_response(&server, "capture-first").await;
    let (mut host, identity, registry) = DriverHost::start(&server.uri())
        .await
        .map_err(|error| format!("capture fixture startup: {error}"))?;
    let mut control = DurableInferenceControl::open(host.root.path().join("native.journal"), 8)?;
    let observer = Observer::new(Arc::clone(&host.signing), Poll::Ready(()));
    let learning = learning_for(&host, Arc::clone(&observer), Duration::from_secs(5))?;
    let owner_client = AgentdClient::new(
        identity.control_socket.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
    )?;
    let initial_run = owner_client
        .run_status(host.intelligence.run_id.clone())
        .await?
        .ok_or("missing admitted run")?;
    assert_eq!(identity.spawn_generation, 1);
    assert_eq!(
        initial_run.generation, 2,
        "Running generation differs from the control spawn"
    );
    // An unauthenticated handoff retains its reservation. Keep that negative
    // probe in its own one-slot journal instead of borrowing the positive slot.
    let mut stale_control =
        DurableInferenceControl::open(host.root.path().join("stale-native.journal"), 8)?;
    let mut stale = host.request();
    stale.admission.request_id.push_str(".stale-fence");
    stale.intelligence.expected_revision += 1;
    let stale_request_id = stale.admission.request_id.clone();
    let stale_error = match host
        .driver
        .run_intelligence_with_learning(
            &mut stale_control,
            stale,
            Some(&learning),
            &CancellationToken::new(),
        )
        .await
    {
        Err(error) => error,
        Ok(_) => return Err("actual driver accepted a stale intelligence fence".into()),
    };
    assert!(
        stale_error
            .to_string()
            .contains("handoff is stale or mixed")
    );
    assert_eq!(
        owner_client
            .run_status(host.intelligence.run_id.clone())
            .await?,
        Some(initial_run)
    );
    assert_eq!(observer.calls.load(Ordering::SeqCst), 0);
    assert_eq!(
        first_mock.requests().len(),
        0,
        "stale handoff must stop before the physical model"
    );

    let stale_record = stale_control
        .native_record(&stale_request_id)
        .ok_or("stale handoff must retain its reservation")?
        .clone();
    assert_eq!(
        stale_record.state,
        codex_hepta_infer_core::durable_control::native::NativeReservationState::Reserved
    );
    assert!(stale_record.owner_binding.is_none());
    assert!(stale_record.dispatch.is_none());
    assert!(stale_record.observation.is_none());
    assert!(stale_record.pre_dispatch_stop.is_none());
    assert!(control.native_record(&stale_request_id).is_none());
    let request_id = host.request().admission.request_id;
    assert!(control.native_record(&request_id).is_none());
    let result = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await
        .map_err(|error| format!("first physical capture: {error}"))?;
    assert!(result.output.succeeded());
    assert!(
        result
            .output
            .output
            .contains("physical qualification result")
    );
    let NativeLearningCaptureV1::Acknowledged(ack) = result.capture else {
        return Err("actual configured driver did not return capture ACK".into());
    };
    assert_eq!(
        ack.binding.observation.output_digest,
        Digest32::of_bytes(result.output.output.as_bytes())
    );
    assert_eq!(
        ack.binding.run.authority_epoch, 13,
        "run authority and learning signer epoch remain distinct"
    );
    assert_eq!(ack.binding.observation.spawn_generation, 1);
    assert_eq!(ack.binding.run.generation, 2);
    assert_eq!(
        ack.binding.run.terminal_revision,
        host.intelligence.expected_revision + 2,
        "one dispatch and one terminal transition follow the exact attached revision"
    );
    assert_eq!(
        ack.binding.decision_support_digest,
        host.original.decision.support_digest
    );
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    let before = host.records().await?;
    assert_eq!(before.len(), 2);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &before[1].event else {
        panic!("Outcome");
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);
    assert_eq!(ack.append.event_digest, before[1].event_digest);
    assert_eq!(
        control
            .native_record(&request_id)
            .ok_or("missing durable record")?
            .observation
            .as_ref(),
        Some(&result.output)
    );

    let absent = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            host.request(),
            None,
            &CancellationToken::new(),
        )
        .await
        .map_err(|error| format!("capture replay without learning: {error}"))?;
    assert_eq!(absent.output, result.output);
    assert!(matches!(
        absent.capture,
        NativeLearningCaptureV1::Refused { .. }
    ));

    let hanging = Observer::new(Arc::clone(&host.signing), Poll::Pending);
    let bounded = learning_for(&host, Arc::clone(&hanging), Duration::from_millis(500))?;
    let bounded_result = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            host.request(),
            Some(&bounded),
            &CancellationToken::new(),
        )
        .await
        .map_err(|error| format!("capture replay with bounded observer: {error}"))?;
    assert_eq!(bounded_result.output, result.output);
    assert!(matches!(
        bounded_result.capture,
        NativeLearningCaptureV1::Refused { .. }
    ));
    assert_eq!(hanging.calls.load(Ordering::SeqCst), 1);
    assert!(!hanging.active.load(Ordering::SeqCst));

    let cancelled_observer = Observer::new(Arc::clone(&host.signing), Poll::Pending);
    let configured = learning_for(
        &host,
        Arc::clone(&cancelled_observer),
        Duration::from_secs(5),
    )?;
    let cancelled = CancellationToken::new();
    let run = host.driver.run_intelligence_with_learning(
        &mut control,
        host.request(),
        Some(&configured),
        &cancelled,
    );
    let cancel = async {
        tokio::time::timeout(
            Duration::from_secs(2),
            cancelled_observer.entered.notified(),
        )
        .await?;
        cancelled.cancel();
        Ok::<(), tokio::time::error::Elapsed>(())
    };
    let (cancelled_result, cancel) = tokio::join!(run, cancel);
    cancel.map_err(|error| format!("cancel observer entry wait: {error}"))?;
    let cancelled_result =
        cancelled_result.map_err(|error| format!("cancelled capture replay: {error}"))?;
    assert_eq!(cancelled_result.output, result.output);
    assert!(matches!(
        cancelled_result.capture,
        NativeLearningCaptureV1::Refused { .. }
    ));
    assert!(!cancelled_observer.active.load(Ordering::SeqCst));
    assert_eq!(host.records().await?, before);
    assert_eq!(
        first_mock.requests().len(),
        1,
        "capture retries cannot rerun the teacher"
    );

    let (original, intelligence) = host::admit(
        &host.handle,
        &host.signing,
        &identity,
        &registry,
        "capture-recovery",
    )
    .await?;
    host.original = original;
    host.intelligence = intelligence;
    let second_mock = mount_response(&server, "capture-recovery").await;
    let observed = Observer::new(Arc::clone(&host.signing), Poll::Ready(()));
    let configured = learning_for(&host, Arc::clone(&observed), Duration::from_secs(5))?;
    let cancelled = CancellationToken::new();
    let request_id = host.request().admission.request_id;
    let result = {
        let call = host.driver.run_intelligence_with_learning(
            &mut control,
            host.request(),
            Some(&configured),
            &cancelled,
        );
        let mut call = pin!(call);
        poll_fn(|cx| {
            let polled = call.as_mut().poll(cx);
            if polled.is_pending() && observed.signed.load(Ordering::SeqCst) {
                // The actual callsite has consumed its signed response and
                // yielded while Commit may be admitted. No private hook is used.
                cancelled.cancel();
            }
            polled
        })
        .await
        .map_err(|error| format!("second physical capture and cancellation: {error}"))?
    };
    assert!(result.output.succeeded());
    let intent = match result.capture {
        NativeLearningCaptureV1::Unknown { attempt, .. } => {
            eprintln!("capture-reply=unknown; reconciling exact original intent");
            assert_eq!(
                attempt.binding.observation.output_digest,
                Digest32::of_bytes(result.output.output.as_bytes())
            );
            native_terminal_outcome_relation_payload_v1(&attempt.binding, &attempt.intent.outcome)?;
            attempt.intent
        }
        NativeLearningCaptureV1::Acknowledged(ack) => {
            // A concurrent writer may win before the cancelling poll observes
            // Pending. This is an actual known ACK, never relabelled Unknown.
            eprintln!("capture-reply=ack-won-cancellation-race");
            ack.intent
        }
        _ => return Err("admitted capture lost its known-or-unknown signed intent".into()),
    };
    assert_eq!(
        observed
            .intent
            .lock()
            .map_err(|error| format!("fixture intent lock: {error}"))?
            .as_ref(),
        Some(&intent)
    );
    let SharedTerminalRuntimeReplyV1::HistoricalAppend(Some(receipt)) = tokio::time::timeout(
        Duration::from_secs(3),
        host.handle
            .call(SharedTerminalRuntimeRequestV1::HistoricalOutcome {
                predecessor: intent.predecessor,
                outcome: Box::new(intent.outcome),
                evidence: Box::new(intent.evidence),
            }),
    )
    .await
    .map_err(|error| format!("exact historical capture acknowledgement wait: {error}"))??
    else {
        return Err("exact historical capture ACK missing".into());
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    let final_records = host.records().await?;
    assert_eq!(final_records.len(), 4);
    assert_eq!(receipt.append.event_digest, final_records[3].event_digest);
    assert_eq!(
        control
            .native_record(&request_id)
            .ok_or("missing durable physical record")?
            .observation
            .as_ref(),
        Some(&result.output)
    );
    assert_eq!(second_mock.requests().len(), 1);
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        2
    );
    assert_eq!(
        stale_control.native_record(&stale_request_id),
        Some(&stale_record),
        "successful captures must not release the unauthenticated reservation"
    );
    host.shutdown().await;
    Ok(())
}
