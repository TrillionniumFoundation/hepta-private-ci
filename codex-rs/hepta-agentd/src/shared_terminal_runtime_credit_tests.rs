//! Conserved Credit through the same native owner, including lost response recovery.

use std::future::Future;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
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

async fn observed_credit(fixture: &Fixture) -> (Digest32, CreditAllocationBatchV1) {
    let decision = decision("native-credit");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("Decision payload"),
    );
    let appended = fixture
        .learning
        .append_decision(
            Digest32::ZERO,
            decision.clone(),
            evidence,
            crate::authbus_ingress::now_ms().expect("clock"),
        )
        .expect("original product sink");
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("native-credit.outcome-record"),
        outcome_id: id("native-credit.outcome"),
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
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let Reply::Append(receipt) = fixture
        .handle
        .call(Request::Outcome {
            predecessor: appended.chain_digest,
            outcome: Box::new(outcome.clone()),
            evidence: Box::new(evidence),
        })
        .await
        .expect("native observed Outcome")
    else {
        panic!("expected Outcome append")
    };
    (
        receipt.chain_digest,
        CreditAllocationBatchV1 {
            batch_id: id("native-credit.batch"),
            episode_id: decision.episode_id,
            outcome_id: outcome.outcome_id,
            allocator: fixture.signing.principals[3].clone(),
            terminal_outcome: FixedQ32::ONE,
            allocations: vec![CreditAllocationV1 {
                target_id: id("native-credit.artifact"),
                credit: FixedQ32::ONE,
            }],
            conservation_residual: FixedQ32::ZERO,
            support_digest: digest("native-credit.support"),
            finalized: true,
        },
    )
}

fn credit_request(
    predecessor: Digest32,
    batch: &CreditAllocationBatchV1,
    evidence: &SignedLearningEvidenceV1,
) -> Request {
    Request::Credit {
        ledger_binding_digest: digest("native-ledger-binding"),
        predecessor,
        batch: Box::new(batch.clone()),
        evidence: Box::new(evidence.clone()),
    }
}

#[tokio::test]
async fn native_credit_concurrent_exact_submissions_commit_once_and_keep_one_writer() {
    let mut fixture = Fixture::with_capacity(WitnessMode::Writable, /*capacity*/ 2).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let (predecessor, batch) = observed_credit(&fixture).await;
    let finalized = finalize_credit_batch(batch.clone(), fixture.signing.now).expect("credit");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
    );
    let (first, second) = tokio::join!(
        fixture
            .handle
            .call(credit_request(predecessor, &batch, &evidence)),
        fixture
            .handle
            .call(credit_request(predecessor, &batch, &evidence)),
    );
    let Reply::Append(first) = first.expect("first Credit") else {
        panic!("expected append")
    };
    let Reply::Append(second) = second.expect("second Credit") else {
        panic!("expected append")
    };
    let dispositions = [first.disposition, second.disposition];
    assert_eq!(
        dispositions
            .iter()
            .filter(|value| **value == AppendDisposition::Appended)
            .count(),
        1,
    );
    assert_eq!(
        dispositions
            .iter()
            .filter(|value| **value == AppendDisposition::IdempotentReplay)
            .count(),
        1,
    );
    let mut first = *first;
    let mut second = *second;
    first.disposition = AppendDisposition::IdempotentReplay;
    second.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(second, first);
    let before = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("the original sink")
        .expect("snapshot");
    assert_eq!(before.records().len(), 3);
    let mut conflicting = batch.clone();
    conflicting.allocations[0].credit = FixedQ32::ZERO;
    assert!(
        fixture
            .handle
            .call(credit_request(predecessor, &conflicting, &evidence))
            .await
            .is_err()
    );
    let Reply::Snapshot(after) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    assert_eq!(after.records(), before.records());
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_credit_lost_reply_recovers_exact_history_after_signature_expiry() {
    let mut fixture = Fixture::with_capacity(WitnessMode::Writable, /*capacity*/ 2).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let (predecessor, batch) = observed_credit(&fixture).await;
    let finalized = finalize_credit_batch(batch.clone(), fixture.signing.now).expect("credit");
    let expires_at = crate::authbus_ingress::now_ms().expect("clock") + 2_000;
    let evidence = fixture.signing.sign_until(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
        expires_at,
    );
    let mut lost = Box::pin(
        fixture
            .handle
            .call(credit_request(predecessor, &batch, &evidence)),
    );
    assert!(
        lost.as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(lost);
    let Reply::Snapshot(before) = fixture
        .handle
        .call(Request::Snapshot)
        .await
        .expect("snapshot")
    else {
        panic!("expected snapshot")
    };
    assert_eq!(before.records().len(), 3);
    let committed = &before.records()[2];
    let ledger_path = fixture.root.path().join("learning/ledger");
    let witness_path = fixture.root.path().join("learning/witness");
    let ledger_bytes = std::fs::read(&ledger_path).expect("ledger bytes");
    let witness_bytes = std::fs::read(&witness_path).expect("witness bytes");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
            tokio::time::sleep(Duration::from_millis(/*millis*/ 5)).await;
        }
    })
    .await
    .expect("original signature expires");
    assert!(matches!(
        fixture
            .handle
            .call(credit_request(predecessor, &batch, &evidence))
            .await,
        Err(Error::Ledger(_))
    ));
    let Reply::HistoricalAppend(Some(history)) = fixture
        .handle
        .call(Request::HistoricalCredit {
            ledger_binding_digest: digest("native-ledger-binding"),
            predecessor,
            batch: Box::new(batch),
            evidence: Box::new(evidence),
        })
        .await
        .expect("historical Credit")
    else {
        panic!("expected historical append")
    };
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(
        history.append.disposition,
        AppendDisposition::IdempotentReplay
    );
    assert_eq!(history.append.sequence, committed.sequence);
    assert_eq!(history.append.event_digest, committed.event_digest);
    assert_eq!(history.append.chain_digest, committed.chain_digest);
    assert_eq!(history.witness.anchor.sequence, committed.sequence.get());
    assert_eq!(history.witness.anchor.chain_digest, committed.chain_digest);
    assert_eq!(
        std::fs::read(ledger_path).expect("ledger bytes"),
        ledger_bytes
    );
    assert_eq!(
        std::fs::read(witness_path).expect("witness bytes"),
        witness_bytes
    );
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
