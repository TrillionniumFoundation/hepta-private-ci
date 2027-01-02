#![cfg(unix)]
//! The real public daemon and driver with a local independent Observer fixture.
//! This target owns its own process-wide Codex home.
//! The original cases reopen the caller journal. The opt-in process test
//! starts a fresh daemon with the original witnessed files and a new local grant.
//! These fixtures establish neither outside adoption nor independent usefulness.

use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::AppendDisposition;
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
pub mod host;
#[path = "support/native_objective_product_evaluation.rs"]
mod objective_evaluation;
#[path = "support/native_objective_product_inputs.rs"]
mod objective_inputs;
#[path = "support/native_objective_product_memory.rs"]
mod objective_memory;
#[path = "support/native_objective_product_owner.rs"]
mod objective_owner;
#[path = "support/native_objective_product_policy.rs"]
mod objective_policy;
#[path = "support/native_objective_product_source.rs"]
mod objective_source;
#[path = "support/native_capture_observer.rs"]
pub mod observer;
#[path = "support/native_capture_original.rs"]
mod original;
#[path = "../src/native_terminal_owners_test_support.rs"]
pub mod owners;

#[path = "support/native_capture_process_tests.rs"]
mod process;
#[path = "support/native_capture_durable_response.rs"]
mod response;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_driver_journals_before_observer_and_cold_recovery_never_resubmits_or_appends()
-> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(run_fixture(Continuation::Timeout))
        .await
}

enum Continuation {
    Timeout,
    Plain,
    Captured,
    Origin,
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn reopened_outcome_reference_reaches_plain_turn_without_new_capture() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(run_fixture(Continuation::Plain))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn reopened_outcome_precedes_next_admission_and_captured_turn() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(run_fixture(Continuation::Captured))
        .await
}

