#![cfg(unix)]
//! Cold receipt scope in a separate process from the durable driver fixture.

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

#[path = "support/native_capture_durable_response.rs"]
mod response;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cold_history_preserves_outcome_ack_without_claiming_relation_admission() -> TestResult<()>
{
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "durable-history-scope").await;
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
    let result = result?;
    saved.map_err(|error| {
        format!(
            "Observer did not persist: {error}; {}",
            response::capture_reason(&result.capture)
        )
    })?;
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
    // A trusted usage refinement changes the physical snapshot but not the
    // signed historical request/response. Recovery must not contact the Observer
    // again or append another learning event.
    let stored = control
        .native_capture_record(&request_id)?
        .ok_or("stored historical response")?
        .clone();
    assert!(stored.response.is_some());
    let native = control
        .native_record(&request_id)
        .ok_or("physical record")?
        .clone();
    let mut refined = native.observation.ok_or("terminal observation")?;
    refined.observed_output_tokens = Some(match refined.observed_output_tokens {
        Some(tokens) => tokens.checked_add(1).ok_or("fixture usage overflow")?,
        None => 1,
    });
    control.settle_native(&request_id, refined)?;
    assert!(matches!(
        control.native_capture_record(&request_id),
        Err(codex_hepta_infer_core::durable_control::Error::Conflict)
    ));
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let journal_before = std::fs::read(&journal)?;
    assert_eq!(
        control.historical_native_capture_response_v1(&request_id)?,
        Some(&stored)
    );
    let NativeDurableCaptureV1::HistoricalOutcomeReceipt {
        attempt_id: recovered_attempt,
        recovery: recovered,
    } = learning
        .reconcile_capture(&mut control, &request_id, &CancellationToken::new())
        .await
    else {
        return Err("usage refinement must retain exact historical Outcome recovery".into());
    };
    assert_eq!(recovered_attempt, attempt_id);
    let SharedTerminalRuntimeRecoveryV1::HistoricalAppend(recovered) = *recovered else {
        return Err("expected historical append after usage refinement".into());
    };
    assert_eq!(recovered, receipt);
    assert_eq!(host.records().await?, before);
    assert_eq!(std::fs::read(&journal)?, journal_before);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(physical.requests().len(), 1);
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}
