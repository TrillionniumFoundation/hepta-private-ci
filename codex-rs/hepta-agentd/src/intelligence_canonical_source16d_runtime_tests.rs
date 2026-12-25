//! Source16d receipts cross the same durable RunStart and live owner gates.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn source16d_receipt_preserves_the_original_run_start_at_real_admission() {
    let fixture = runtime_source16d_evaluation_fixture(2, false).await;
    let admission = fixture
        .state
        .start_canonical_intelligence(&fixture.record)
        .await
        .expect("Source16d canonical preparation")
        .expect("configured host composition");
    assert_eq!(admission.disposition(), "canonical_ready");
    assert_eq!(admission.policy_receipt(), None);
    assert_eq!(admission.binding_digest(), None);
    let (snapshot, _, receipt) = run_state(&fixture).expect("real admitted run");
    assert_eq!(
        snapshot,
        crate::lane_b_runtime::revalidated_run_start_snapshot(&fixture.record)
            .expect("original durable projection")
    );
    assert_eq!(receipt.generation, 2);
    assert_eq!(receipt.phase, crate::RunPhase::ContextAttached);
    assert_eq!(fixture.provider.calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        fixture
            .journal
            .get(&fixture.record.snapshot.run_id)
            .expect("read"),
        Some(&fixture.record)
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn source16d_receipt_cannot_refresh_a_draining_original_owner() {
    let fixture = runtime_source16d_evaluation_fixture(2, true).await;
    assert!(
        fixture
            .state
            .start_canonical_intelligence(&fixture.record)
            .await
            .is_err()
    );
    assert_eq!(
        fixture
            .state
            .current_generation()
            .expect("draining generation"),
        3
    );
    assert_eq!(fixture.provider.calls.load(Ordering::SeqCst), 1);
    assert_no_admission(&fixture).await;
    assert_eq!(fixture.record.snapshot.generation, 2);
    assert_eq!(
        fixture
            .journal
            .get(&fixture.record.snapshot.run_id)
            .expect("read"),
        Some(&fixture.record)
    );
}
