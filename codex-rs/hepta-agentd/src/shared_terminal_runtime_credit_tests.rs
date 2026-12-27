//! Real terminal queue, durable owner and four separate test principals.

use std::future::Future;
use std::path::Path;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

use super::support::Fixture;
use super::support::decision;
use super::support::digest;
use super::support::id;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeRecoveryV1 as Recovery;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;

struct Intent {
    predecessor: Digest32,
    batch: CreditAllocationBatchV1,
    evidence: SignedLearningEvidenceV1,
}

impl Intent {
    fn credit(&self) -> Request {
        Request::Credit {
            predecessor: self.predecessor,
            batch: Box::new(self.batch.clone()),
            evidence: Box::new(self.evidence.clone()),
        }
    }

    fn inspect(&self) -> Request {
        Request::HistoricalCredit {
            predecessor: self.predecessor,
            batch: Box::new(self.batch.clone()),
            evidence: Box::new(self.evidence.clone()),
        }
    }
}

fn persistent(path: &Path) -> (Vec<u8>, Vec<u8>) {
    (
        std::fs::read(path.join("ledger")).expect("ledger bytes"),
        std::fs::read(path.join("witness")).expect("witness bytes"),
    )
}

fn snapshot(fixture: &Fixture) -> LedgerSnapshot {
    fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("same learning sink")
        .expect("owner snapshot")
}

async fn terminal(fixture: &Fixture) -> Intent {
    let request = decision("credit");
    let generator = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).expect("Decision payload"),
    );
    let now = crate::authbus_ingress::now_ms().expect("clock");
    let first = fixture
        .learning
        .append_decision(Digest32::ZERO, request.clone(), generator, now)
        .expect("existing product sink");
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("credit.outcome-record"),
        outcome_id: id("credit.outcome"),
        episode_id: request.episode_id,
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
    let observer = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let Reply::Append(second) = fixture
        .handle
        .call(Request::Outcome {
            predecessor: first.chain_digest,
            outcome: Box::new(outcome.clone()),
            evidence: Box::new(observer),
        })
        .await
        .expect("authenticated terminal")
    else {
        panic!("expected outcome receipt")
    };
    let batch = CreditAllocationBatchV1 {
        batch_id: id("credit.batch"),
        episode_id: outcome.episode_id,
        outcome_id: outcome.outcome_id,
        allocator: fixture.signing.principals[3].clone(),
        terminal_outcome: outcome.value.expect("terminal value"),
        allocations: vec![CreditAllocationV1 {
            target_id: id("credit.artifact"),
            credit: FixedQ32::ONE,
        }],
        conservation_residual: FixedQ32::from_raw(/*raw*/ 0),
        support_digest: digest("credit.support"),
        finalized: true,
    };
    let finalized = finalize_credit_batch(batch.clone(), now).expect("conserved credit");
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
    );
    Intent {
        predecessor: second.chain_digest,
        batch,
        evidence,
    }
}

