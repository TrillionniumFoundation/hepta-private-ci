//! Actor regressions use fixture observations, not a live external user or provider.
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::future::Future;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::FixedQ32;

use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

#[path = "native_terminal_capture_test_support.rs"]
mod support;
use support::Capture;

#[tokio::test]
async fn native_capture_preserves_censored_usefulness_and_distinct_generations() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    assert_ne!(
        prepared.binding().observation.spawn_generation,
        prepared.binding().run.generation
    );
    assert_eq!(
        prepared.binding().decision_support_digest,
        capture.original.decision.support_digest
    );
    let signed = capture.signed(
        prepared.binding(),
        /*censored*/ true,
        capture.fixture.signing.now + 30_000,
    );
    let support = signed.outcome.support_digest;
    let Reply::Append(append) = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed),
        })
        .await
        .expect("independently signed censored observation")
    else {
        panic!("expected ACK");
    };
    let records = capture.records();
    assert_eq!(records.len(), 2);
    assert_eq!(append.event_digest, records[1].event_digest);
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[1].event else {
        panic!("Outcome");
    };
    assert_eq!(outcome.value, None);
    assert_eq!(outcome.observed_at, None);
    assert_eq!(outcome.support_digest, support);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_rejects_changed_support_outcome_and_signer_without_writes() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let valid = capture.signed(
        prepared.binding(),
        /*censored*/ false,
        capture.fixture.signing.now + 30_000,
    );
    let before = capture.records();
    for change in 0..3 {
        let mut signed = valid.clone();
        match change {
            0 => signed.outcome.support_digest = capture.original.decision.support_digest,
            1 => signed.outcome.value = Some(FixedQ32::ZERO),
            _ => {
                signed.relation_evidence = capture.fixture.signing.sign(
                    LearningEvidenceRoleV1::Generator,
                    &crate::native_terminal_outcome_relation_payload_v1(
                        prepared.binding(),
                        &signed.outcome,
                    )
                    .expect("correct claim but wrong role"),
                );
            }
        }
        signed.outcome_evidence = capture.fixture.signing.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&signed.outcome),
        );
        assert!(matches!(
            capture
                .fixture
                .handle
                .call(Request::CommitNativeTerminal {
                    prepared: prepared.clone(),
                    signed: Box::new(signed),
                })
                .await,
            Err(Error::CaptureRefused(_))
        ));
        assert_eq!(capture.records(), before);
    }
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_rechecks_source_revision_and_revocation_after_prepare() {
    for revoke in [false, true] {
        let mut capture = Capture::new().await;
        let task = capture.fixture.start();
        let prepared = capture.prepare().await;
        let signed = capture.signed(
            prepared.binding(),
            /*censored*/ false,
            capture.fixture.signing.now + 30_000,
        );
        let before = capture.records();
        if revoke {
            capture
                .fixture
                .source
                .revoke_shared_experience(&capture.access, &capture.source)
                .await
                .expect("real source revocation");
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
                .expect("real policy revision");
        }
        assert!(matches!(
            capture
                .fixture
                .handle
                .call(Request::CommitNativeTerminal {
                    prepared,
                    signed: Box::new(signed),
                })
                .await,
            Err(Error::CaptureRefused(_))
        ));
        assert_eq!(capture.records(), before);
        capture.fixture.cancellation.cancel();
        task.await.expect("join").expect("shutdown");
    }
}

