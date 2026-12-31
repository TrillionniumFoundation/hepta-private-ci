//! Existing owner transitions, exercised with the sealed external proposal.
//! These are in-process transitions and historical reads, not crash recovery.
use codex_hepta_infer_worker_host::{ExternalMcpAdoptedCellHeadV1,
    ExternalMcpCellAdoptionErrorV1, ExternalMcpCellPredictionErrorV1};
use codex_hepta_memory::CognitiveStore;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_neuron::CellStateOwnerV1;
use codex_hepta_types::AuthorityPosture;
use crate::{TestResult, external_live};
use crate::external_adoption::AdoptionFixture;

pub async fn reject_stale(case: &mut AdoptionFixture, live: &external_live::ExternalLive) -> TestResult<()> {
    let state = case.state.owner.snapshot(&case.state.scope)?;
    let bundle = case.fixture.bundles.current().cloned();
    let bundle_head = case.fixture.bundles.head_digest();
    std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
        &case.state.owner, &case.transition)?, None);
    let mut stale = case.transition.clone();
    stale.expected.revision += 1;
    let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
        (&mut case.fixture.bundles, &mut case.state.owner),
        (&mut case.predecessor, &mut case.published.head),
        (&case.fixture.selector.verifier, &case.selection), &stale);
    assert!(case.proposal.adopt_published(&live.store, &mut owners).await.is_err());
    drop(owners);
    std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, state);
    std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());
    std::assert_eq!(case.fixture.bundles.head_digest(), bundle_head);
    std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
        &case.state.owner, &case.transition)?, None);
    let current = case.fixture.artifacts.current_artifact_view_v2(
        &case.published.manifest.manifest.artifact_id, crate::q24_publication::milliseconds()?)?;
    std::assert_eq!(current.manifest(), &case.published.manifest);
    Ok(())
}

pub async fn adopt(case: &mut AdoptionFixture, live: &external_live::ExternalLive)
    -> TestResult<ExternalMcpAdoptedCellHeadV1>
{
    let before = case.state.owner.snapshot(&case.state.scope)?;
    let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
        (&mut case.fixture.bundles, &mut case.state.owner),
        (&mut case.predecessor, &mut case.published.head),
        (&case.fixture.selector.verifier, &case.selection), &case.transition);
    let adopted = case.proposal.adopt_published(&live.store, &mut owners).await?;
    drop(owners);
    std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
        &case.state.owner, &case.transition)?.as_ref(), Some(adopted.receipt()));
    std::assert_eq!(case.fixture.bundles.current(), Some(adopted.receipt().successor_bundle()));
    let current = case.state.owner.snapshot(&case.state.scope)?;
    std::assert_eq!(current.definition_digest, case.transition.successor.semantic_digest()?);
    std::assert_eq!((current.writer_epoch, current.revision), (before.writer_epoch + 1, before.revision + 1));
    assert!(current.checkpoint.is_none());
    std::assert_eq!(current.source_frontier, before.source_frontier);
    std::assert_eq!(adopted.receipt().state_receipt().generation(), case.transition.successor.runtime.generation);
    std::assert_eq!(adopted.training_source_binding_digest(), case.training_source_binding);
    std::assert_eq!(adopted.authority(), AuthorityPosture::DENY_ALL);
    std::assert_eq!(adopted.receipt().authority(), AuthorityPosture::DENY_ALL);
    let mut owner = adopted.receipt().current_use(
        (&case.fixture.artifacts, &case.fixture.bundles, &case.state.owner),
        &mut case.published.head, (&case.fixture.selector.verifier, &case.selection));
    let old = case.observed.predict_adopted(&live.store, &live.store, &adopted, &mut owner).await
        .err().ok_or("old-generation physical batch accepted by adopted head")?;
    assert!(matches!(&old, ExternalMcpCellPredictionErrorV1::AfterPrediction { .. }));
    std::assert_eq!(old.attempt().ok_or("old generation owner attempt missing")?.owner_calls(), 1);
    assert!(!old.attempt().ok_or("old generation attempt missing")?.output_returned_before_final_source_admission());
    drop(owner);
    Ok(adopted)
}

pub async fn other_registered_store(live: &external_live::ExternalLive) -> TestResult<CognitiveStore> {
    // DriverHost registered this second agent and opened its independent source
    // store before starting Agentd. Opening it does not replace process HOME.
    let fleet = HeptaFleetRoot::parse(live.host.root.path().canonicalize()?.join("fleet"))?;
    let layout = fleet.layout().agent(live.consumer.agent_id());
    let other = CognitiveStore::open(&layout).await?;
    std::assert_eq!(other.owner_agent_id(), live.consumer.agent_id());
    assert_ne!(other.owner_agent_id(), live.store.owner_agent_id());
    Ok(other)
}

pub async fn reject_wrong_source_owner(case: &mut AdoptionFixture,
    live: &external_live::ExternalLive, other: &CognitiveStore) -> TestResult<()>
{
    case.proposal.revalidate_source(&live.store).await?;
    let state = case.state.owner.snapshot(&case.state.scope)?;
    let bundle = case.fixture.bundles.current().cloned();
    let bundle_head = case.fixture.bundles.head_digest();
    std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
        &case.state.owner, &case.transition)?, None);
    let mut owners = case.plan.bind_owners(&case.fixture.artifacts,
        (&mut case.fixture.bundles, &mut case.state.owner),
        (&mut case.predecessor, &mut case.published.head),
        (&case.fixture.selector.verifier, &case.selection), &case.transition);
    let rejected = case.proposal.adopt_published(other, &mut owners).await
        .err().ok_or("a different actual Memory owner admitted the training source")?;
    assert!(matches!(&rejected, ExternalMcpCellAdoptionErrorV1::Source(_)));
    assert!(rejected.adopted_receipt().is_none());
    drop(owners);
    std::assert_eq!(case.state.owner.snapshot(&case.state.scope)?, state);
    std::assert_eq!(case.fixture.bundles.current(), bundle.as_ref());
    std::assert_eq!(case.fixture.bundles.head_digest(), bundle_head);
    std::assert_eq!(case.plan.acknowledged_receipt(&case.fixture.bundles,
        &case.state.owner, &case.transition)?, None);
    let current = case.fixture.artifacts.current_artifact_view_v2(
        &case.published.manifest.manifest.artifact_id, crate::q24_publication::milliseconds()?)?;
    std::assert_eq!(current.manifest(), &case.published.manifest);
    case.proposal.revalidate_source(&live.store).await?;
    Ok(())
}
