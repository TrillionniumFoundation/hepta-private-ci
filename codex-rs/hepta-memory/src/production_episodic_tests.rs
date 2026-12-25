use std::sync::Arc;

use pretty_assertions::assert_eq;

use super::test_support::Fixture;
use super::test_support::fixture;
use crate::CognitiveRecoveryRequirement;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::MemoryVerification;
use crate::ProductionDurableWriter;
use crate::StableMemoryId;
use crate::cognitive_test_support;
use crate::episodic_test_support::GOLDEN;
use crate::episodic_test_support::SourceWitness;
use crate::episodic_test_support::TestResult;

#[tokio::test]
async fn committed_import_reopens_and_reconciles_lost_response_without_rewriting() -> TestResult {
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
    drop(capability);
    drop(writer); // The client loses the response before its own state advances.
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
    drop(writer);
    recovered.close().await;
    directory.close()?;
    Ok(())
}

#[cfg(target_os = "linux")]
#[tokio::test]
async fn episodic_receipt_heads_and_withdrawal_survive_checkpoint_image_and_owner_reopen()
-> TestResult {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::PermissionsExt;

    use codex_state::SqliteConfig;
    use codex_utils_absolute_path::AbsolutePathBuf;

    use crate::EpisodicImportReceipt;
    use crate::MemoryLifecycleState;
    use crate::episodic_test_support::INITIAL;
    use crate::episodic_test_support::UPDATED;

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
    let initial = capability
        .import_episodic_snapshot(
            &access,
            &CognitiveScope::AgentPrivate,
            INITIAL,
            &SourceWitness::current(INITIAL),
        )
        .await?;
    let mut updated = SourceWitness::current(UPDATED);
    updated.authorize_withdrawal();
    let committed = capability
        .import_episodic_snapshot(&access, &CognitiveScope::AgentPrivate, UPDATED, &updated)
        .await?;
    assert_eq!(
        committed
            .bindings
            .iter()
            .map(|binding| (
                binding.source_id.as_str(),
                binding.memory_revision,
                binding.active,
            ))
            .collect::<Vec<_>>(),
        vec![
            ("source-a", 2, true),
            ("source-b", 2, false),
            ("source-c", 1, true)
        ],
    );
    assert_eq!(committed.bindings[2], initial.bindings[2]);
    let mut original_memories = Vec::new();
    for binding in &committed.bindings {
        let id = StableMemoryId::parse(&binding.memory_id)?;
        original_memories.push(store.latest_memory(&access, &id).await?);
    }
    assert_eq!(original_memories[0].content, "Use route green.");
    assert!(matches!(
        original_memories[1].lifecycle,
        MemoryLifecycleState::Tombstoned { .. }
    ));
    let cut = writer.recovery_anchor().await?;
    let layout = cognitive_test_support::layout(&directory, &authority.agent_id);
    let material = directory.path().join("independent-episodic-material");
    std::fs::create_dir(&material)?;
    std::fs::set_permissions(&material, std::fs::Permissions::from_mode(0o700))?;
    let destination = material.join("episodic.sqlite");
    let barrier = store.begin_checkpoint_barrier().await?;
    let image = CognitiveStore::capture_live_checkpoint_image(
        &layout,
        std::fs::metadata(store.path())?.uid(),
        &cut,
        &destination,
    )
    .await?;
    assert_eq!(image.cut(), &cut);
    barrier.rollback().await?;

    // The image is read-only evidence under this test user's custody, never a
    // replacement writer grant or a claim that Root installation was exercised.
    let config = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(material)?);
    let image_pool = config.open_read_only_pool(image.path()).await?;
    let image_store = CognitiveStore::from_read_only_pool(
        image_pool.clone(),
        authority.agent_id.clone(),
        image.path().to_path_buf(),
    );
    let encoded: String = sqlx::query_scalar(
        "SELECT e.payload_json FROM cognitive_local_outbox o
         JOIN cognitive_local_events e ON e.lease_id = o.lease_id
           AND e.occurrence_key = o.occurrence_key
         WHERE o.owner_agent_id = ? AND o.topic = ? AND e.event_kind = 'reconcile_committed'
         ORDER BY CAST(json_extract(e.payload_json, '$.generation') AS INTEGER) DESC LIMIT 1",
    )
    .bind(authority.agent_id.as_str())
    .bind(format!(
        "cognitive.episodic.snapshot:{}",
        committed.scope_binding
    ))
    .fetch_one(&image_pool)
    .await?;
    assert_eq!(
        serde_json::from_str::<EpisodicImportReceipt>(&encoded)?,
        committed
    );
    let mut retained_memories = Vec::new();
    for binding in &committed.bindings {
        let id = StableMemoryId::parse(&binding.memory_id)?;
        retained_memories.push(image_store.latest_memory(&access, &id).await?);
        let source_head: (i64, String) = sqlx::query_as(
            "SELECT source_revision, content_sha256 FROM source_ledger
             WHERE source_id = ? ORDER BY source_revision DESC LIMIT 1",
        )
        .bind(&binding.canonical_source_id)
        .fetch_one(&image_pool)
        .await?;
        assert_eq!(
            source_head,
            (
                i64::try_from(binding.canonical_source_revision)?,
                binding.source_content_sha256.clone(),
            ),
        );
    }
    assert_eq!(retained_memories, original_memories);
    image_store.close().await;
    drop(image_pool);
    let checked =
        CognitiveStore::verify_retained_checkpoint_image(&destination, &cut, image.sha256())
            .await?;
    assert_eq!(
        (checked.cut(), checked.sha256(), checked.bytes()),
        (image.cut(), image.sha256(), image.bytes()),
    );

    // Reopen the actual original owner store with the same live authority.
    // The image digest and serialized receipt do not authorize this recovery.
    drop(capability);
    drop(writer);
    store.close().await;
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
    let replay = writer
        .cognitive_mutation_capability()?
        .import_episodic_snapshot(&access, &CognitiveScope::AgentPrivate, UPDATED, &updated)
        .await?;
    assert_eq!(replay, committed);
    assert_eq!(writer.recovery_anchor().await?, cut);
    let mut recovered_memories = Vec::new();
    for binding in &replay.bindings {
        let id = StableMemoryId::parse(&binding.memory_id)?;
        recovered_memories.push(recovered.latest_memory(&access, &id).await?);
    }
    assert_eq!(recovered_memories, original_memories);
    drop(writer);
    recovered.close().await;
    Ok(())
}
