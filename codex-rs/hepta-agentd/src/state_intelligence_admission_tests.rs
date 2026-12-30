//! Exercise the existing run owner after actual signed canonical preparation.
//! These owner-level tests do not claim production provider provisioning.

use super::*;
use crate::intelligence_product::tests::post_ready::PreparedPublishedFixture;
use crate::intelligence_product::tests::post_ready::prepare;
use std::sync::TryLockError;
use std::sync::mpsc;
use std::time::Duration;

struct ReleaseOnDrop(Option<mpsc::SyncSender<()>>);
impl Drop for ReleaseOnDrop {
    fn drop(&mut self) {
        if let Some(sender) = self.0.take() {
            let _ = sender.send(());
        }
    }
}

#[tokio::test]
async fn post_ready_permit_covers_actual_run_and_context_admission() {
    let (_state_root, _registry, state) = super::run_admission_tests::ready_fixture().await;
    let fixture = prepare(state.identity()).await;
    let other_slots = fixture
        .runner
        .occupy_worker_slots_for_test(3)
        .expect("other slots");
    assert!(matches!(
        fixture.runner.occupy_worker_slots_for_test(1),
        Err(crate::AgentdIntelligenceProductError::Busy),
    ));
    let snapshot = fixture.prepared.run_snapshot();
    let outcome = state
        .admit_prepared_intelligence(
            fixture.prepared,
            &fixture.budget,
            crate::authbus_ingress::now_ms().unwrap(),
        )
        .expect("actual bounded admission");
    let crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("expected attached run");
    };
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    assert_eq!(prepared.run_snapshot(), snapshot);
    assert!(state.runs.lock().unwrap().run(&snapshot.run_id).is_some());
    assert!(matches!(
        fixture.runner.occupy_worker_slots_for_test(1),
        Err(crate::AgentdIntelligenceProductError::Busy),
    ));
    drop(fixture.budget);
    drop(other_slots);
    drop(
        fixture
            .runner
            .occupy_worker_slots_for_test(4)
            .expect("all real work finished"),
    );
}

#[tokio::test]
async fn post_ready_run_lock_wait_rechecks_deadline_and_retains_the_permit() {
    let (_state_root, _registry, state) = super::run_admission_tests::ready_fixture().await;
    let state = Arc::new(state);
    let PreparedPublishedFixture {
        _root,
        runner,
        record,
        prepared,
        budget,
    } = prepare(state.identity()).await;
    let other_slots = runner.occupy_worker_slots_for_test(3).expect("other slots");
    let run_id = prepared.run_snapshot().run_id;
    let sampled_before_lock = crate::authbus_ingress::now_ms().unwrap();
    assert!(sampled_before_lock < record.authentication.expires_at_ms);
    let (release_tx, release_rx) = mpsc::sync_channel(1);
    let release = ReleaseOnDrop(Some(release_tx));
    let holder_state = Arc::clone(&state);
    let held_run_id = run_id.clone();
    let (locked_tx, locked_rx) = tokio::sync::oneshot::channel();
    let holder = tokio::task::spawn_blocking(move || {
        let held_run_owner = holder_state.runs.lock().expect("hold actual run owner");
        assert!(held_run_owner.run(&held_run_id).is_none());
        locked_tx.send(()).expect("actual run owner locked");
        release_rx
            .recv_timeout(Duration::from_secs(10))
            .expect("release on every test exit");
        assert!(held_run_owner.run(&held_run_id).is_none());
    });
    tokio::time::timeout(Duration::from_secs(1), locked_rx)
        .await
        .expect("holder entry")
        .expect("owner locked");
    let worker_state = Arc::clone(&state);
    let (entered, observed) = tokio::sync::oneshot::channel();
    let worker = tokio::task::spawn_blocking(move || {
        assert!(matches!(
            worker_state.runs.try_lock(),
            Err(TryLockError::WouldBlock)
        ));
        entered.send(()).expect("observe contended actual owner");
        worker_state.admit_prepared_intelligence(prepared, &budget, sampled_before_lock)
    });
    tokio::time::timeout(Duration::from_secs(1), observed)
        .await
        .expect("worker entry")
        .expect("entry notice");
    assert!(!worker.is_finished(), "actual owner remains locked");
    let remaining = record
        .authentication
        .expires_at_ms
        .saturating_sub(crate::authbus_ingress::now_ms().unwrap());
    tokio::time::sleep(Duration::from_millis(remaining + 10)).await;
    assert!(
        !worker.is_finished(),
        "timeout is not a stopped blocking worker"
    );
    assert!(matches!(
        runner.occupy_worker_slots_for_test(1),
        Err(crate::AgentdIntelligenceProductError::Busy),
    ));
    drop(release);
    let error = tokio::time::timeout(Duration::from_secs(2), worker)
        .await
        .expect("released owner completes")
        .expect("worker join")
        .expect_err("expired preparation cannot be admitted with an old timestamp");
    holder.await.expect("lock holder completed");
    assert!(error.to_string().contains("TimedOut"), "{error}");
    assert!(state.runs.lock().unwrap().run(&run_id).is_none());
    drop(other_slots);
    drop(
        runner
            .occupy_worker_slots_for_test(4)
            .expect("worker released original permit"),
    );
}