async fn run_fixture(next: Continuation) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    if !matches!(next, Continuation::Timeout) {
        let url = server.uri();
        let address: std::net::SocketAddr = url
            .strip_prefix("http://")
            .ok_or("unexpected fixture URL")?
            .trim_end_matches('/')
            .parse()?;
        assert!(address.ip().is_loopback());
    }
    let first = response::mount_response(&server, "durable-first").await;
    let mut host = if matches!(next, Continuation::Origin) {
        Box::pin(process::start_origin(&server.uri()))
            .await
            .map_err(|error| format!("durable capture fixture startup: {error}"))?
    } else {
        host::DriverHost::start(&server.uri())
            .await
            .map_err(|error| format!("durable capture fixture startup: {error}"))?
    };
    let journal = host.root.path().join("durable-native.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Censored);
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer"),
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let first_id = host.request().admission.request_id;
    let original_path = host.root.path().join("original-decision.json");
    let pin = original::freeze(&original_path, &first_id, &host.original)?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_secs(5),
    )?;

    let result = host
        .driver
        .run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await
        .map_err(|error| format!("first durable physical capture: {error}"))?;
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
    assert_eq!(
        outcome.terminality,
        codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality::Censored
    );

    // Destroy caller objects and close the actual file owner. The independent
    // endpoint can be absent: a complete saved intent needs only exact history.
    drop(learning);
    drop(control);
    drop(host.original);
    endpoint.stop().await?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    assert_eq!(control.native_capture_record(&first_id)?, Some(&saved));
    // Cold recovery needs the original ports and journal, without rebuilding
    // a live source policy or Decision for an already captured operation.
    let recovered = NativeDurableCaptureRecoveryV1::new(
        host.handle.clone(),
        client.clone(),
        Duration::from_secs(/*secs*/ 5),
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
    // The cold recovery above finishes before the original Decision is reloaded.
    // The separate read-only projection additionally binds that original Decision.
    host.original = original::read(&original_path, &first_id, pin)?;
    let history_reader = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(/*secs*/ 5),
    )?;
    let snapshot_bytes = [
        journal.clone(),
        host.root.path().join("learning/ledger"),
        host.root.path().join("learning/witness"),
        original_path.clone(),
    ];
    let capture_bytes = || -> TestResult<Vec<Vec<u8>>> {
        Ok(snapshot_bytes
            .iter()
            .map(std::fs::read)
            .collect::<std::io::Result<_>>()?)
    };
    let unchanged = capture_bytes()?;
    for _ in 0..2 {
        let pair = history_reader
            .saved_history_pair(&control, &first_id, &CancellationToken::new())
            .await?;
        let Some(
            [
                SharedTerminalRuntimeRecoveryV1::HistoricalAppend(decision),
                SharedTerminalRuntimeRecoveryV1::HistoricalAppend(outcome),
            ],
        ) = pair
        else {
            return Err("missing physical request history pair".into());
        };
        assert_eq!(decision.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(decision.witness, receipt.witness);
        assert_eq!(
            decision.ledger_binding_digest,
            receipt.ledger_binding_digest
        );
        assert_eq!(decision.append.sequence, before[0].sequence);
        assert_eq!(decision.append.event_digest, before[0].event_digest);
        assert_eq!(decision.append.chain_digest, before[0].chain_digest);
        assert_eq!(outcome, receipt);
        assert_eq!(control.native_capture_record(&first_id)?, Some(&saved));
        assert!(
            capture_bytes()? == unchanged,
            "read-only handoff changed durable bytes"
        );
    }
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    eprintln!(
        "B04_SAVED_HISTORY physical=1 original_reloaded=true reads=2 decision=true outcome=censored observer_stopped=true files_unchanged=true"
    );
    assert_eq!(host.records().await?, before);
    assert_eq!(first.requests().len(), 1);
    if matches!(next, Continuation::Origin) {
        drop(control);
        drop(history_reader);
        drop(recovered);
        return process::preserve(host, first_id, pin, append.event_digest).await;
    }
    if !matches!(next, Continuation::Timeout) {
        // Only this synthetic, local qualification carries a prior event reference.
        // A censored observation is neither a reward nor permission for the next turn.
        let reference = history_reader
            .saved_outcome_event_digest(&control, &first_id, &CancellationToken::new())
            .await?
            .ok_or("missing witnessed Outcome reference")?;
        let prompt = format!(
            "Return the qualification response. Prior local observation {reference} was censored."
        );
        assert!(capture_bytes()? == unchanged);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
        // Retain the full receipt as an independent test oracle for the new projection.
        let Some(
            [
                SharedTerminalRuntimeRecoveryV1::HistoricalAppend(_),
                SharedTerminalRuntimeRecoveryV1::HistoricalAppend(origin),
            ],
        ) = history_reader
            .saved_history_pair(&control, &first_id, &CancellationToken::new())
            .await?
        else {
            return Err("missing reopened origin".into());
        };
        assert_eq!(origin, receipt);
        assert_eq!(origin.append.chain_digest, before[1].chain_digest);
        assert_eq!(reference, origin.append.event_digest);
        let second = response::mount_response(&server, "durable-next").await;
        let (id, answer, mode) = if matches!(next, Continuation::Plain) {
            // Same ordinary driver entry as SelectedInput::submit. No Intelligence
            // Decision or Observer is attached to this independent plain request.
            let id = "capture-plain-next.physical".to_owned();
            let output = host
                .driver
                .run(
                    &mut control,
                    NativeAdmission {
                        request_id: id.clone(),
                        maximum_in_flight: 1,
                    },
                    prompt.clone(),
                    /*context_query*/ None,
                    &CancellationToken::new(),
                )
                .await?;
            assert!(control.native_capture_record(&id)?.is_none());
            assert_eq!(host.records().await?, before);
            assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
            (id, output, "plain")
        } else {
            // The existing qualification Generator must still admit its own new
            // Decision and attach the Agentd context before the next physical turn.
            host.admit_next().await?;
            assert_eq!(host.original.predecessor, origin.append.chain_digest);
            let mut request = host.request();
            let id = request.admission.request_id.clone();
            request.prompt.clone_from(&prompt);
            let path = host.root.path().join("next-decision.json");
            let pin = original::freeze(&path, &id, &host.original)?;
            let endpoint = endpoint::Endpoint::start(
                &host.root.path().join("observer-next"),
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
            let result = host
                .driver
                .run_intelligence_with_durable_learning(
                    &mut control,
                    request,
                    Some(&learning),
                    &CancellationToken::new(),
                )
                .await?;
            let NativeDurableCaptureV1::KnownCommit { recovery, .. } = result.capture else {
                return Err("next capture did not commit".into());
            };
            let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(ack) = *recovery else {
                return Err("missing next acknowledgement".into());
            };
            assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
            assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
            assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
            endpoint.stop().await?;
            let after = host.records().await?;
            assert_eq!(after.len(), 4);
            assert_eq!(&after[..2], before.as_slice());
            let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &after[3].event else {
                return Err("missing next Outcome".into());
            };
            assert_eq!(outcome.value, None);
            assert_eq!(outcome.observed_at, None);
            assert_eq!(
                outcome.terminality,
                codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality::Censored
            );
            assert_eq!(ack.event_digest, after[3].event_digest);

            drop(learning);
            drop(host.original);
            drop(control);
            host.original = original::read(&path, &id, pin)?;
            control = DurableInferenceControl::open(&journal, 8)?;
            let verify = NativeDurableTerminalLearningV1::new(
                host.handle.clone(),
                host.policy.clone(),
                host.original.clone(),
                client,
                Duration::from_secs(5),
            )?;
            let Some(
                [
                    SharedTerminalRuntimeRecoveryV1::HistoricalAppend(decision),
                    SharedTerminalRuntimeRecoveryV1::HistoricalAppend(outcome),
                ],
            ) = verify
                .saved_history_pair(&control, &id, &CancellationToken::new())
                .await?
            else {
                return Err("missing next history".into());
            };
            assert_eq!(decision.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(outcome.state, HistoricalAppendStateV1::WitnessAcknowledged);
            assert_eq!(decision.ledger_binding_digest, origin.ledger_binding_digest);
            assert_eq!(decision.append.event_digest, after[2].event_digest);
            // The original write and its historical lookup identify the same
            // record. Only the original call appended it.
            assert_eq!(ack.disposition, AppendDisposition::Appended);
            assert_eq!(
                outcome.append.disposition,
                AppendDisposition::IdempotentReplay
            );
            assert_eq!(outcome.append.sequence, ack.sequence);
            assert_eq!(outcome.append.event_digest, ack.event_digest);
            assert_eq!(outcome.append.chain_digest, ack.chain_digest);
            assert_eq!(ack.sequence, after[3].sequence);
            assert_eq!(ack.chain_digest, after[3].chain_digest);
            assert_eq!(
                decision.append.disposition,
                AppendDisposition::IdempotentReplay
            );
            assert_eq!(decision.append.sequence, after[2].sequence);
            assert_eq!(decision.append.chain_digest, after[2].chain_digest);
            assert_eq!(host.records().await?, after);
            (id, result.output, "captured")
        };
        assert_ne!(id, first_id);
        assert!(answer.succeeded());
        let stored = control
            .native_record(&id)
            .ok_or("missing next turn")?
            .clone();
        assert_eq!(stored.observation.as_ref(), Some(&answer));
        assert!(
            stored
                .dispatch
                .as_ref()
                .and_then(|d| d.codex_authority_witness_sha256.as_ref())
                .is_some_and(|s| s.len() == 64)
        );
        let bytes = std::fs::read(&journal)?;
        drop(control);
        let reopened = DurableInferenceControl::open(&journal, 8)?;
        assert_eq!(reopened.native_record(&id), Some(&stored));
        assert_eq!(reopened.native_capture_record(&first_id)?, Some(&saved));
        // Read the original reference even after another admitted run has
        // advanced the ledger frontier in the captured branch.
        let stable = capture_bytes()?;
        assert_eq!(
            history_reader
                .saved_outcome_event_digest(&reopened, &first_id, &CancellationToken::new())
                .await?,
            Some(reference)
        );
        assert!(capture_bytes()? == stable);
        assert!(std::fs::read(&journal)? == bytes);
        assert_eq!(first.requests().len(), 1);
        assert_eq!(second.requests().len(), 1);
        assert!(
            second
                .single_request()
                .message_input_texts("user")
                .iter()
                .any(|s| s.contains(&prompt))
        );
        assert_eq!(
            server
                .received_requests()
                .await
                .unwrap_or_default()
                .iter()
                .filter(|r| r.url.path().ends_with("/responses"))
                .count(),
            2
        );
        eprintln!(
            "B04_OUTCOME_REFERENCE next={mode} witnessed=true reopened=true files_unchanged=true"
        );
        eprintln!(
            "B04_OBSERVER_HANDOFF next={mode} physical=2 previous=censored reference_in_user_input=true journal_reopened=true"
        );
        host.shutdown().await;
        return Ok(());
    }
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
    persisted.map_err(|error| format!("second durable observer persistence wait: {error}"))?;
    let result = result.map_err(|error| format!("second durable physical capture: {error}"))?;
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
    assert!(
        learning
            .saved_history_pair(&control, &second_id, &CancellationToken::new())
            .await?
            .is_none()
    );
    assert!(
        learning
            .saved_outcome_event_digest(&control, &second_id, &CancellationToken::new())
            .await?
            .is_none()
    );
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(control.native_capture_record(&second_id)?, Some(&pending));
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
    let recovery = NativeDurableCaptureRecoveryV1::new(
        host.handle.clone(),
        client.clone(),
        Duration::from_secs(5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let status = recovery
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
    // Cold recovery above needs no live Decision. Only the separate read-only
    // projection below reloads its original Decision binding.
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(/*secs*/ 5),
    )?;
    assert!(
        learning
            .saved_history_pair(&control, &second_id, &CancellationToken::new())
            .await?
            .is_none()
    );
    assert!(
        learning
            .saved_outcome_event_digest(&control, &second_id, &CancellationToken::new())
            .await?
            .is_none()
    );
    assert_eq!(control.native_capture_record(&second_id)?, Some(&after));
    eprintln!("B04_OUTCOME_REFERENCE pending=absent signed_without_append=absent");
    eprintln!("B04_SAVED_HISTORY pending_read=absent signed_without_append=absent");
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    assert_eq!(host.records().await?, before);
    assert_eq!(control.native_record(&second_id), Some(&physical));

    // Reuse the same read-only projection adapter for the exact replay.
    let repeated = host
        .driver
        .run_intelligence_with_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await
        .map_err(|error| format!("durable capture exact replay: {error}"))?;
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
    let wrong = NativeDurableCaptureRecoveryV1::new(
        host.handle.clone(),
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
