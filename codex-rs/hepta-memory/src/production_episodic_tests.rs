#[cfg(unix)]
use std::sync::Arc;

use pretty_assertions::assert_eq;

use super::test_support::Fixture;
use super::test_support::fixture;
use crate::CognitiveRecoveryRequirement;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::MemoryVerification;
#[cfg(unix)]
use crate::ProductionDurableWriter;
use crate::StableMemoryId;
use crate::cognitive_test_support;
use crate::episodic_test_support::GOLDEN;
use crate::episodic_test_support::SourceWitness;
use crate::episodic_test_support::TestResult;

#[tokio::test]
async fn committed_import_preserves_replay_and_enforces_recovery_backend() -> TestResult {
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
    let witness = SourceWitness::current(GOLDEN);
    let committed = capability
        .import_episodic_snapshot(&access, &CognitiveScope::AgentPrivate, GOLDEN, &witness)
        .await?;
    let id = StableMemoryId::parse(&committed.bindings[0].memory_id)?;
    let original_memory = store.latest_memory(&access, &id).await?;
    assert_eq!(original_memory.content, "Use route blue.");
    assert_eq!(original_memory.verification, MemoryVerification::Verified);
    let candidates = store
        .retrieve_memory_candidates(
            &access,
            &crate::RetrievalRequest::new("route blue", /*now_unix_seconds*/ 100),
        )
        .await?;
    assert_eq!(
        candidates
            .candidates
            .iter()
            .map(|candidate| candidate.memory.id.memory_id.clone())
            .collect::<Vec<_>>(),
        vec![id.clone()]
    );
    let cut = writer.recovery_anchor().await?;
    // Lost-response replay is supported on every platform, even when the
    // platform cannot admit a descriptor-bound cold recovery.
    let replay = capability
        .import_episodic_snapshot(&access, &CognitiveScope::AgentPrivate, GOLDEN, &witness)
        .await?;
    assert_eq!(replay, committed);
    assert_eq!(writer.recovery_anchor().await?, cut);
    assert_eq!(store.latest_memory(&access, &id).await?, original_memory);
    drop(capability);
    drop(writer); // The client loses the response before its own state advances.
    store.close().await;
    let layout = cognitive_test_support::layout(&directory, &authority.agent_id);
    #[cfg(not(unix))]
    let before = super::test_support::recovery_source_image(layout.cognitive_root())?;
    let recovery = CognitiveStore::open_with_recovery(
        &layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        &authority,
        verifier.as_ref(),
    )
    .await;
    #[cfg(not(unix))]
    {
        // The retained-descriptor backend is unavailable on this platform.
        // Refusal must preserve the committed source and must not activate a
        // replacement generation.
        assert!(matches!(
            recovery,
            Err(crate::CognitiveRecoveryError::Indeterminate(message))
                if message == codex_state::SqliteRecoveryError::Indeterminate.to_string()
        ));
        assert_eq!(
            super::test_support::recovery_source_image(layout.cognitive_root())?,
            before
        );
    }
    #[cfg(unix)]
    {
        let recovered = recovery?;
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
        let replay = writer
            .cognitive_mutation_capability()?
            .import_episodic_snapshot(&access, &CognitiveScope::AgentPrivate, GOLDEN, &witness)
            .await?;
        assert_eq!(replay, committed);
        assert_eq!(writer.recovery_anchor().await?, cut);
        assert_eq!(
            recovered.latest_memory(&access, &id).await?,
            original_memory
        );
    }
    Ok(())
}
