#![cfg(unix)]
//! The real public daemon and driver with a local independent Observer fixture.
//! This target owns its own process-wide Codex home.
//! Close/reopen covers the caller journal. This is not an entire daemon restart
//! or a claim about live users, independent usefulness, or tool trajectory capture.

use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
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

#[path = "support/native_capture_durable_response.rs"]
mod response;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let first = response::mount_response(&server, "durable-first").await;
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
        .await
        .map_err(|error| format!("first durable driver/capture call failed: {error}"))?;
    assert!(result.output.succeeded());
    let NativeDurableCaptureV1::KnownCommit {
        attempt_id,
        recovery,
    } = result.capture
    else {
        return Err(format!(
            "first durable capture did not commit: {}",
            response::capture_reason(&result.capture)
        )
        .into());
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
    let second = response::mount_response(&server, "durable-timeout").await;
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
    persisted.map_err(|error| {
        let driver_status = match &result {
            Ok(result) => format!(
                "physical_succeeded={}, capture={}",
                result.output.succeeded(),
                response::capture_reason(&result.capture)
            ),
            Err(error) => format!("driver error: {error}"),
        };
        format!(
            "second Observer did not persist within its original 10s limit: {error}; {driver_status}; submits={}; queries={}; observer_calls={}",
            endpoint.submits.load(Ordering::SeqCst),
            endpoint.queries.load(Ordering::SeqCst),
            observer.calls.load(Ordering::SeqCst)
        )
    })?;
    let result =
        result.map_err(|error| format!("second durable driver/capture call failed: {error}"))?;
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
        .await
        .map_err(|error| format!("repeated durable driver/capture call failed: {error}"))?;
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

#[test]
fn later_admission_signs_fresh_evidence_within_the_existing_principal() -> TestResult<()> {
    let directory = tempfile::tempdir()?;
    let now = 100_000;
    let (_writer, signing) = owners::learning(
        &directory.path().join("learning"),
        owners::WitnessMode::Writable,
        now,
    )?;
    let role = codex_hepta_learning_ledger::LearningEvidenceRoleV1::Generator;
    let first = owners::decision("initial-admission")?;
    let first_payload = codex_hepta_learning_ledger::decision_signing_payload_v2(&first)?;
    let first_evidence = signing.sign(role, &first_payload)?;
    signing
        .verifier
        .verify(role, &first_evidence, &first_payload, now)?;

    let admitted_at = now + 30_001;
    assert!(matches!(
        signing
            .verifier
            .verify(role, &first_evidence, &first_payload, admitted_at),
        Err(codex_hepta_learning_ledger::SignedEvidenceError::ValidityWindow)
    ));
    let later = owners::decision("later-admission")?;
    let later_payload = codex_hepta_learning_ledger::decision_signing_payload_v2(&later)?;
    let later_evidence = signing.sign_at(role, &later_payload, admitted_at)?;
    signing
        .verifier
        .verify(role, &later_evidence, &later_payload, admitted_at)?;
    assert_eq!(later_evidence.issued_at, admitted_at);
    assert_eq!(later_evidence.expires_at, signing.principals[0].expires_at);
    assert!(matches!(
        signing
            .verifier
            .verify(role, &first_evidence, &first_payload, admitted_at),
        Err(codex_hepta_learning_ledger::SignedEvidenceError::ValidityWindow)
    ));
    assert!(
        signing
            .verifier
            .verify(
                role,
                &later_evidence,
                &later_payload,
                signing.principals[0].expires_at + 1,
            )
            .is_err()
    );
    Ok(())
}
