//! Exercise the product evidence reader against real durable, multi-memory writes.
//! This covers its SQLite observation contract without activating an Agentd writer.

use anyhow::Result;
use codex_hepta_memory::CognitiveWriteReceipt;
use codex_hepta_memory::KgEntityFactDraft;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::KgRelationFactDraft;
use pretty_assertions::assert_eq;

use super::AGENT_A;
use super::AgentFixture;
use super::CognitiveAccess;
use super::CognitiveScope;
use super::CognitiveStore;
use super::FleetHarness;
use super::ForgetMemoryDraft;
use super::KgProjectionEvidence;
use super::LedgerSourceKind;
use super::MemoryDraft;
use super::MemoryLifecycleState;
use super::MemoryRevisionDraft;
use super::MemoryVerification;
use super::SourceDraft;
use super::read_kg_sqlite_evidence;

fn source(event_key: &str, content: &str) -> SourceDraft {
    SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: event_key.to_string(),
        content: content.as_bytes().to_vec(),
        observed_at_unix_seconds: 100,
    }
}

fn revision(content: &str) -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
        content: content.to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: 100,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    }
}

fn deadline_facts(project: &str, weekday: &str) -> KgFactSetDraft {
    let weekday_key = weekday.to_ascii_lowercase();
    KgFactSetDraft {
        entities: vec![
            KgEntityFactDraft {
                key: project.to_string(),
                entity_type: "project".to_string(),
                label: project.to_string(),
            },
            KgEntityFactDraft {
                key: weekday_key.clone(),
                entity_type: "weekday".to_string(),
                label: weekday.to_string(),
            },
        ],
        relations: vec![KgRelationFactDraft {
            key: "deadline".to_string(),
            from_entity_key: project.to_string(),
            to_entity_key: weekday_key,
            relation: "deadline_is".to_string(),
        }],
    }
}

async fn assert_current_evidence(
    agent: &AgentFixture,
    receipt: &CognitiveWriteReceipt,
    expected_counts: [u64; 5],
) -> Result<()> {
    let actual = read_kg_sqlite_evidence(
        agent,
        receipt.memory.id.memory_id.as_str(),
        receipt.memory.id.revision,
        receipt.source.source_id.as_str(),
    )
    .await?;
    let projection = &receipt.projection;
    assert_eq!(
        actual,
        KgProjectionEvidence {
            generation: projection.generation.get(),
            fact_count: projection.entity_count + projection.relation_count,
            entity_count: projection.entity_count,
            relation_count: projection.relation_count,
            node_count: projection.node_count,
            edge_count: projection.edge_count,
            fact_set_sha256: projection.fact_set_sha256.as_str().to_string(),
            input_heads_sha256: projection.input_heads_sha256.as_str().to_string(),
            output_sha256: projection.output_sha256.as_str().to_string(),
            generation_sha256: projection.generation_sha256.as_str().to_string(),
            publication_sha256: projection.publication_sha256.as_str().to_string(),
        },
    );
    assert_eq!(
        [
            actual.generation,
            actual.entity_count,
            actual.relation_count,
            actual.node_count,
            actual.edge_count,
        ],
        expected_counts,
    );
    Ok(())
}

#[tokio::test]
async fn sqlite_projection_evidence_tracks_two_memories_through_correction_and_tombstone()
-> Result<()> {
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register(AGENT_A, "kg-multi-memory-evidence")?;
    let store = CognitiveStore::open(&agent.layout).await?;
    assert_eq!(store.owner_agent_id(), &agent.agent_id);
    let access = CognitiveAccess::agent_private(agent.agent_id.clone());

    let first_content = "Project Aurora is due Friday.";
    let first = store
        .remember_with_kg(
            &access,
            &source("multi-memory-first", first_content),
            &MemoryDraft {
                stable_key: "multi-memory-aurora".to_string(),
                revision: revision(first_content),
            },
            &deadline_facts("aurora", "Friday"),
        )
        .await?;
    assert_current_evidence(&agent, &first, /*expected_counts*/ [1, 2, 1, 2, 1]).await?;

    let second_content = "Project Borealis is due Tuesday.";
    let second = store
        .remember_with_kg(
            &access,
            &source("multi-memory-second", second_content),
            &MemoryDraft {
                stable_key: "multi-memory-borealis".to_string(),
                revision: revision(second_content),
            },
            &deadline_facts("borealis", "Tuesday"),
        )
        .await?;
    assert_ne!(first.memory.id.memory_id, second.memory.id.memory_id);
    assert_ne!(first.source, second.source);
    assert_current_evidence(&agent, &second, /*expected_counts*/ [2, 2, 1, 4, 2]).await?;

    // Replace the first memory's two entities and edge with one entity. The
    // second memory's two entities and edge must remain in the same scope.
    let corrected_content = "Project Aurora no longer has a deadline.";
    let corrected = store
        .correct_with_kg(
            &access,
            &first.memory.id.memory_id,
            first.memory.id.revision,
            &source("multi-memory-correct", corrected_content),
            &revision(corrected_content),
            &KgFactSetDraft {
                entities: vec![KgEntityFactDraft {
                    key: "aurora".to_string(),
                    entity_type: "project".to_string(),
                    label: "aurora".to_string(),
                }],
                relations: Vec::new(),
            },
        )
        .await?;
    assert_eq!(corrected.memory.id.revision, 2);
    assert_current_evidence(&agent, &corrected, /*expected_counts*/ [3, 1, 0, 3, 1]).await?;

    let reason = "Withdraw Project Aurora only.";
    let forgotten = store
        .forget_with_kg(
            &access,
            &corrected.memory.id.memory_id,
            corrected.memory.id.revision,
            &source("multi-memory-forget", reason),
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: reason.to_string(),
                valid_from_unix_seconds: 100,
                citations: Vec::new(),
            },
        )
        .await?;
    assert_eq!(forgotten.memory.id.revision, 3);
    assert_eq!(
        forgotten.memory.lifecycle,
        MemoryLifecycleState::Tombstoned {
            reason: reason.to_string(),
        },
    );
    assert_current_evidence(&agent, &forgotten, /*expected_counts*/ [4, 0, 0, 2, 1]).await?;
    assert_eq!(
        store
            .latest_memory(&access, &second.memory.id.memory_id)
            .await?,
        second.memory,
    );
    store.close().await;

    // Reopen through the real owner verifier; a valid tombstone must not erase
    // the unrelated memory or its persisted projection evidence.
    let reopened = CognitiveStore::open(&agent.layout).await?;
    assert_current_evidence(&agent, &forgotten, /*expected_counts*/ [4, 0, 0, 2, 1]).await?;
    assert_eq!(
        reopened
            .latest_memory(&access, &first.memory.id.memory_id)
            .await?,
        forgotten.memory,
    );
    assert_eq!(
        reopened
            .latest_memory(&access, &second.memory.id.memory_id)
            .await?,
        second.memory,
    );
    reopened.close().await;
    Ok(())
}