#[tokio::test]
async fn credit_uses_existing_terminal_outcome_and_same_learning_owner() {
    let root = tempfile::tempdir().expect("temp");
    let path = root.path().join("learning");
    let epoch = crate::authbus_ingress::now_ms().expect("clock");
    let mut fixture = Fixture::credit(&path, epoch, /*recover*/ false).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let intent = terminal(&fixture).await;
    assert!(matches!(
        fixture.handle.call(intent.inspect()).await,
        Ok(Reply::HistoricalAppend(None))
    ));
    let Ok(Reply::Append(receipt)) = fixture.handle.call(intent.credit()).await else {
        panic!("expected credit acknowledgement")
    };
    assert_eq!(receipt.sequence.get(), 3);
    let current = snapshot(&fixture);
    assert_eq!(current.records().len(), 3);
    assert_eq!(current.records()[2].chain_digest, receipt.chain_digest);
    let before = persistent(&path);
    let Ok(Reply::HistoricalAppend(Some(found))) = fixture.handle.call(intent.inspect()).await
    else {
        panic!("credit missing")
    };
    assert_eq!(found.state, HistoricalAppendStateV1::WitnessAcknowledged);
    let mut expected = *receipt;
    expected.disposition = AppendDisposition::IdempotentReplay;
    assert_eq!(found.append, expected);
    assert_eq!(persistent(&path), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn rejected_credit_preserves_ledger_and_witness_bytes() {
    let root = tempfile::tempdir().expect("temp");
    let path = root.path().join("learning");
    let epoch = crate::authbus_ingress::now_ms().expect("clock");
    let mut fixture = Fixture::credit(&path, epoch, /*recover*/ false).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let mut intent = terminal(&fixture).await;
    let before = persistent(&path);
    intent.batch.conservation_residual = FixedQ32::ONE;
    assert!(matches!(
        fixture.handle.call(intent.credit()).await,
        Err(Error::Ledger(_))
    ));
    intent.batch.conservation_residual = FixedQ32::from_raw(/*raw*/ 0);
    intent.evidence.role = LearningEvidenceRoleV1::Observer;
    assert!(matches!(
        fixture.handle.call(intent.credit()).await,
        Err(Error::Ledger(_))
    ));
    let allocation = intent.batch.allocations[0].clone();
    for count in [0, 257] {
        intent.batch.allocations = vec![allocation.clone(); count];
        for request in [intent.credit(), intent.inspect()] {
            assert!(matches!(
                fixture.handle.call(request).await,
                Err(Error::Binding("credit allocation count"))
            ));
        }
    }
    assert_eq!(persistent(&path), before);
    assert_eq!(snapshot(&fixture).records().len(), 2);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn lost_credit_reply_reconciles_original_after_owner_restart() {
    let root = tempfile::tempdir().expect("temp");
    let path = root.path().join("learning");
    let epoch = crate::authbus_ingress::now_ms().expect("clock");
    let mut fixture = Fixture::credit(&path, epoch, /*recover*/ false).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let intent = terminal(&fixture).await;
    let mut lost = Box::pin(fixture.handle.call(intent.credit()));
    assert!(
        lost.as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(lost);
    let committed = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            match fixture.handle.call(Request::Snapshot).await {
                Err(Error::Busy) => tokio::task::yield_now().await,
                Ok(Reply::Snapshot(value)) => break value,
                _ => panic!("unexpected barrier result"),
            }
        }
    })
    .await
    .expect("owner barrier");
    assert_eq!(committed.records().len(), 3);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
    drop(fixture);
    let before = persistent(&path);
    let mut reopened = Fixture::credit(&path, epoch, /*recover*/ true).await;
    reopened.state.mark_app_server_ready().expect("ready");
    let task = reopened.start();
    for _ in 0..2 {
        let Ok(Reply::HistoricalAppend(Some(receipt))) =
            reopened.handle.call(intent.inspect()).await
        else {
            panic!("original credit missing")
        };
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(
            receipt.append.disposition,
            AppendDisposition::IdempotentReplay
        );
        assert_eq!(
            receipt.append.chain_digest,
            committed.records()[2].chain_digest
        );
        assert_eq!(
            receipt.append.event_digest,
            committed.records()[2].event_digest
        );
        assert_eq!(receipt.witness.anchor.sequence, 3);
    }
    assert_eq!(snapshot(&reopened), *committed);
    assert_eq!(persistent(&path), before);
    reopened.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn post_commit_admission_change_retains_actual_credit_receipt() {
    let root = tempfile::tempdir().expect("temp");
    let path = root.path().join("learning");
    let epoch = crate::authbus_ingress::now_ms().expect("clock");
    let mut fixture = Fixture::credit(&path, epoch, /*recover*/ false).await;
    fixture.state.mark_app_server_ready().expect("ready");
    fixture.owner.as_mut().expect("owner").drain_after_credit = true;
    let task = fixture.start();
    let intent = terminal(&fixture).await;
    let Err(error @ Error::AdmissionChanged { .. }) = fixture.handle.call(intent.credit()).await
    else {
        panic!("expected post-commit admission change")
    };
    let Some(Recovery::LedgerAcknowledged(receipt)) = error.recovery() else {
        panic!("acknowledgement lost")
    };
    let current = snapshot(&fixture);
    assert_eq!(current.records().len(), 3);
    assert_eq!(current.records()[2].chain_digest, receipt.chain_digest);
    assert_eq!(receipt.sequence.get(), 3);
    assert!(matches!(
        fixture.handle.call(intent.inspect()).await,
        Err(Error::NotReady)
    ));
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn closed_runtime_prerequisite_rejects_credit_before_writer() {
    let root = tempfile::tempdir().expect("temp");
    let path = root.path().join("learning");
    let epoch = crate::authbus_ingress::now_ms().expect("clock");
    let mut fixture = Fixture::credit(&path, epoch, /*recover*/ false).await;
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let intent = terminal(&fixture).await;
    let before = persistent(&path);
    fixture.state.mark_draining().expect("closed admission");
    for request in [intent.credit(), intent.inspect()] {
        assert!(matches!(
            fixture.handle.call(request).await,
            Err(Error::NotReady)
        ));
    }
    assert_eq!(snapshot(&fixture).records().len(), 2);
    assert_eq!(persistent(&path), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
