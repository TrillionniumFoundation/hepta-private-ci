//! Real same-writer credit admission and read-only historical reconciliation.

use std::future::Future;
use std::task::Context;
use std::task::Waker;
use std::time::Duration;

use codex_hepta_fleet::AgentLifecycle;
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

#[derive(Clone)]
struct CreditIntent {
    ledger_binding_digest: Digest32,
    predecessor: Digest32,
    batch: CreditAllocationBatchV1,
    evidence: SignedLearningEvidenceV1,
}

impl CreditIntent {
    fn append_request(&self) -> Request {
        Request::Credit {
            ledger_binding_digest: self.ledger_binding_digest,
            predecessor: self.predecessor,
            batch: Box::new(self.batch.clone()),
            evidence: Box::new(self.evidence.clone()),
        }
    }

    fn historical_request(&self) -> Request {
        Request::HistoricalCredit {
            ledger_binding_digest: self.ledger_binding_digest,
            predecessor: self.predecessor,
            batch: Box::new(self.batch.clone()),
            evidence: Box::new(self.evidence.clone()),
        }
    }
}

fn prepare_credit(fixture: &Fixture, expires_at: u64) -> CreditIntent {
    let decision = decision("native-credit");
    let signed_decision = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("Decision payload"),
    );
    let now = fixture.signing.now;
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("native-credit.outcome-record"),
        outcome_id: id("native-credit.outcome"),
        episode_id: decision.episode_id.clone(),
        observer: fixture.signing.principals[1].clone(),
        observed_at: Some(now - 20),
        value: Some(FixedQ32::from_raw(/*raw*/ 120)),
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
    let signed_outcome = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&outcome),
    );
    let predecessor = fixture
        .learning
        .with_writer(|writer| {
            let committed =
                writer.append_decision(Digest32::ZERO, decision.clone(), &signed_decision, now)?;
            writer.append_outcome(
                committed.chain_digest,
                outcome.clone(),
                &signed_outcome,
                now,
            )
        })
        .expect("same learning owner")
        .expect("actual independent Decision and Outcome")
        .chain_digest;
    let batch = CreditAllocationBatchV1 {
        batch_id: id("native-credit.batch"),
        episode_id: decision.episode_id,
        outcome_id: outcome.outcome_id,
        allocator: fixture.signing.principals[3].clone(),
        terminal_outcome: FixedQ32::from_raw(/*raw*/ 120),
        allocations: vec![CreditAllocationV1 {
            target_id: id("native-credit.target"),
            credit: FixedQ32::from_raw(/*raw*/ 110),
        }],
        conservation_residual: FixedQ32::from_raw(/*raw*/ 10),
        support_digest: digest("native-credit.support"),
        finalized: true,
    };
    let finalized = finalize_credit_batch(batch.clone(), now).expect("conserved batch");
    let evidence = fixture.signing.sign_until(
        LearningEvidenceRoleV1::CreditAllocator,
        &credit_batch_signing_payload_v2(&batch, finalized.batch_digest),
        expires_at,
    );
    CreditIntent {
        ledger_binding_digest: digest("native-ledger-binding"),
        predecessor,
        batch,
        evidence,
    }
}

fn retained_bytes(fixture: &Fixture) -> [Vec<u8>; 2] {
    ["ledger", "witness"].map(|name| {
        std::fs::read(fixture.root.path().join("learning").join(name))
            .expect("retained owner bytes")
    })
}

