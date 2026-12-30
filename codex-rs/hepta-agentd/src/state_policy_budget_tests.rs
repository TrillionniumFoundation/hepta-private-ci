//! Real signed Policy/Decision owners and the original published invocation
//! budget. A committed receipt is retained as recovery evidence, never authority.

use super::*;
use crate::intelligence_product::tests::post_ready::PreparedPublishedFixture;
use crate::intelligence_product::tests::post_ready::prepare;
use codex_hepta_types::Digest32;
use std::sync::mpsc;
use std::time::Duration;

#[path = "state_policy_budget_test_support.rs"]
mod policy;

struct ReleaseOnDrop(Option<mpsc::SyncSender<()>>);
impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        if let Some(sender) = self.0.take() {
            let _ = sender.send(());
        }
    }
}

#[tokio::test]
async fn post_ready_policy_commit_uses_actual_owner_and_the_original_live_budget() {
    let (_root, _registry, state) = super::run_admission_tests::ready_fixture().await;
    let policy = policy::prepare(state.identity()).expect("signed policy and durable writer");
    state
        .intuition_policy
        .set(Arc::clone(&policy.host))
        .map_err(|_| ())
        .unwrap();
    let fixture = prepare(state.identity()).await;
    let receipt = state
        .commit_intuition_policy_v3(
            policy.prepared,
            Digest32::ZERO,
            Some(policy.evidence),
            &fixture.budget,
        )
        .expect("real service commits under original invocation budget");
    let append = receipt.learning.as_ref().expect("durable append");
    assert_eq!(append.sequence.get(), 1);
    assert!(!receipt.decision.decision.authority.grants_any());
    assert_eq!(
        policy
            .learning
            .with_writer(|writer| writer.records().unwrap().len())
            .unwrap(),
        1
    );
    assert!(fixture.budget.admission_clock_ms().is_ok());
    let other = fixture.runner.occupy_worker_slots_for_test(3).unwrap();
    assert!(matches!(
        fixture.runner.occupy_worker_slots_for_test(1),
        Err(crate::AgentdIntelligenceProductError::Busy)
    ));
    drop(other);
}

#[tokio::test]
async fn post_ready_policy_writer_wait_rechecks_original_deadline_before_append() {
    let (_root, _registry, state) = super::run_admission_tests::ready_fixture().await;
    let state = Arc::new(state);
    let policy = policy::prepare(state.identity()).expect("signed policy and durable writer");
    state
        .intuition_policy
        .set(Arc::clone(&policy.host))
        .map_err(|_| ())
        .unwrap();
    let PreparedPublishedFixture {
        _root: _invocation_root,
        runner,
        record,
        prepared: _,
        budget,
    } = prepare(state.identity()).await;
    let other = runner.occupy_worker_slots_for_test(3).unwrap();
    let (release_tx, release_rx) = mpsc::sync_channel(1);
    let release = ReleaseOnDrop(Some(release_tx));
    let (locked_tx, locked_rx) = tokio::sync::oneshot::channel();
    let learning = Arc::clone(&policy.learning);
    let holder = tokio::task::spawn_blocking(move || {
        learning
            .with_writer(|_| {
                locked_tx.send(()).expect("actual writer locked");
                release_rx
                    .recv_timeout(Duration::from_secs(10))
                    .expect("release on every test exit");
            })
            .unwrap()
    });
    tokio::time::timeout(Duration::from_secs(1), locked_rx)
        .await
        .unwrap()
        .unwrap();
    let worker_state = Arc::clone(&state);
    let (entered_tx, entered_rx) = tokio::sync::oneshot::channel();
    let worker = tokio::task::spawn_blocking(move || {
        entered_tx.send(()).expect("service worker entered");
        worker_state
            .commit_intuition_policy_v3(
                policy.prepared,
                Digest32::ZERO,
                Some(policy.evidence),
                &budget,
            )
            .map_err(Box::new)
    });
    tokio::time::timeout(Duration::from_secs(1), entered_rx)
        .await
        .unwrap()
        .unwrap();
    let remaining = record
        .authentication
        .expires_at_ms
        .saturating_sub(crate::authbus_ingress::now_ms().unwrap());
    tokio::time::sleep(Duration::from_millis(remaining + 10)).await;
    assert!(
        !worker.is_finished(),
        "an expired timer does not stop a blocked writer"
    );
    assert!(matches!(
        runner.occupy_worker_slots_for_test(1),
        Err(crate::AgentdIntelligenceProductError::Busy)
    ));
    drop(release);
    let error = tokio::time::timeout(Duration::from_secs(2), worker)
        .await
        .unwrap()
        .unwrap()
        .expect_err("expired original invocation must not append after lock acquisition");
    holder.await.unwrap();
    assert!(
        matches!(error.as_ref(), crate::AgentdIntuitionServiceErrorV1::Policy(
        crate::AgentdIntuitionPolicyError::FinalClock(source)
    ) if source.to_string().contains("TimedOut")),
        "{error:?}"
    );
    assert_eq!(
        policy
            .learning
            .with_writer(|writer| writer.records().unwrap().len())
            .unwrap(),
        0
    );
    drop(other);
    drop(
        runner
            .occupy_worker_slots_for_test(4)
            .expect("actual worker finished"),
    );
}

#[tokio::test]
async fn post_ready_expired_run_admission_retains_the_actual_committed_policy_receipt() {
    let (_root, _registry, state) = super::run_admission_tests::ready_fixture().await;
    let policy = policy::prepare(state.identity()).expect("signed policy and durable writer");
    state
        .intuition_policy
        .set(Arc::clone(&policy.host))
        .map_err(|_| ())
        .unwrap();
    let fixture = prepare(state.identity()).await;
    let receipt = state
        .commit_intuition_policy_v3(
            policy.prepared,
            Digest32::ZERO,
            Some(policy.evidence),
            &fixture.budget,
        )
        .expect("real witnessed Decision commit");
    let append = receipt
        .learning
        .as_ref()
        .expect("acknowledged append")
        .clone();
    let run_id = fixture.prepared.run_snapshot().run_id;
    let remaining = fixture
        .record
        .authentication
        .expires_at_ms
        .saturating_sub(crate::authbus_ingress::now_ms().unwrap());
    tokio::time::sleep(Duration::from_millis(remaining + 10)).await;
    let result = state.admit_prepared_intelligence(
        fixture.prepared,
        &fixture.budget,
        crate::authbus_ingress::now_ms().unwrap(),
    );
    let error =
        crate::intuition_policy_service::finish_canonical_admission(result, Some(receipt.clone()))
            .expect_err("actual expired run admission follows an acknowledged policy commit");
    let crate::AgentdError::IntuitionPolicy(error) = error else {
        panic!("service must retain acknowledged policy evidence");
    };
    assert_eq!(error.acknowledged_policy_receipt(), Some(&receipt));
    let crate::AgentdIntuitionServiceErrorV1::AdmissionFailedAfterPolicy { receipt, source } =
        *error
    else {
        panic!("expected post-policy admission failure");
    };
    assert!(source.to_string().contains("TimedOut"), "{source}");
    assert_eq!(receipt.learning, Some(append));
    assert!(!receipt.decision.decision.authority.grants_any());
    assert_eq!(
        policy
            .learning
            .with_writer(|writer| writer.records().unwrap().len())
            .unwrap(),
        1
    );
    assert!(state.runs.lock().unwrap().run(&run_id).is_none());
}
