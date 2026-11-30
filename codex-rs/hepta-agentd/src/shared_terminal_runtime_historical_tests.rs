//! Lost reply reconciliation after real evidence expiry through the native caller.

use std::future::Future;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

use super::support::Fixture;
use super::support::WitnessMode;
use super::support::decision;
use super::support::digest;
use super::support::id;

#[tokio::test]
async fn native_lost_reply_remains_exactly_queryable_after_original_evidence_expires() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let decision = decision("lost-native-ack");
    let expires_at = crate::authbus_ingress::now_ms().expect("clock") + 2_000;
    let decision_evidence = fixture.signing.sign_until(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("payload"),
        expires_at,
    );
    let mut dropped_reply = Box::pin(fixture.handle.call(Request::Decision {
        predecessor: Digest32::ZERO,
        decision: Box::new(decision.clone()),
        evidence: Box::new(decision_evidence.clone()),
    }));
    assert!(
        dropped_reply
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(dropped_reply);
    let snapshot = tokio::time::timeout(Duration::from_secs(3), async {
        loop {
            match fixture.handle.call(Request::Snapshot).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Ok(Reply::Snapshot(snapshot)) => break snapshot,
                _ => panic!("snapshot failed"),
            }
        }
    })
    .await
    .expect("admitted append survives lost response");
    assert_eq!(snapshot.records().len(), 1);
    let decision_record = snapshot.records()[0].clone();
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("lost-native-ack.outcome-record"),
        outcome_id: id("lost-native-ack.outcome"),
        episode_id: decision.episode_id.clone(),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(FixedQ32::ONE),
        unit_profile_digest: digest("native-reward-units"),
        support_digest: digest("native-observation-support"),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now - 10,
            expected_delay_profile_digest: digest("native-delay-profile"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now - 5),
        },
    };
    let outcome_evidence = fixture.signing.sign_until(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
        expires_at,
    );
    let Reply::Append(outcome_receipt) = fixture
        .handle
        .call(Request::Outcome {
            predecessor: decision_record.chain_digest,
            outcome: Box::new(outcome.clone()),
            evidence: Box::new(outcome_evidence.clone()),
        })
        .await
        .expect("independent observed outcome")
    else {
        panic!("expected append")
    };
    let Reply::Snapshot(before) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("before snapshot")
    else {
        panic!("expected snapshot")
    };
    tokio::time::timeout(Duration::from_secs(5), async {
        while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
            tokio::time::sleep(Duration::from_millis(5)).await;
        }
    })
    .await
    .expect("original signatures expire in real time");
    assert!(matches!(
        fixture
            .handle
            .call(Request::Decision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision.clone()),
                evidence: Box::new(decision_evidence.clone()),
            })
            .await,
        Err(Error::Ledger(_))
    ));
    assert!(matches!(
        fixture
            .handle
            .call(Request::Outcome {
                predecessor: decision_record.chain_digest,
                outcome: Box::new(outcome.clone()),
                evidence: Box::new(outcome_evidence.clone()),
            })
            .await,
        Err(Error::Ledger(_))
    ));
    let Reply::HistoricalAppend(Some(ack)) = fixture
        .handle
        .call(Request::HistoricalDecision {
            predecessor: Digest32::ZERO,
            decision: Box::new(decision.clone()),
            evidence: Box::new(decision_evidence.clone()),
        })
        .await
        .expect("historical Decision lookup")
    else {
        panic!("expected historical receipt")
    };
    assert_eq!(ack.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(ack.ledger_binding_digest, digest("native-ledger-binding"));
    assert_eq!(
        ack.append,
        AppendReceipt {
            disposition: AppendDisposition::IdempotentReplay,
            sequence: decision_record.sequence,
            event_digest: decision_record.event_digest,
            chain_digest: decision_record.chain_digest,
        }
    );
    assert_eq!(
        ack.witness.anchor.chain_digest,
        outcome_receipt.chain_digest
    );
    assert_eq!(ack.witness.anchor.sequence, outcome_receipt.sequence.get());
    let Reply::HistoricalAppend(Some(observed)) = fixture
        .handle
        .call(Request::HistoricalOutcome {
            predecessor: decision_record.chain_digest,
            outcome: Box::new(outcome),
            evidence: Box::new(outcome_evidence),
        })
        .await
        .expect("historical Outcome lookup")
    else {
        panic!("expected historical receipt")
    };
    let mut expected = *outcome_receipt;
    expected.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(observed.append, expected);
    assert_eq!(observed.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(observed.witness, ack.witness);
    assert!(
        fixture
            .handle
            .call(Request::HistoricalDecision {
                predecessor: digest("wrong-predecessor"),
                decision: Box::new(decision.clone()),
                evidence: Box::new(decision_evidence.clone()),
            })
            .await
            .is_err()
    );
    let mut forged = decision_evidence;
    forged.signature[0] ^= 1;
    assert!(
        fixture
            .handle
            .call(Request::HistoricalDecision {
                predecessor: Digest32::ZERO,
                decision: Box::new(decision),
                evidence: Box::new(forged),
            })
            .await
            .is_err()
    );
    let missing = super::support::decision("never-admitted");
    let missing_evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&missing).expect("payload"),
    );
    assert!(matches!(
        fixture
            .handle
            .call(Request::HistoricalDecision {
                predecessor: Digest32::ZERO,
                decision: Box::new(missing),
                evidence: Box::new(missing_evidence),
            })
            .await
            .expect("unknown query"),
        Reply::HistoricalAppend(None)
    ));
    let Reply::Snapshot(after) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("after snapshot")
    else {
        panic!("expected snapshot")
    };
    assert_eq!(after.records(), before.records());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