#[tokio::test]
async fn native_credit_uses_same_writer_and_reconciles_without_appending() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let intent = prepare_credit(&fixture, fixture.signing.now + 30_000);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    let before = retained_bytes(&fixture);
    let mut wrong_owner = intent.clone();
    wrong_owner.ledger_binding_digest = digest("different-ledger");
    assert!(matches!(
        fixture.handle.call(wrong_owner.append_request()).await,
        Err(Error::Binding("credit ledger owner"))
    ));
    assert!(matches!(
        fixture.handle.call(wrong_owner.historical_request()).await,
        Err(Error::Binding("credit ledger owner"))
    ));
    assert_eq!(retained_bytes(&fixture), before);
    let Reply::Append(append) = fixture
        .handle
        .call(intent.append_request())
        .await
        .expect("credit")
    else {
        panic!("expected actual append")
    };
    let after_append = retained_bytes(&fixture);
    let snapshot = fixture
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("same owner")
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 3);
    assert_eq!(snapshot.head_digest, append.chain_digest);
    for _ in 0..3 {
        let Reply::HistoricalAppend(Some(history)) = fixture
            .handle
            .call(intent.historical_request())
            .await
            .expect("historical query")
        else {
            panic!("expected history")
        };
        let mut expected = (*append).clone();
        expected.disposition = AppendDisposition::IdempotentReplay;
        assert_eq!(history.append, expected);
        assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(history.ledger_binding_digest, intent.ledger_binding_digest);
        assert_eq!(history.witness.anchor.chain_digest, append.chain_digest);
    }
    let mut changed = intent.clone();
    changed.batch.support_digest = digest("changed-support");
    assert!(
        fixture
            .handle
            .call(changed.historical_request())
            .await
            .is_err()
    );
    changed = intent.clone();
    changed.predecessor = Digest32::ZERO;
    assert!(
        fixture
            .handle
            .call(changed.historical_request())
            .await
            .is_err()
    );
    assert_eq!(retained_bytes(&fixture), after_append);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_credit_lost_reply_and_expiry_preserve_original_history() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let expires_at = crate::authbus_ingress::now_ms().expect("clock") + 1_000;
    let intent = prepare_credit(&fixture, expires_at);
    fixture.state.mark_app_server_ready().expect("ready");
    let mut pending = Box::pin(fixture.handle.call(intent.append_request()));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    drop(pending);
    let task = fixture.start();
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
    .expect("original admitted credit completes");
    assert_eq!(snapshot.records().len(), 3);
    let before = retained_bytes(&fixture);
    tokio::time::timeout(Duration::from_secs(3), async {
        while crate::authbus_ingress::now_ms().expect("clock") <= expires_at {
            tokio::time::sleep(Duration::from_millis(2)).await;
        }
    })
    .await
    .expect("original evidence expires");
    assert!(matches!(
        fixture.handle.call(intent.append_request()).await,
        Err(Error::Ledger(_))
    ));
    let Reply::HistoricalAppend(Some(history)) = fixture
        .handle
        .call(intent.historical_request())
        .await
        .expect("expired original history")
    else {
        panic!("expected history")
    };
    assert_eq!(history.append.chain_digest, snapshot.head_digest);
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(retained_bytes(&fixture), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_credit_bounds_reject_before_consuming_queue_capacity() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let intent = prepare_credit(&fixture, fixture.signing.now + 30_000);
    let before = retained_bytes(&fixture);
    for count in [0, 257] {
        let mut changed = intent.clone();
        changed
            .batch
            .allocations
            .resize(count, intent.batch.allocations[0].clone());
        for request in [changed.append_request(), changed.historical_request()] {
            assert!(matches!(
                fixture.handle.call(request).await,
                Err(Error::Binding("credit owner or allocation bounds"))
            ));
        }
    }
    let mut zero_owner = intent.clone();
    zero_owner.ledger_binding_digest = Digest32::ZERO;
    assert!(matches!(
        fixture.handle.call(zero_owner.append_request()).await,
        Err(Error::Binding(_))
    ));
    let mut pending = Box::pin(fixture.handle.call(intent.append_request()));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    assert!(matches!(
        fixture.handle.call(Request::Snapshot).await,
        Err(Error::Busy)
    ));
    assert_eq!(retained_bytes(&fixture), before);
    drop(pending);
    fixture.state.mark_app_server_ready().expect("ready");
    let task = fixture.start();
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}

#[tokio::test]
async fn native_credit_queued_generation_change_rejects_without_writes() {
    let mut fixture = Fixture::new(WitnessMode::Writable).await;
    let intent = prepare_credit(&fixture, fixture.signing.now + 30_000);
    let before = retained_bytes(&fixture);
    fixture.state.mark_app_server_ready().expect("ready");
    let mut pending = Box::pin(fixture.handle.call(intent.append_request()));
    assert!(
        pending
            .as_mut()
            .poll(&mut Context::from_waker(Waker::noop()))
            .is_pending()
    );
    let running = fixture.state.current_generation().expect("generation");
    fixture
        .registry
        .compare_and_transition(
            &fixture.identity.agent_id,
            running,
            AgentLifecycle::Draining,
        )
        .expect("actual lifecycle closes admission");
    let owner = fixture.owner.take().expect("owner");
    let task = tokio::spawn(owner.run(
        std::sync::Arc::clone(&fixture.state),
        fixture.cancellation.clone(),
    ));
    assert!(matches!(pending.await, Err(Error::NotReady)));
    assert_eq!(retained_bytes(&fixture), before);
    fixture.cancellation.cancel();
    task.await.expect("join").expect("shutdown");
}
