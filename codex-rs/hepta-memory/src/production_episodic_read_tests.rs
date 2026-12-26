use std::sync::Arc;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::test_support::Fixture;
use super::test_support::fixture;
use crate::CognitiveAccess;
use crate::CognitiveRecoveryRequirement;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::ProductionDurableWriter;
use crate::cognitive_test_support;
use crate::episodic_test_support::INITIAL;
use crate::episodic_test_support::SourceWitness;
use crate::episodic_test_support::TestResult;
use crate::episodic_test_support::UPDATED;
use crate::episodic_test_support::WITHDRAWN;

#[tokio::test]
async fn native_source_read_tracks_committed_updates_and_withdrawals_without_writing() -> TestResult
{
    let fixture = fixture().await?;
    let capability = fixture.writer.cognitive_mutation_capability()?;
    let initial = capability
        .import_episodic_snapshot(
            &fixture.access,
            &CognitiveScope::AgentPrivate,
            INITIAL,
            &SourceWitness::current(INITIAL),
        )
        .await?;
    let initial_cut = fixture.writer.recovery_anchor().await?;
    capability
        .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &initial)
        .await?;
    assert_eq!(fixture.writer.recovery_anchor().await?, initial_cut);

    let mut updated = SourceWitness::current(UPDATED);
    updated.authorize_withdrawal();
    let next = capability
        .import_episodic_snapshot(
            &fixture.access,
            &CognitiveScope::AgentPrivate,
            UPDATED,
            &updated,
        )
        .await?;
    let updated_cut = fixture.writer.recovery_anchor().await?;
    assert!(
        capability
            .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &initial)
            .await
            .is_err()
    );
    capability
        .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &next)
        .await?;
    assert_eq!(fixture.writer.recovery_anchor().await?, updated_cut);

    let mut withdrawn = SourceWitness::current(WITHDRAWN);
    withdrawn.authorize_withdrawal();
    let retired = capability
        .import_episodic_snapshot(
            &fixture.access,
            &CognitiveScope::AgentPrivate,
            WITHDRAWN,
            &withdrawn,
        )
        .await?;
    let retired_cut = fixture.writer.recovery_anchor().await?;
    assert!(
        capability
            .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &next)
            .await
            .is_err()
    );
    capability
        .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &retired)
        .await?;
    assert_eq!(fixture.writer.recovery_anchor().await?, retired_cut);
    drop(capability);
    fixture.close().await?;
    Ok(())
}

#[tokio::test]
async fn native_source_read_keeps_original_owner_and_live_writer_checks() -> TestResult {
    let fixture = fixture().await?;
    let capability = fixture.writer.cognitive_mutation_capability()?;
    let receipt = capability
        .import_episodic_snapshot(
            &fixture.access,
            &CognitiveScope::AgentPrivate,
            INITIAL,
            &SourceWitness::current(INITIAL),
        )
        .await?;
    let cut = fixture.writer.recovery_anchor().await?;
    let other =
        CognitiveAccess::agent_private(cognitive_test_support::agent_id(/*suffix*/ 81));
    assert!(
        capability
            .revalidate_episodic_receipt(&other, &CognitiveScope::AgentPrivate, &receipt)
            .await
            .is_err()
    );
    capability
        .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &receipt)
        .await?;
    fixture.live.store(false, Ordering::SeqCst);
    assert!(
        capability
            .revalidate_episodic_receipt(&fixture.access, &CognitiveScope::AgentPrivate, &receipt)
            .await
            .is_err()
    );
    assert_eq!(fixture.writer.recovery_anchor().await?, cut);
    drop(capability);
    fixture.close().await?;
    Ok(())
}

#[tokio::test]
async fn recovered_source_read_uses_the_original_observer_without_reimporting() -> TestResult {
    let Fixture {
        directory,
        store,
        writer,
        authority,
        verifier,
        access,
        ..
    } = fixture().await?;
    let capability = writer.cognitive_mutation_capability()?;
    let receipt = capability
        .import_episodic_snapshot(
            &access,
            &CognitiveScope::AgentPrivate,
            INITIAL,
            &SourceWitness::current(INITIAL),
        )
        .await?;
    let cut = writer.recovery_anchor().await?;
    drop(capability);
    drop(writer);
    store.close().await;
    let layout = cognitive_test_support::layout(&directory, &authority.agent_id);
    let recovered = CognitiveStore::open_with_recovery(
        &layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        &authority,
        verifier.as_ref(),
    )
    .await?;
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            recovered.clone(),
            authority,
            verifier,
            "episodic-original-writer",
            /*generation*/ 1,
        )
        .await?,
    );
    let capability = writer.cognitive_mutation_capability()?;
    capability
        .revalidate_episodic_receipt(&access, &CognitiveScope::AgentPrivate, &receipt)
        .await?;
    assert_eq!(writer.recovery_anchor().await?, cut);
    drop(capability);
    drop(writer);
    recovered.close().await;
    directory.close()?;
    Ok(())
}
