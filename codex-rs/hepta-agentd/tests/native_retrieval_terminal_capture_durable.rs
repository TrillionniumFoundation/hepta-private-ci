#![cfg(unix)]
//! Real Worker/Agentd/Observer sockets and journals with a deterministic provider.
//! This verifies capture transport and ownership, not model usefulness or training.
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::SharedTerminalCandidateV1;
use codex_hepta_agentd::SharedTerminalRuntimeRecoveryV1;
use codex_hepta_agentd::decode_native_retrieval_terminal_capture_payload_v2;
use codex_hepta_agentd::native_retrieval_terminal_capture_payload_v2;
use codex_hepta_agentd::native_retrieval_terminal_outcome_relation_payload_v2;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use pretty_assertions::assert_eq;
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

#[path = "support/native_retrieval_candidate_loop_tests.rs"]
mod candidate_loop;

#[path = "support/native_evaluated_retrieval_candidate_loop_tests.rs"]
mod evaluated_candidate_loop;

#[path = "support/native_same_domain_rank_loop.rs"]
mod same_domain_candidate_loop;

#[path = "support/native_capture_evaluated_ranker.rs"]
mod evaluated_ranker;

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

#[path = "support/native_objective_product_path_tests.rs"]
mod objective_product_path;

fn now_pair() -> TestResult<(u64, u64)> {
    let elapsed = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?;
    Ok((
        u64::try_from(elapsed.as_millis())?,
        u64::try_from(elapsed.as_micros())?,
    ))
}

