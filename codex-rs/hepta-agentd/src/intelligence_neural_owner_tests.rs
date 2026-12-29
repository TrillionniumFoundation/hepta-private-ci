use super::*;
use std::sync::Arc;
use std::sync::atomic::Ordering;

#[path = "intelligence_neural_owner_test_support.rs"]
mod support;
use support::CellOwnerFixture;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_live_neural_receipt_is_the_current_original_cell_commit() {
    let (mut fixture, evaluation_trust) = signed::signed_fixture();
    // An exact retry retains the original signed evidence and activated trust.
    // A second signed_fixture would create a different time-bound trust digest.
    let original_evaluation = fixture.inputs.signed_evaluation.clone();
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let owner = Arc::new(CellOwnerFixture::new(temp.path(), &fixture));
    // A fallback to the old supplied sparse input would fail. The live path
    // must use the actual host-owned input bound to the two real prefix stages.
    fixture.inputs.neural_tick.ndu_digest = digest("unused-legacy-neural-input");
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("evaluation trust")
        .with_neural_owner(owner.clone())
        .expect("original installed neural owner");
    let result = runner
        .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
        .await
        .expect("actual canonical continuation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = result else {
        panic!("ready");
    };
    let observed = owner
        .observed
        .lock()
        .expect("observation")
        .clone()
        .expect("commit");
    assert_eq!(owner.snapshot().await, observed.partition_snapshot);
    assert_eq!(
        (
            prepared.envelope.run_id,
            prepared.envelope.objective_digest,
            prepared.envelope.utility_receipt_digest,
            prepared.envelope.neural_receipt_digest,
        ),
        (
            owner.input.scope.run_id.clone(),
            owner.input.objective_digest,
            owner.input.ndu_snapshot_digest,
            observed.receipt.checkpoint_after,
        )
    );
    assert_eq!(
        observed
            .partition_snapshot
            .checkpoint
            .as_ref()
            .expect("current state")
            .digest(),
        observed.receipt.checkpoint_after,
    );
    assert_eq!(owner.model_calls.load(Ordering::SeqCst), 1);
    let journal = std::fs::read(temp.path().join("cell.journal")).expect("journal");
    let witness = std::fs::read(temp.path().join("cell.witness")).expect("witness");

    let (mut retry, _) = signed::signed_fixture();
    retry.inputs.signed_evaluation = original_evaluation;
    retry.inputs.neural_tick.ndu_digest = digest("unused-legacy-neural-input");
    let result = runner
        .prepare(&product_test_coordinator(), retry.request, retry.inputs)
        .await
        .expect("exact current committed replay");
    let AgentdIntelligenceProductOutcomeV1::Ready(replayed) = result else {
        panic!("ready replay");
    };
    assert_eq!(
        replayed.envelope.neural_receipt_digest,
        observed.receipt.checkpoint_after
    );
    assert_eq!(owner.snapshot().await, observed.partition_snapshot);
    assert_eq!(owner.model_calls.load(Ordering::SeqCst), 1);
    assert_eq!(
        std::fs::read(temp.path().join("cell.journal")).expect("journal"),
        journal
    );
    assert_eq!(
        std::fs::read(temp.path().join("cell.witness")).expect("witness"),
        witness
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_live_neural_binding_rejects_before_cell_inference_or_pending() {
    let (fixture, evaluation_trust) = signed::signed_fixture();
    let temp = tempfile::tempdir().expect("tempdir");
    let authority = temp.path().join("intelligence-authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let mut owner = CellOwnerFixture::new(temp.path(), &fixture);
    owner.input.ndu_snapshot_digest = digest("different-actual-ndu");
    let owner = Arc::new(owner);
    let original = owner.snapshot().await;
    let journal = std::fs::read(temp.path().join("cell.journal")).expect("journal");
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("evaluation trust")
        .with_neural_owner(owner.clone())
        .expect("host owner");
    assert!(matches!(
        runner
            .prepare(&product_test_coordinator(), fixture.request, fixture.inputs)
            .await,
        Err(AgentdIntelligenceProductError::Neural(
            AgentdCanonicalNeuralErrorV1::Canonical(
                CanonicalIntelligenceError::PredecessorMismatch
            ),
        )),
    ));
    assert_eq!(owner.snapshot().await, original);
    assert_eq!(owner.model_calls.load(Ordering::SeqCst), 0);
    assert!(owner.observed.lock().expect("observation").is_none());
    assert_eq!(
        std::fs::read(temp.path().join("cell.journal")).expect("journal"),
        journal
    );
}