#[tokio::test]
async fn native_capture_prepared_handles_cannot_cross_runtime_owners() {
    let mut first = Capture::new().await;
    let mut second = Capture::new().await;
    let a = first.fixture.start();
    let b = second.fixture.start();
    let prepared = first.prepare().await;
    let signed = first.signed(
        prepared.binding(),
        /*censored*/ false,
        first.fixture.signing.now + 30_000,
    );
    let before = second.records();
    assert!(matches!(
        second
            .fixture
            .handle
            .call(Request::CommitNativeTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await,
        Err(Error::Binding("native capture runtime owner"))
    ));
    assert_eq!(second.records(), before);
    first.fixture.cancellation.cancel();
    second.fixture.cancellation.cancel();
    a.await.expect("join").expect("shutdown");
    b.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_dropped_reply_recovers_exact_ack_after_expiry_and_revoke() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let expires = crate::authbus_ingress::now_ms().expect("clock") + 2_000;
    let signed = capture.signed(prepared.binding(), /*censored*/ false, expires);
    let intent = crate::NativeTerminalAppendIntentV1 {
        predecessor: prepared.expected_predecessor(),
        outcome: signed.outcome.clone(),
        evidence: signed.outcome_evidence.clone(),
    };
    let mut call = Box::pin(capture.fixture.handle.call(Request::CommitNativeTerminal {
        prepared,
        signed: Box::new(signed),
    }));
    assert!(
        call.as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(call);
    tokio::time::timeout(Duration::from_secs(3), async {
        while capture.records().len() != 2 {
            tokio::task::yield_now().await;
        }
    })
    .await
    .expect("admitted append continues after lost reply");
    capture
        .fixture
        .source
        .revoke_shared_experience(&capture.access, &capture.source)
        .await
        .expect("source withdrawn");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    tokio::time::sleep(Duration::from_millis(expires.saturating_sub(now) + 5)).await;
    assert!(
        capture
            .fixture
            .handle
            .call(Request::Outcome {
                predecessor: intent.predecessor,
                outcome: Box::new(intent.outcome.clone()),
                evidence: Box::new(intent.evidence.clone()),
            })
            .await
            .is_err()
    );
    let before = capture.records();
    let Reply::HistoricalAppend(Some(receipt)) = capture
        .fixture
        .handle
        .call(Request::HistoricalOutcome {
            predecessor: intent.predecessor,
            outcome: Box::new(intent.outcome),
            evidence: Box::new(intent.evidence),
        })
        .await
        .expect("read-only exact historical receipt")
    else {
        panic!("historical ACK");
    };
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(receipt.append.event_digest, before[1].event_digest);
    assert_eq!(capture.records(), before);
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_cancellation_leaves_no_current_use_from_preparation() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let signed = capture.signed(
        prepared.binding(),
        /*censored*/ false,
        capture.fixture.signing.now + 30_000,
    );
    let before = capture.records();
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    assert!(matches!(
        capture
            .fixture
            .handle
            .call(Request::CommitNativeTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await,
        Err(Error::Closed)
    ));
    assert_eq!(capture.records(), before);
}

#[tokio::test]
async fn native_capture_prepared_before_deadline_cannot_append_after_it() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let mut prepared = capture.prepare().await;
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let deadline = now + 25;
    prepared.limit_admission_deadline_ms(deadline);
    // Later callers cannot accidentally relax the original process deadline.
    prepared.limit_admission_deadline_ms(now + 30_000);
    let signed = capture.signed(prepared.binding(), false, now + 30_000);
    let before = capture.records();
    let now = crate::authbus_ingress::now_ms().expect("clock");
    tokio::time::sleep(Duration::from_millis(deadline.saturating_sub(now) + 1)).await;
    let error = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed),
        })
        .await;
    assert!(matches!(error, Err(Error::CaptureRefused(inner))
        if matches!(*inner, Error::Binding("native capture preflight expired before append"))));
    assert_eq!(
        capture.records(),
        before,
        "no durable Outcome after deadline"
    );
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_source_expiry_during_writer_wait_refuses_before_append() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let now = crate::authbus_ingress::now_ms().expect("clock");
    capture.grant.expires_at_unix_seconds = i64::try_from(now / 1_000 + 2).expect("seconds");
    capture.source = capture
        .fixture
        .source
        .grant_shared_experience(
            &capture.access,
            &capture.grant,
            capture.source.policy_revision(),
        )
        .await
        .expect("short real Replay window");
    let prepared = capture.prepare().await;
    let signed = capture.signed(prepared.binding(), false, now + 30_000);
    let before = capture.records();
    let learning = std::sync::Arc::clone(&capture.fixture.learning);
    let expiry = u64::try_from(capture.grant.expires_at_unix_seconds).expect("expiry") * 1_000;
    let (locked, entered) = std::sync::mpsc::channel();
    let blocker = std::thread::spawn(move || {
        learning
            .with_writer(|_| {
                locked.send(()).expect("signal sole writer lock");
                let now = crate::authbus_ingress::now_ms().expect("clock");
                std::thread::sleep(Duration::from_millis(expiry.saturating_sub(now) + 10));
            })
            .expect("test holds the actual sole writer");
    });
    entered
        .recv_timeout(Duration::from_secs(1))
        .expect("writer locked before Commit");
    let error = capture
        .fixture
        .handle
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed),
        })
        .await;
    blocker.join().expect("release writer");
    // The distinct reason proves the fresh source read succeeded and then
    // expired while waiting for the writer, rather than being refused by the
    // earlier Memory query. Before this guard the append was acknowledged and
    // only the post-source check noticed expiry.
    assert!(matches!(error, Err(Error::CaptureRefused(inner))
        if matches!(inner.as_ref(), Error::Cell(crate::SharedTerminalCellError::Source(
            codex_hepta_memory::CognitiveStoreError::AccessDenied(reason)))
            if reason == "shared use time window ended")));
    assert_eq!(
        capture.records(),
        before,
        "known source expiry must precede durable append"
    );
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_wire_preserves_exact_claims_and_rejects_malformed_shapes() {
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let prepared = capture.prepare().await;
    let original = crate::NativeCaptureDecisionWireV1 {
        original: capture.original.clone(),
    };
    let original_json = serde_json::to_vec(&original).expect("complete signed Decision wire");
    assert_eq!(
        serde_json::from_slice::<crate::NativeCaptureDecisionWireV1>(&original_json)
            .expect("lossless original Decision"),
        original
    );
    let trust = crate::NativeCaptureTrustWireV1 {
        root: capture.fixture.signing.trust_root.clone(),
        signed: capture.fixture.signing.distribution.clone(),
    };
    let trust_json = serde_json::to_vec(&trust).expect("root-signed trust wire");
    let restored: crate::NativeCaptureTrustWireV1 =
        serde_json::from_slice(&trust_json).expect("trust shape");
    assert_eq!(restored, trust);
    codex_hepta_learning_ledger::activate_learning_trust(
        &restored.root,
        restored.signed,
        None,
        crate::authbus_ingress::now_ms().expect("clock"),
    )
    .expect("wire preservation must retain the actual root signature");
    let historical = capture
        .fixture
        .learning
        .with_writer(|writer| {
            writer.historical_decision_receipt(
                capture.original.predecessor,
                &capture.original.decision,
                &capture.original.evidence,
            )
        })
        .expect("existing owner")
        .expect("historical read")
        .expect("original ACK");
    assert_eq!(
        prepared.ledger_binding_digest(),
        historical.ledger_binding_digest
    );
    let encoded =
        crate::native_terminal_capture_payload_v1(prepared.binding()).expect("canonical payload");
    assert_eq!(
        crate::decode_native_terminal_capture_payload_v1(&encoded).expect("lossless decode"),
        *prepared.binding()
    );
    let mut trailing = encoded.clone();
    trailing.push(0);
    assert!(crate::decode_native_terminal_capture_payload_v1(&trailing).is_err());
    assert!(
        crate::decode_native_terminal_capture_payload_v1(&encoded[..encoded.len() - 1]).is_err()
    );
    let signed = capture.signed(
        prepared.binding(),
        /*censored*/ true,
        capture.fixture.signing.now + 30_000,
    );
    let wire = crate::NativeTerminalSignedOutcomeWireV1::from_signed(&signed);
    let json = serde_json::to_vec(&wire).expect("wire");
    let decoded: crate::NativeTerminalSignedOutcomeWireV1 =
        serde_json::from_slice(&json).expect("strict shape");
    assert_eq!(decoded.into_signed().expect("exact claims"), signed);
    // Decode preserves untrusted claim values exactly. It does not silently
    // normalize them or claim that a modified value still has a valid signature.
    for raw in [i64::MIN, 0, i64::MAX] {
        let mut claim = signed.clone();
        claim.outcome.value = Some(FixedQ32::from_raw(raw));
        let wire = crate::NativeTerminalSignedOutcomeWireV1::from_signed(&claim);
        assert_eq!(wire.into_signed().expect("raw Q32 preserved"), claim);
    }
    for shape in ["role", "signature", "unknown"] {
        let mut value = serde_json::to_value(&wire).expect("value");
        match shape {
            "role" => value["outcome_evidence"]["role"] = serde_json::json!("generator"),
            "signature" => value["relation_evidence"]["signature"] = serde_json::json!(vec![0; 63]),
            "unknown" => value["extra"] = serde_json::json!(true),
            _ => unreachable!(),
        }
        let decoded = serde_json::from_value::<crate::NativeTerminalSignedOutcomeWireV1>(value);
        assert!(
            decoded
                .map(|value| value.into_signed().is_err())
                .unwrap_or(true)
        );
    }
    assert_eq!(
        capture.records().len(),
        1,
        "wire conversion must not append"
    );
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_capture_prepared_cannot_outlive_activated_trust_delivery_lease() {
    use ed25519_dalek::Signer;
    let mut capture = Capture::new().await;
    let task = capture.fixture.start();
    let mut prepared = capture.prepare().await;
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let mut trust = crate::NativeCaptureTrustWireV1 {
        root: capture.fixture.signing.trust_root.clone(),
        signed: capture.fixture.signing.distribution.clone(),
    };
    trust.signed.expires_at = now + 25;
    trust.signed.signature = ed25519_dalek::SigningKey::from_bytes(&[99; 32])
        .sign(&trust.signed.signing_bytes().expect("fixture distribution"))
        .to_bytes();
    codex_hepta_learning_ledger::activate_learning_trust(
        &trust.root,
        trust.signed.clone(),
        None,
        now,
    )
    .expect("real activation accepts the currently valid shorter delivery lease");
    let expiry = crate::native_capture_process_bootstrap::configured_trust_deadline_ms(&trust);
    prepared.limit_admission_deadline_ms(expiry);
    let signed = capture.signed(prepared.binding(), false, now + 30_000);
    let before = capture.records();
    let now = crate::authbus_ingress::now_ms().expect("clock");
    tokio::time::sleep(Duration::from_millis(expiry.saturating_sub(now) + 1)).await;
    assert!(
        matches!(capture.fixture.handle.call(Request::CommitNativeTerminal {
        prepared, signed:Box::new(signed),
    }).await, Err(Error::CaptureRefused(inner))
        if matches!(*inner, Error::Binding("native capture preflight expired before append")))
    );
    assert_eq!(
        capture.records(),
        before,
        "activation alone cannot extend the process lease"
    );
    capture.fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
