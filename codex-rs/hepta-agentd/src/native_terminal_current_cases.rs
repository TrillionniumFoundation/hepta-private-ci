//! Real owner/Memory/signature fixtures; numerical labels are qualification data.
use super::super::*;
use crate::NativeTerminalAppendIntentV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedNativeTerminalOutcomeV1;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_types::FixedQ32;

#[path = "native_terminal_capture_test_support.rs"]
mod support;
use super::support::digest;
use super::support::id;
use support::Capture;

async fn commit(
    capture: &Capture,
    terminality: OutcomeTerminalityV1,
    expires_at: u64,
) -> (NativeCurrentTerminalRequestV1, AppendReceipt) {
    commit_with_windows(capture, terminality, expires_at, expires_at).await
}

async fn commit_with_windows(
    capture: &Capture,
    terminality: OutcomeTerminalityV1,
    expires_at: u64,
    relation_expires_at: u64,
) -> (NativeCurrentTerminalRequestV1, AppendReceipt) {
    let prepared = capture.prepare().await;
    let mut signed = capture.signed(
        prepared.binding(),
        terminality == OutcomeTerminalityV1::Censored,
        expires_at,
    );
    if terminality == OutcomeTerminalityV1::Pending {
        signed.outcome.observed_at = None;
        signed.outcome.value = None;
        signed.outcome.watermark.finalized_at = None;
        signed.outcome.watermark.terminality = terminality;
        signed = resign(capture, prepared.binding(), signed, expires_at);
    }
    // All window choices are made before Commit. No captured signature is
    // extended or rewritten when a subsequent current read fails.
    signed.relation_evidence = capture.fixture.signing.sign_until(
        LearningEvidenceRoleV1::Observer,
        &native_terminal_outcome_relation_payload_v1(prepared.binding(), &signed.outcome)
            .expect("relation"),
        relation_expires_at,
    );
    let request = NativeCurrentTerminalRequestV1 {
        policy_id: capture.source.policy_id().clone(),
        decision: capture.original.clone(),
        expected_ledger_binding: prepared.ledger_binding_digest(),
        attempt: NativeTerminalCaptureAttemptV1 {
            binding: prepared.binding().clone(),
            intent: NativeTerminalAppendIntentV1 {
                predecessor: prepared.expected_predecessor(),
                outcome: signed.outcome.clone(),
                evidence: signed.outcome_evidence.clone(),
            },
            relation_evidence: signed.relation_evidence.clone(),
        },
    };
    let Reply::Append(append) = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed),
        })
        .await
        .expect("actual signed append")
    else {
        panic!("ACK")
    };
    (request, *append)
}

fn resign(
    capture: &Capture,
    binding: &NativeTerminalCaptureBindingV1,
    mut signed: SignedNativeTerminalOutcomeV1,
    expires_at: u64,
) -> SignedNativeTerminalOutcomeV1 {
    signed.outcome_evidence = capture.fixture.signing.sign_until(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&signed.outcome),
        expires_at,
    );
    signed.relation_evidence = capture.fixture.signing.sign_until(
        LearningEvidenceRoleV1::Observer,
        &native_terminal_outcome_relation_payload_v1(binding, &signed.outcome).expect("relation"),
        expires_at,
    );
    signed
}

async fn current(
    capture: &Capture,
    request: &NativeCurrentTerminalRequestV1,
) -> Result<Box<NativeCurrentTerminalObservationV1>, Error> {
    match capture
        .fixture
        .handle
        .call(Request::ObserveCurrentNativeTerminal(Box::new(
            request.clone(),
        )))
        .await?
    {
        Reply::CurrentNativeTerminal(value) => Ok(value),
        _ => panic!("current terminal reply"),
    }
}