fn ledger_bytes(host: &host::DriverHost) -> TestResult<Vec<Vec<u8>>> {
    [
        "learning/ledger",
        "learning/witness",
        "retrieval-learning/ledger",
        "retrieval-learning/witness",
    ]
    .into_iter()
    .map(|name| std::fs::read(host.root.path().join(name)).map_err(Into::into))
    .collect()
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn retrieval_v2_uses_real_started_owner_and_cold_query_without_replaying_v1() -> TestResult<()>
{
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let first_physical = response::mount_response(&server, "retrieval-v2-old-capture").await;
    let mut host = host::DriverHost::start_with_retrieval(&server.uri()).await?;
    let journal = host.root.path().join("retrieval-capture.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Censored);
    let directory = host.root.path().join("retrieval-observer");
    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let cancellation = CancellationToken::new();

    // An existing ordinary v1 capture remains v1 under the opt-in retrieval API.
    let first = NativeDurableTerminalLearningV1::new(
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
            Some(&first),
            &cancellation,
        )
        .await?;
    assert!(result.output.succeeded());
    assert!(
        matches!(result.capture, NativeDurableCaptureV1::KnownCommit { .. }),
        "{}",
        response::capture_reason(&result.capture)
    );
    let old = control
        .native_capture_record(&first_id)?
        .ok_or("ordinary v1 attempt")?
        .clone();
    let v1: NativeObserverPayloadV1 = serde_json::from_str(&old.request.request_json)?;
    assert_eq!(v1.schema_version, NATIVE_OBSERVER_SCHEMA_V1);
    assert_eq!(serde_json::to_string(&v1)?, old.request.request_json);
    let before = ledger_bytes(&host)?;
    let before_journal = std::fs::read(&journal)?;
    assert!(
        first
            .retained_retrieval_outcome_relation(&control, &first_id, &cancellation,)
            .await
            .is_err()
    );
    let reused = host
        .driver
        .run_intelligence_with_retrieval_durable_learning(
            &mut control,
            host.request(),
            Some(&first),
            &cancellation,
        )
        .await?;
    assert!(reused.output.succeeded());
    assert!(matches!(
        reused.capture,
        NativeDurableCaptureV1::SignedIntentStored { .. }
    ));
    assert_eq!(
        response::capture_reason(&reused.capture),
        "existing attempt is not a retrieval v2 capture"
    );
    assert_eq!(
        control
            .native_capture_record(&first_id)?
            .ok_or("retained v1")?,
        &old
    );
    assert_eq!(std::fs::read(&journal)?, before_journal);
    assert_eq!(ledger_bytes(&host)?, before);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(first_physical.requests().len(), 1);
    drop(first);

    let second_physical = response::mount_response(&server, "retrieval-v2-real-terminal").await;
    host.admit_named("capture-retrieval-v2").await?;
    let second = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_secs(5),
    )?;
    let second_id = host.request().admission.request_id;
    let result = host
        .driver
        .run_intelligence_with_retrieval_durable_learning(
            &mut control,
            host.request(),
            Some(&second),
            &cancellation,
        )
        .await?;
    assert!(result.output.succeeded());
    let NativeDurableCaptureV1::KnownCommit { recovery, .. } = result.capture else {
        return Err(format!(
            "expected v2 append: {}",
            response::capture_reason(&result.capture)
        )
        .into());
    };
    let SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(append) = *recovery else {
        return Err("v2 fixture requires actual witness acknowledgement".into());
    };
    let captured = control
        .native_capture_record(&second_id)?
        .ok_or("v2 capture")?
        .clone();
    assert!(captured.response.is_some());
    let wire: NativeRetrievalObserverPayloadV2 =
        serde_json::from_str(&captured.request.request_json)?;
    assert_eq!(wire.schema_version, NATIVE_RETRIEVAL_OBSERVER_SCHEMA_V2);
    assert_eq!(serde_json::to_string(&wire)?, captured.request.request_json);
    let binding = wire.binding()?;
    assert_eq!(
        native_retrieval_terminal_capture_payload_v2(&binding)?,
        wire.binding_bytes
    );
    assert_eq!(
        decode_native_retrieval_terminal_capture_payload_v2(&wire.binding_bytes)?,
        binding
    );
    assert_ne!(
        binding.learning_ledger_binding_digest.to_string(),
        binding.retrieval.selector.ledger_binding_digest
    );
    assert!(binding.retrieval.selector.context_exposed);
    assert_eq!(
        binding
            .retrieval
            .selector
            .published_context_digest
            .as_deref(),
        Some(binding.native_use.owner_context_digest.as_str())
    );
    let record = control
        .native_record(&second_id)
        .ok_or("actual private native record")?;
    assert_eq!(
        native_capture_record_digest_v1(record)?.to_string(),
        binding.native_use.physical_record_digest
    );
    let native = control.current_native_retrieval_assignment_terminal(
        &second_id,
        binding.native_use.physical_record_digest.parse()?,
        binding.native_use.selector_binding_digest.parse()?,
    )?;
    assert_eq!(
        native.binding_digest().to_string(),
        binding.native_use.selector_binding_digest
    );
    assert_eq!(
        native.dispatch_revision(),
        binding.native_use.dispatch_revision
    );
    assert_eq!(
        native.terminal().started_revision(),
        binding.native_use.started_revision
    );
    assert_eq!(
        native.terminal().record().revision,
        binding.native_use.terminal_revision
    );
    assert!(binding.native_use.dispatch_revision < binding.native_use.started_revision);
    assert!(binding.native_use.started_revision < binding.native_use.terminal_revision);
    let dispatch = record.dispatch.as_ref().ok_or("actual dispatch")?;
    assert_eq!(
        dispatch.owner_context_digest.as_deref(),
        Some(binding.native_use.owner_context_digest.as_str())
    );
    assert_eq!(
        dispatch.context_digest,
        binding.native_use.additional_context_digest
    );
    assert_eq!(
        binding.terminal.observation.context_digest.to_string(),
        host.intelligence.context_digest
    );
    assert_ne!(
        binding.terminal.observation.context_digest.to_string(),
        binding.native_use.owner_context_digest
    );
    let returned: NativeObserverResponseV1 =
        serde_json::from_str(&captured.response.as_ref().ok_or("response")?.response_json)?;
    let NativeObserverResponseStateV1::Signed { signed } = returned.result else {
        return Err("expected signed v2 response".into());
    };
    let signed = (*signed).into_signed()?;
    assert_eq!(signed.outcome.value, None);
    assert_eq!(signed.outcome.observed_at, None);
    assert_eq!(
        signed.outcome.support_digest,
        Digest32::of_bytes(&wire.binding_bytes)
    );
    let relation =
        native_retrieval_terminal_outcome_relation_payload_v2(&binding, &signed.outcome)?;
    host.signing.verifier.verify(
        LearningEvidenceRoleV1::Observer,
        &signed.relation_evidence,
        &relation,
        owners::now_ms()?,
    )?;
    let mut forged = wire.clone();
    forged.native_record_digest = owners::digest("other-physical-record").to_string();
    assert!(forged.binding().is_err());
    let mut bytes = wire.binding_bytes.clone();
    bytes[0] ^= 1;
    assert!(decode_native_retrieval_terminal_capture_payload_v2(&bytes).is_err());
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 2);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    assert_eq!(first_physical.requests().len(), 1);
    assert_eq!(second_physical.requests().len(), 1);
    assert_eq!(host.records().await?.len(), 4);

    // A cold native journal can recover only the exact historical receipt.
    let before = ledger_bytes(&host)?;
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let NativeDurableCaptureV1::HistoricalOutcomeReceipt { recovery, .. } = second
        .reconcile_capture(&mut control, &second_id, &cancellation)
        .await
    else {
        return Err("expected historical v2 Outcome receipt".into());
    };
    let SharedTerminalRuntimeRecoveryV1::HistoricalAppend(history) = *recovery else {
        return Err("expected historical append fact".into());
    };
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(history.append.event_digest, append.event_digest);
    assert_eq!(
        history.ledger_binding_digest,
        binding.learning_ledger_binding_digest
    );
    assert_eq!(ledger_bytes(&host)?, before);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 2);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 2);
    drop(second);
    endpoint.stop().await?;

    // The independent Observer persisted a v2 response but the client timed out.
    // Reopen performs one Query, retains those exact bytes, and never appends.
    let third_physical = response::mount_response(&server, "retrieval-v2-query-only").await;
    host.admit_named("capture-retrieval-v2-pending").await?;
    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let pending_learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client.clone(),
        Duration::from_millis(500),
    )?;
    let third_id = host.request().admission.request_id;
    let (result, saved) = tokio::join!(
        host.driver
            .run_intelligence_with_retrieval_durable_learning(
                &mut control,
                host.request(),
                Some(&pending_learning),
                &cancellation,
            ),
        tokio::time::timeout(Duration::from_secs(10), endpoint.saved.notified()),
    );
    let result = result?;
    saved.map_err(|error| {
        format!(
            "v2 Observer persistence: {error}; {}",
            response::capture_reason(&result.capture)
        )
    })?;
    assert!(result.output.succeeded());
    assert!(matches!(
        result.capture,
        NativeDurableCaptureV1::Pending { .. }
    ));
    let pending = control
        .native_capture_record(&third_id)?
        .ok_or("pending v2")?
        .clone();
    assert!(pending.response.is_none());
    assert!(
        pending_learning
            .retained_retrieval_outcome_relation(&control, &third_id, &cancellation,)
            .await
            .is_err()
    );
    let pending_wire: NativeRetrievalObserverPayloadV2 =
        serde_json::from_str(&pending.request.request_json)?;
    pending_wire.binding()?;
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 3);
    assert_eq!(host.records().await?.len(), 5);
    let before = ledger_bytes(&host)?;
    let stored = std::fs::read(directory.join(format!("{}.json", pending.request.attempt_id)))?;
    drop(pending_learning);
    drop(control);
    endpoint.release.notify_one();
    endpoint.stop().await?;

    let endpoint = endpoint::Endpoint::start(
        &directory,
        Arc::clone(&observer),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let reopened = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        host.policy.clone(),
        host.original.clone(),
        client,
        Duration::from_secs(5),
    )?;
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let reconciled = reopened
        .reconcile_capture(&mut control, &third_id, &cancellation)
        .await;
    assert!(
        matches!(reconciled, NativeDurableCaptureV1::NoReceiptObserved { .. }),
        "{}",
        response::capture_reason(&reconciled)
    );
    let response = control
        .native_capture_record(&third_id)?
        .ok_or("queried attempt")?
        .response
        .as_ref()
        .ok_or("durable queried response")?;
    assert_eq!(response.response_json.as_bytes(), stored.as_slice());
    // A retained signature without a committed Outcome is not a training input.
    assert!(
        reopened
            .retained_retrieval_outcome_relation(&control, &third_id, &cancellation,)
            .await
            .is_err()
    );
    assert_eq!(ledger_bytes(&host)?, before);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 3);
    assert_eq!(first_physical.requests().len(), 1);
    assert_eq!(second_physical.requests().len(), 1);
    assert_eq!(third_physical.requests().len(), 1);
    let again = reopened
        .reconcile_capture(&mut control, &third_id, &cancellation)
        .await;
    assert!(matches!(
        again,
        NativeDurableCaptureV1::NoReceiptObserved { .. }
    ));
    assert_eq!(endpoint.queries.load(Ordering::SeqCst), 1);
    assert_eq!(ledger_bytes(&host)?, before);
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}
