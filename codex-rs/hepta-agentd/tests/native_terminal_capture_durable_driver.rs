#![cfg(unix)]
//! The real public daemon and driver with a local independent Observer fixture.
//! Close/reopen covers the caller journal. This is not an entire daemon restart
//! or a claim about live users, independent usefulness, or tool trajectory capture.

use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::NativeTerminalSignedOutcomeWireV1;
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1;
use codex_hepta_agentd::native_terminal_outcome_relation_payload_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use core_test_support::responses;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_observer_endpoint.rs"]
mod endpoint;
#[path = "support/native_capture_driver_host.rs"]
mod host;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;

async fn mount_response(server: &wiremock::MockServer, label: &str) -> responses::ResponseMock {
    responses::mount_sse_once(
        server,
        responses::sse(vec![
            responses::ev_response_created(label),
            responses::ev_message_item_added(label, ""),
            responses::ev_output_text_delta("physical durable-capture qualification"),
            responses::ev_assistant_message(label, "physical durable-capture qualification"),
            responses::ev_completed(label),
        ]),
    )
    .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let first = mount_response(&server, "durable-first").await;
    let mut host = host::DriverHost::start(&server.uri()).await?;
    let journal = host.root.path().join("durable-native.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Censored);
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer"),
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_secs(5),
    )?;
    let first_id = host.request().admission.request_id;
    let result = host
        .driver
        .run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert!(result.output.succeeded());
    let NativeDurableCaptureV1::KnownCommit {
        attempt_id,
        recovery,
    } = result.capture
    else {
        return Err("first actual durable capture did not receive a known commit".into());
    };
    let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append) = *recovery else {
        return Err("first durable capture did not receive witness ACK".into());
    };
    let saved = control
        .native_capture_record(&first_id)?
        .ok_or("durable attempt")?
        .clone();
    assert_eq!(saved.request.attempt_id, attempt_id);
    assert!(saved.response.is_some());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    let before = host.records().await?;
    assert_eq!(before.len(), 2);
    assert_eq!(append.event_digest, before[1].event_digest);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &before[1].event else {
        return Err("expected censored Outcome".into());
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);

    // Destroy caller objects and close the actual file owner. The independent
    // endpoint can be absent: a complete saved intent needs only exact history.
    drop(learning);
    drop(control);
    endpoint.stop().await?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    assert_eq!(control.native_capture_record(&first_id)?, Some(&saved));
    let recovered = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(5),
    )?;
    let status = recovered
        .reconcile_capture(&mut control, &first_id, &CancellationToken::new())
        .await;
    let NativeDurableCaptureV1::HistoricalOutcomeReceipt {
        attempt_id: restored,
        recovery,
    } = status
    else {
        return Err(
            "reopened caller did not recover exact history without an Observer connection".into(),
        );
    };
    assert_eq!(restored, attempt_id);
    let SharedTerminalRuntimeRecoveryV1::HistoricalAppend(receipt) = *recovery else {
        return Err("wrong historical recovery kind".into());
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(receipt.append.event_digest, append.event_digest);
    assert_eq!(
        receipt.ledger_binding_digest.to_string(),
        saved.request.ledger_binding_digest
    );
    assert_eq!(host.records().await?, before);
    assert_eq!(first.requests().len(), 1);
    drop(recovered);

    // A second real physical task obtains a signed Observer response which is
    // persisted independently, but its reply is deliberately held past deadline.
    host.admit_next().await?;
    let second = mount_response(&server, "durable-timeout").await;
    let endpoint_dir = host.root.path().join("observer-timeout");
    let endpoint = endpoint::Endpoint::start(
        &endpoint_dir,
        Arc::clone(&observer),
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_millis(500),
    )?;
    let second_id = host.request().admission.request_id;
    let cancellation = CancellationToken::new();
    let call = host.driver.run_intelligence_with_durable_learning(
        &mut control,
        host.request(),
        Some(&learning),
        &cancellation,
    );
    let persisted = tokio::time::timeout(Duration::from_secs(10), endpoint.saved.notified());
    let (result, persisted) = tokio::join!(call, persisted);
    persisted?;
    let result = result?;
    assert!(result.output.succeeded());
    assert!(matches!(
        result.capture,
        NativeDurableCaptureV1::Pending { .. }
    ));
    let pending = control
        .native_capture_record(&second_id)?
        .ok_or("pending persisted")?
        .clone();
    assert!(pending.response.is_none());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    let before = host.records().await?;
    assert_eq!(before.len(), 3, "timeout must not create an Outcome");
    let physical = control
        .native_record(&second_id)
        .cloned()
        .ok_or("physical terminal")?;
    drop(learning);
    drop(control);
    endpoint.release.notify_one();
    endpoint.stop().await?;

    // Both the caller file owner and the Observer endpoint are reopened. The
    // only remote action is Query of the original attempt; no Submit is sent.
    let endpoint = endpoint::Endpoint::start(
        &endpoint_dir,
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let status = learning
        .reconcile_capture(&mut control, &second_id, &CancellationToken::new())
        .await;
    assert!(matches!(
        status,
        NativeDurableCaptureV1::NoReceiptObserved { .. }
    ));
    let after = control
        .native_capture_record(&second_id)?
        .ok_or("signed intent saved")?
        .clone();
    assert_eq!(after.request, pending.request);
    assert!(after.response.is_some());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    assert_eq!(host.records().await?, before);
    assert_eq!(control.native_record(&second_id), Some(&physical));

    let repeated = host
        .driver
        .run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(repeated.output, result.output);
    assert!(matches!(
        repeated.capture,
        NativeDurableCaptureV1::NoReceiptObserved { .. }
    ));
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(second.requests().len(), 1);
    assert_eq!(host.records().await?, before);

    let wrong_client = endpoint.client(owners::id("another-observer")?)?;
    let wrong = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        wrong_client,
        Duration::from_secs(5),
    )?;
    let rejected = wrong
        .reconcile_capture(&mut control, &second_id, &CancellationToken::new())
        .await;
    assert!(matches!(
        rejected,
        NativeDurableCaptureV1::SignedIntentStored { .. }
    ));
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(host.records().await?, before);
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
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cold_history_preserves_outcome_ack_without_claiming_relation_admission() -> TestResult<()>
{
    let server = responses::start_mock_server().await;
    let physical = mount_response(&server, "durable-history-scope").await;
    let host = host::DriverHost::start(&server.uri()).await?;
    let journal = host.root.path().join("history-scope.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Censored);
    let directory = host.root.path().join("history-observer");
    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_millis(500),
    )?;
    let request_id = host.request().admission.request_id;
    let cancellation = CancellationToken::new();
    let (result, saved) = tokio::join!(
        host.driver.run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &cancellation,
        ),
        tokio::time::timeout(Duration::from_secs(10), endpoint.saved.notified()),
    );
    saved?;
    let result = result?;
    assert!(result.output.succeeded());
    assert!(matches!(
        result.capture,
        NativeDurableCaptureV1::Pending { .. }
    ));
    let pending = control
        .native_capture_record(&request_id)?
        .ok_or("pending attempt")?
        .clone();
    assert!(pending.response.is_none());
    assert_eq!(host.records().await?.len(), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    drop(learning);
    drop(control);
    endpoint.release.notify_one();
    endpoint.stop().await?;

    let path = directory.join(format!("{}.json", pending.request.attempt_id));
    let mut response: NativeObserverResponseV1 = serde_json::from_slice(&std::fs::read(&path)?)?;
    let NativeObserverResponseStateV1::Signed { signed } = response.result else {
        return Err("expected independently saved signed response".into());
    };
    let mut signed = (*signed).into_signed()?;
    // This is the original generic Outcome entry point. It authenticates the
    // exact Outcome, and makes no claim that capture relation admission ran.
    let SharedTerminalRuntimeReplyV1::Append(append) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Outcome {
            predecessor: pending.request.expected_predecessor.parse()?,
            outcome: Box::new(signed.outcome.clone()),
            evidence: Box::new(signed.outcome_evidence.clone()),
        })
        .await?
    else {
        return Err("expected ordinary Outcome acknowledgement".into());
    };
    signed.relation_evidence.signature[0] ^= 1;
    let payload: NativeObserverPayloadV1 = serde_json::from_str(&pending.request.request_json)?;
    let relation =
        native_terminal_outcome_relation_payload_v1(&payload.binding()?, &signed.outcome)?;
    assert!(
        host.signing
            .verifier
            .verify(
                LearningEvidenceRoleV1::Observer,
                &signed.relation_evidence,
                &relation,
                owners::now_ms()?,
            )
            .is_err(),
        "the separate relation is actually invalid"
    );
    response.result = NativeObserverResponseStateV1::Signed {
        signed: Box::new(NativeTerminalSignedOutcomeWireV1::from_signed(&signed)),
    };
    std::fs::write(&path, serde_json::to_vec(&response)?)?;
    let before = host.records().await?;
    assert_eq!(before.len(), 2);

    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    // The deliberately narrow variant preserves the true historical Outcome
    // receipt. It cannot be mistaken for KnownCommit from capture admission.
    let NativeDurableCaptureV1::HistoricalOutcomeReceipt {
        attempt_id,
        recovery,
    } = learning
        .reconcile_capture(&mut control, &request_id, &CancellationToken::new())
        .await
    else {
        return Err("expected only a historical Outcome receipt".into());
    };
    assert_eq!(attempt_id, pending.request.attempt_id);
    let SharedTerminalRuntimeRecoveryV1::HistoricalAppend(receipt) = *recovery else {
        return Err("expected exact historical append fact".into());
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(receipt.append.event_digest, append.event_digest);
    assert_eq!(
        receipt.ledger_binding_digest.to_string(),
        pending.request.ledger_binding_digest
    );
    assert_eq!(host.records().await?, before);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(physical.requests().len(), 1);
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}
