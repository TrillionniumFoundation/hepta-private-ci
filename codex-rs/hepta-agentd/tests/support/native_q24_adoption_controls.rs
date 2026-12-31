//! Actual local owner transition controls. These are process-memory semantics;
//! no durable cross-owner transaction or candidate-quality claim is exercised.
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_types::AuthorityPosture;
use crate::{TestResult, live};
use crate::adoption_fixture::AdoptionFixture;

pub async fn rejects_stale_preparation(case: &mut AdoptionFixture, live: &live::Live) -> TestResult<()> {
    let before_state = case.state.owner.snapshot(&case.state.scope)?;
    let before_bundle = case.fixture.bundles.current().cloned();
    let before_head = case.fixture.bundles.head_digest();
    std::assert_eq!(case.plan.acknowledged_receipt(
        &case.fixture.bundles, &case.state.owner, &case.transition)?, None);
    let mut stale = case.transition.clone();
    stale.expected.revision += 1;
    let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
        (&mut case.fixture.bundles, &mut case.state.owner),
        (&mut case.predecessor, &mut case.published.head),
        (&case.fixture.selector.verifier, &case.selection), &stale);
    assert!(case.proposal.adopt_published(&live.store, &mut owners).await.is_err());
    drop(owners);
    std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, before_state);
    std::assert_eq!(case.fixture.bundles.current(), before_bundle.as_ref());
    std::assert_eq!(case.fixture.bundles.head_digest(), before_head);
    std::assert_eq!(case.plan.acknowledged_receipt(
        &case.fixture.bundles, &case.state.owner, &case.transition)?, None);
    // The already published artifact remains genuinely CURRENT after failure.
    let current = case.fixture.artifacts.current_artifact_view_v2(
        &case.published.manifest.manifest.artifact_id, crate::q24_publication::milliseconds()?)?;
    std::assert_eq!(current.manifest(), &case.published.manifest);
    Ok(())
}

pub async fn adopt(case: &mut AdoptionFixture, live: &live::Live) -> TestResult<NativeAdoptedCellHeadV1> {
    let before = case.state.owner.snapshot(&case.state.scope)?;
    let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
        (&mut case.fixture.bundles, &mut case.state.owner),
        (&mut case.predecessor, &mut case.published.head),
        (&case.fixture.selector.verifier, &case.selection), &case.transition);
    let adopted = case.proposal.adopt_published(&live.store, &mut owners).await?;
    drop(owners);
    let receipt = adopted.receipt();
    std::assert_eq!(case.plan.acknowledged_receipt(
        &case.fixture.bundles, &case.state.owner, &case.transition)?.as_ref(), Some(receipt));
    std::assert_eq!(case.fixture.bundles.current(), Some(receipt.successor_bundle()));
    let current = case.state.owner.snapshot(&case.state.scope)?;
    std::assert_eq!(current.definition_digest, case.transition.successor.semantic_digest()?);
    std::assert_eq!(current.writer_epoch, before.writer_epoch + 1);
    std::assert_eq!(current.revision, before.revision + 1);
    assert!(current.checkpoint.is_none());
    std::assert_eq!(current.source_frontier, before.source_frontier);
    std::assert_eq!(receipt.state_receipt().generation(), case.transition.successor.runtime.generation);
    std::assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(adopted.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(adopted.training_source_binding_digest(), case.observed.source_binding_digest());
    let mut current = receipt.current_use(
        (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
        &mut case.published.head, (&case.fixture.selector.verifier, &case.selection),
    );
    let old = case.observed.predict_adopted(&live.store, &live.control,
        &case.original_profile, &adopted, &mut current).await;
    assert!(matches!(old, Err(NativeCellHeadPredictionErrorV1::AfterPrediction { .. })));
    Ok(adopted)
}
