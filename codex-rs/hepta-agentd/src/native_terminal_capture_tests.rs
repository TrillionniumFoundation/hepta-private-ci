//! Actor regressions use fixture observations, not a live external user or provider.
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
        true,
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
        false,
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
            false,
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
        false,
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
    let signed = capture.signed(prepared.binding(), false, expires);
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
        false,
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