async fn original_ack(capture: &Capture, request: &NativeCurrentTerminalRequestV1) {
    let intent = &request.attempt.intent;
    let Reply::HistoricalAppend(Some(receipt)) = capture
        .fixture
        .handle
        .call(Request::HistoricalOutcome {
            predecessor: intent.predecessor,
            outcome: Box::new(intent.outcome.clone()),
            evidence: Box::new(intent.evidence.clone()),
        })
        .await
        .expect("pure historical read")
    else {
        panic!("original receipt")
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
}

#[tokio::test]
async fn current_native_preserves_exact_original_units_and_rejects_changed_pins_without_append() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let (request, append) = commit(
        &capture,
        OutcomeTerminalityV1::Terminal,
        capture.fixture.signing.now + 30_000,
    )
    .await;
    let before = capture.records();
    let read = current(&capture, &request).await.expect("current terminal");
    assert_eq!(read.binding(), &request.attempt.binding);
    assert_eq!(read.outcome_event_digest(), append.event_digest);
    assert_eq!(
        read.ledger_binding_digest(),
        request.expected_ledger_binding
    );
    assert_eq!(read.outcome().value, request.attempt.intent.outcome.value);
    assert_eq!(
        read.outcome().unit_profile_digest,
        request.attempt.intent.outcome.unit_profile_digest
    );
    assert_eq!(
        read.outcome().expected_delay_profile_digest,
        request
            .attempt
            .intent
            .outcome
            .watermark
            .expected_delay_profile_digest
    );
    assert_eq!(
        read.outcome().terminality,
        AuthenticatedOutcomeTerminality::Terminal
    );
    assert!(
        read.checked_at_ms()
            >= request
                .attempt
                .intent
                .outcome
                .watermark
                .latest_observable_at
    );
    assert_eq!(read.authority(), AuthorityPosture::DENY_ALL);
    for change in 0..4 {
        let mut changed = request.clone();
        match change {
            0 => changed.expected_ledger_binding = digest("different-ledger-pin"),
            1 => changed.attempt.binding.run.terminal_revision += 1,
            2 => changed.attempt.relation_evidence.signature[0] ^= 1,
            _ => changed.decision.decision.selected_candidate_id = id("abstain"),
        }
        assert!(current(&capture, &changed).await.is_err());
        assert_eq!(capture.records(), before);
    }
    original_ack(&capture, &request).await;
    assert_eq!(capture.records(), before);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn current_native_rejects_superseded_outcome_and_reads_the_signed_correction() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let (request, append) = commit(
        &capture,
        OutcomeTerminalityV1::Terminal,
        capture.fixture.signing.now + 30_000,
    )
    .await;
    let mut next = request.clone();
    next.attempt.intent.predecessor = append.chain_digest;
    let mut signed = SignedNativeTerminalOutcomeV1 {
        outcome: request.attempt.intent.outcome.clone(),
        outcome_evidence: request.attempt.intent.evidence.clone(),
        relation_evidence: request.attempt.relation_evidence.clone(),
    };
    signed.outcome.record_id = id("current.corrected-record");
    signed.outcome.outcome_id = id("current.corrected-outcome");
    signed.outcome.value = Some(FixedQ32::ZERO);
    signed.outcome.watermark.correction_predecessor =
        Some(request.attempt.intent.outcome.outcome_id.clone());
    signed = resign(
        &capture,
        &request.attempt.binding,
        signed,
        capture.fixture.signing.now + 30_000,
    );
    next.attempt.intent.outcome = signed.outcome.clone();
    next.attempt.intent.evidence = signed.outcome_evidence.clone();
    next.attempt.relation_evidence = signed.relation_evidence;
    capture
        .fixture
        .handle
        .call(Request::Outcome {
            predecessor: append.chain_digest,
            outcome: Box::new(signed.outcome),
            evidence: Box::new(signed.outcome_evidence),
        })
        .await
        .expect("real correction append");
    let before = capture.records();
    assert!(current(&capture, &request).await.is_err());
    let read = current(&capture, &next)
        .await
        .expect("current signed correction");
    assert_eq!(read.outcome().value, Some(FixedQ32::ZERO));
    assert_eq!(
        read.outcome().correction_predecessor,
        Some(request.attempt.intent.outcome.outcome_id.clone())
    );
    original_ack(&capture, &request).await;
    assert_eq!(capture.records(), before);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn current_native_rejects_missing_usefulness_without_replacing_it_with_zero() {
    for terminality in [
        OutcomeTerminalityV1::Pending,
        OutcomeTerminalityV1::Censored,
    ] {
        let mut capture = Capture::new().await;
        let task = capture.fixture.start();
        let (request, _) =
            commit(&capture, terminality, capture.fixture.signing.now + 30_000).await;
        let before = capture.records();
        assert!(current(&capture, &request).await.is_err());
        original_ack(&capture, &request).await;
        assert_eq!(request.attempt.intent.outcome.value, None);
        assert_eq!(capture.records(), before);
        capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn current_native_rechecks_real_memory_revision_and_revocation() {
    for revoke in [false, true] {
        let mut capture = Capture::new().await;
        let task = capture.fixture.start();
        let (request, _) = commit(
            &capture,
            OutcomeTerminalityV1::Terminal,
            capture.fixture.signing.now + 30_000,
        )
        .await;
        current(&capture, &request).await.expect("initial source");
        if revoke {
            capture
                .fixture
                .source
                .revoke_shared_experience(&capture.access, &capture.source)
                .await
                .expect("real source withdrawal");
        } else {
            capture.grant.expires_at_unix_seconds += 1;
            capture
                .fixture
                .source
                .grant_shared_experience(
                    &capture.access,
                    &capture.grant,
                    capture.source.policy_revision(),
                )
                .await
                .expect("real new policy revision");
        }
        let before = capture.records();
        assert!(current(&capture, &request).await.is_err());
        original_ack(&capture, &request).await;
        assert_eq!(capture.records(), before);
        capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn current_native_final_windows_use_original_endpoints_without_a_public_clock_override() {
    for first_expiry in ["generator", "outcome", "relation"] {
        let mut capture = Capture::new().await;
        let task = capture.fixture.start();
        let now = capture.fixture.signing.now;
        let (outcome_until, relation_until) = match first_expiry {
            "generator" => (now + 50_000, now + 50_000),
            "outcome" => (now + 20_000, now + 25_000),
            _ => (now + 25_000, now + 20_000),
        };
        let (request, _) = commit_with_windows(
            &capture,
            OutcomeTerminalityV1::Terminal,
            outcome_until,
            relation_until,
        )
        .await;
        let read = current(&capture, &request).await.expect("live clock");
        let check = |at| {
            capture
                .fixture
                .learning
                .with_writer(|writer| {
                    validate_current_sources_at(&capture.source, &request, writer.verifier(), at)
                })
                .expect("actual owner")
        };
        let before = capture.records();
        check(read.checked_at_ms()).expect("same original material at the observed time");
        let endpoint = match first_expiry {
            "generator" => request.decision.evidence.expires_at,
            "outcome" => request.attempt.intent.evidence.expires_at,
            _ => request.attempt.relation_evidence.expires_at,
        };
        check(endpoint).expect("each original signed evidence endpoint is inclusive");
        assert!(
            matches!(
                check(endpoint + 1),
                Err(Error::Ledger(ProductionLedgerError::Evidence(
                    SignedEvidenceError::ValidityWindow
                )))
            ),
            "{first_expiry} expires while the other two signatures remain valid"
        );
        let memory_expiry_ms = u64::try_from(capture.grant.expires_at_unix_seconds)
            .expect("positive fixture time")
            * 1_000;
        assert!(
            matches!(check(memory_expiry_ms), Err(Error::Cell(_))),
            "Memory endpoint is exclusive"
        );
        assert_eq!(capture.records(), before);
        capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn current_native_binding_is_bounded_before_queue_admission() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let (mut request, _) = commit(
        &capture,
        OutcomeTerminalityV1::Terminal,
        capture.fixture.signing.now + 30_000,
    )
    .await;
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    request.attempt.binding.parameter_scope = "x".repeat(/*n*/ 129);
    assert!(matches!(
        current(&capture, &request).await,
        Err(Error::Binding("native terminal capture bounds"))
    ));
    request.attempt.binding.parameter_scope = "native.terminal".into();
    assert!(matches!(
        current(&capture, &request).await,
        Err(Error::Closed)
    ));
}
