#![cfg(unix)]
//! Real typed delivery and explicit censored Outcome capture through the original
//! Agentd/App Server, Memory, native journal, Observer, and learning writer.
//! Controlled Responses establishes custody only, without model quality claims.
use codex_hepta_agentd::native_typed_retrieval_capture_payload_v3;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::MAX_CAPTURE_REQUEST_BYTES_V1;
use codex_hepta_infer_core::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
use codex_hepta_infer_core::durable_control::capture::native_capture_request_v1;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "support/native_retrieval_physical_context.rs"]
mod context;
#[path = "support/native_retrieval_process_descriptors.rs"]
mod descriptors;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_retrieval_physical_host.rs"]
mod host;
#[path = "support/native_typed_retrieval_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn original_typed_turn_captures_one_censored_outcome_and_cold_history_never_reappends()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("typed-capture"),
            responses::ev_message_item_added("typed-capture", ""),
            responses::ev_output_text_delta("original lemon context was delivered"),
            responses::ev_assistant_message(
                "typed-capture",
                "original lemon context was delivered",
            ),
            responses::ev_completed("typed-capture"),
        ]),
    )
    .await;
    let host = host::PhysicalHost::start(&server.uri()).await?;
    let journal = host
        .root
        .path()
        .canonicalize()?
        .join("typed-native.journal");
    let mut control = DurableInferenceControl::open(&journal, 8)?;
    let cancellation = CancellationToken::new();
    let native_id = "typed-outcome.native";
    let original = host
        .driver
        .read_native_retrieval_v1(
            &mut control,
            NativeAdmission {
                request_id: native_id.into(),
                maximum_in_flight: 1,
            },
            "Answer from the original lemon memory.",
            host.input.clone(),
            tokio::time::Instant::now() + Duration::from_secs(30),
            &cancellation,
        )
        .await?;
    let completed = host
        .driver
        .continue_native_retrieval_v1(
            &mut control,
            original,
            "Answer from the original lemon memory.".into(),
        )
        .await?;
    assert!(completed.output().succeeded(), "{:?}", completed.output());
    let initial = completed.observation().reply().clone();
    let prepared = completed
        .prepared()
        .ok_or("original typed preparation")?
        .clone();
    let dispatch_revision = prepared.dispatch_revision();
    let terminal = control
        .native_record(native_id)
        .ok_or("original native record")?
        .clone();
    let physical = host
        .capture
        .get(native_id)?
        .ok_or("original live physical capture")?;
    assert_eq!(prepared.input().turn_payload, physical.request_payload());
    assert_eq!(host.records().await?.len(), 2);
    let before_capture = context::learning_bytes(host.root.path())?;
    assert!(control.native_capture_record(native_id)?.is_none());
    assert_eq!(response.requests().len(), 1);
    drop(completed);

    let source = host.context.grant_replay().await?;
    let observer = observer::Observer::start(
        host.root.path(),
        Arc::clone(&host.capture),
        Arc::clone(&host.signing),
        host.original.clone(),
        source.clone(),
    )?;
    let learning = NativeDurableTerminalLearningV1::new(
        host.handle.clone(),
        source.policy_id().clone(),
        host.original.clone(),
        UnixNativeTerminalObserverV1::new(observer.config.clone())?,
        Duration::from_secs(5),
    )?;
    let cancelled = CancellationToken::new();
    cancelled.cancel();
    let no_attempt = host
        .driver
        .capture_native_typed_retrieval_terminal_v3(&mut control, native_id, &learning, &cancelled)
        .await;
    assert!(
        matches!(no_attempt, NativeDurableCaptureV1::NoAttempt { .. }),
        "{no_attempt:?}"
    );
    assert!(control.native_capture_record(native_id)?.is_none());
    assert_eq!(context::learning_bytes(host.root.path())?, before_capture);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 0);

    let captured = host
        .driver
        .capture_native_typed_retrieval_terminal_v3(
            &mut control,
            native_id,
            &learning,
            &cancellation,
        )
        .await;
    assert!(
        matches!(captured, NativeDurableCaptureV1::KnownCommit { .. }),
        "{captured:?}"
    );
    let records = host.records().await?;
    assert_eq!(records.len(), 3);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[2].event else {
        return Err("original owner did not append Outcome".into());
    };
    assert_eq!(outcome.value, None);
    assert_eq!(
        outcome.terminality,
        AuthenticatedOutcomeTerminality::Censored
    );
    let capture = control
        .native_capture_record(native_id)?
        .ok_or("durable original capture")?
        .clone();
    assert!(capture.response.is_some());
    let payload: NativeTypedRetrievalObserverPayloadV3 =
        serde_json::from_str(&capture.request.request_json)?;
    let binding = payload.binding()?;
    let NativeRetrievalReplyV1::Initial(initial) = initial else {
        return Err("original ACK lost".into());
    };
    assert_eq!(binding.input.retrieval, initial.learning);
    assert_eq!(
        binding.input.native_use.dispatch_revision,
        dispatch_revision
    );
    assert_eq!(
        binding.input.native_use.turn_payload_digest,
        Digest32::of_bytes(physical.request_payload()).to_string()
    );
    assert_ne!(
        binding.input.native_use.turn_payload_digest,
        binding
            .terminal
            .observation
            .codex_request_digest
            .to_string()
    );
    assert_eq!(outcome.support_digest, binding.outcome_support_digest()?);
    assert_eq!(control.native_record(native_id), Some(&terminal));
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(response.requests().len(), 1);

    // A changed payload claim remains canonical wire data but cannot match the
    // independent original process-local observation, so no authority runs.
    let mut forged_binding = binding.clone();
    forged_binding.input.native_use.turn_payload_digest =
        owners::digest("different-turn-payload").to_string();
    let mut forged_payload = payload.clone();
    forged_payload.binding_payload =
        String::from_utf8(native_typed_retrieval_capture_payload_v3(&forged_binding)?)?;
    let forged = native_capture_request_v1(
        &terminal,
        binding.learning_ledger_binding_digest,
        observer.client.endpoint_digest(),
        payload.expected_predecessor.parse()?,
        serde_json::to_string(&forged_payload)?,
    )?;
    // Exercise the listener's public bounded wire protocol without exposing the
    // production client's private submit method for a negative fixture probe.
    let refusal = tokio::time::timeout(Duration::from_secs(5), async {
        let request = NativeObserverRequestV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            operation: NativeObserverOperationV1::Submit,
            attempt_id: forged.attempt_id.clone(),
            request_digest: forged.request_digest.clone(),
            request_json: Some(forged.request_json.clone()),
        };
        let bytes = serde_json::to_vec(&request)?;
        assert!(!bytes.is_empty() && bytes.len() <= MAX_CAPTURE_REQUEST_BYTES_V1 * 6 + 4096);
        let mut stream = tokio::net::UnixStream::connect(&observer.config.socket).await?;
        assert_eq!(stream.peer_cred()?.uid(), observer.config.uid);
        stream
            .write_all(&u32::try_from(bytes.len())?.to_be_bytes())
            .await?;
        stream.write_all(&bytes).await?;
        stream.flush().await?;
        let mut prefix = [0_u8; 4];
        stream.read_exact(&mut prefix).await?;
        let size = usize::try_from(u32::from_be_bytes(prefix))?;
        assert!(size > 0 && size <= MAX_CAPTURE_RESPONSE_BYTES_V1);
        let mut response = vec![0; size];
        stream.read_exact(&mut response).await?;
        assert_eq!(stream.peer_cred()?.uid(), observer.config.uid);
        Ok::<NativeObserverResponseV1, Box<dyn std::error::Error + Send + Sync>>(
            serde_json::from_slice(&response)?,
        )
    })
    .await??;
    assert_eq!(
        refusal,
        NativeObserverResponseV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            attempt_id: forged.attempt_id.clone(),
            request_digest: forged.request_digest.clone(),
            result: NativeObserverResponseStateV1::Refused {
                reason: "typed capture differs from original observed Context bytes".into(),
            },
        }
    );
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(host.records().await?, records);

    // This recovery has a retained response. Missing-response reconciliation
    // may record the original Query response in the local capture journal.
    let native_bytes = std::fs::read(&journal)?;
    let ledger_bytes = context::learning_bytes(host.root.path())?;
    let observer_bytes = std::fs::read(host.root.path().join("observer.attempts"))?;
    host.capture.take(native_id)?;
    host.context.revoke_replay(&source).await?;
    drop(learning);
    drop(control);
    let mut cold = DurableInferenceControl::open(&journal, 8)?;
    let recovered = cold
        .native_retrieval_prepared_dispatch_v1(native_id)?
        .ok_or("cold preparation")?;
    assert_eq!(recovered.dispatch_revision(), dispatch_revision);
    assert_eq!(recovered.input(), prepared.input());
    assert_eq!(recovered.current(), &terminal);
    let recovery = NativeDurableCaptureRecoveryV1::new(
        host.handle.clone(),
        UnixNativeTerminalObserverV1::new(observer.config.clone())?,
        Duration::from_secs(5),
    )?;
    let before_context_reads = host.context.calls.load(Ordering::SeqCst);
    for _ in 0..2 {
        let historical = recovery
            .reconcile_capture(&mut cold, native_id, &cancellation)
            .await;
        assert!(
            matches!(
                historical,
                NativeDurableCaptureV1::HistoricalOutcomeReceipt { .. }
            ),
            "{historical:?}"
        );
        assert_eq!(std::fs::read(&journal)?, native_bytes);
        assert_eq!(context::learning_bytes(host.root.path())?, ledger_bytes);
        assert_eq!(host.records().await?, records);
    }
    assert_eq!(
        std::fs::read(host.root.path().join("observer.attempts"))?,
        observer_bytes
    );
    assert_eq!(cold.native_capture_record(native_id)?, Some(&capture));
    assert_eq!(
        host.context.calls.load(Ordering::SeqCst),
        before_context_reads
    );
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(response.requests().len(), 1);
    assert_eq!(
        server
            .received_requests()
            .await
            .unwrap_or_default()
            .iter()
            .filter(|request| request.url.path().ends_with("/responses"))
            .count(),
        1
    );
    observer.shutdown().await?;
    host.shutdown().await?;
    Ok(())
}
