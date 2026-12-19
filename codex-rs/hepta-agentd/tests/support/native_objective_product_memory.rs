//! Real Memory/KG transaction and HNMF observation for ObjectiveStart.
//! The seed store is dropped before Agentd starts; all later assignments use
//! the single configured Ledger owner. No fixture principal grants usefulness.
use std::path::Path;
use std::sync::Arc;

use codex_hepta_agentd::CognitiveRetrievalLearningSink;
use codex_hepta_agentd::CurrentMemoryRetrievalContext;
use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::*;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramNodeV1;
use codex_hepta_memory_retrieval::EngramPopulationV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_memory_retrieval::EngramSupportV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use super::TestResult;
use super::owners;

struct CurrentRetrieval {
    owner: AgentId,
    body_generation: u64,
    context: RetrievalExecutionContextV1,
}

impl CurrentMemoryRetrievalContext for CurrentRetrieval {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != self.body_generation {
            return Err("retrieval capture fixture owner or generation changed".into());
        }
        Ok(self.context.clone())
    }
}

#[derive(Clone)]
pub(super) struct MemoryEvidence {
    pub write: CognitiveWriteReceipt,
    pub approved_snapshot: Digest32,
    pub support_digest: Digest32,
    pub context_item: codex_hepta_agentd::CognitiveContextItem,
}

pub(super) struct ObjectiveMemory {
    pub current: Arc<dyn CurrentMemoryRetrievalContext>,
    pub learning: Arc<CognitiveRetrievalLearningSink>,
    pub evidence: MemoryEvidence,
}

pub(super) async fn seed(
    seed: &CognitiveStore,
    root: &Path,
    now_ms: u64,
    body_generation: u64,
    objective_digest: Digest32,
) -> TestResult<ObjectiveMemory> {
    let owner = seed.owner_agent_id().clone();
    let access = CognitiveAccess::agent_private(owner.clone());
    let seconds = i64::try_from(now_ms / 1_000)?;
    let content = "kumquat is verified evidence for the Objective product path";
    let write = seed
        .remember_with_kg(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "objective.product.memory-and-kg".into(),
                content: content.as_bytes().to_vec(),
                observed_at_unix_seconds: seconds,
            },
            &MemoryDraft {
                stable_key: "objective.product.verified-memory".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: content.into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: Vec::new(),
                },
            },
            &KgFactSetDraft {
                entities: vec![
                    KgEntityFactDraft {
                        key: "kumquat".into(),
                        entity_type: "cue".into(),
                        label: "kumquat".into(),
                    },
                    KgEntityFactDraft {
                        key: "evidence".into(),
                        entity_type: "result".into(),
                        label: "verified evidence".into(),
                    },
                ],
                relations: vec![KgRelationFactDraft {
                    key: "kumquat-supports-evidence".into(),
                    from_entity_key: "kumquat".into(),
                    to_entity_key: "evidence".into(),
                    relation: "causes".into(),
                }],
            },
        )
        .await?;
    let memory = &write.memory;
    let cut = seed
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, seconds)
        .await?;
    let approved_snapshot = cut.snapshot().snapshot_digest;
    let policy = sqlite_owner_retrieval_policy_v1()?;
    let external = Digest32::of_bytes(b"objective-product-retrieval-owner");
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("purpose:native-capture-retrieval")?,
        memory_ledger_frontier: cut.frontiers().memory,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        tombstone_frontier: cut.frontiers().tombstone,
        source_ledger_frontier: cut.frontiers().source,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(1)?,
        prompt_registry_revision: Revision::new(1)?,
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let vector_digest = vector.digest();
    let engram = EngramSnapshotV1::new(
        vector_digest,
        Digest32::of_bytes(b"native-capture-retrieval-fixture-engram"),
        vec![EngramNodeV1 {
            node_id: StableId::new("node:native-capture-retrieval")?,
            population: EngramPopulationV1::SemanticConcept,
            support: vec![EngramSupportV1 {
                record_id: StableId::new(memory.id.memory_id.as_str())?,
                record_revision: Revision::new(memory.id.revision)?,
            }],
            threshold: FixedQ32::ZERO,
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: vector_digest,
        }],
        Vec::new(),
    )?;
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector,
        objective_digest,
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: engram,
        dynamics_policy: EngramDynamicsPolicyV1::product_default()?,
    };
    context.validate()?;
    let observation = seed
        .observe_memory_retrieval(&access, &RetrievalRequest::new("kumquat", seconds))
        .await?;
    let execution = execute_owner_observation(
        &observation,
        &cut,
        &context,
        Digest32::of_bytes(b"kumquat"),
        now_ms,
        now_ms
            .checked_add(5_000)
            .ok_or("retrieval lease overflow")?,
    )?;
    let selections = &execution.recall.packet.selections;
    if selections.len() != 1
        || selections[0].record_id.as_str() != memory.id.memory_id.as_str()
        || selections[0].record_revision.get() != memory.id.revision
    {
        return Err("Objective input must come from the exact real Memory selection".into());
    }
    if write.projection.entity_count != 2
        || write.projection.relation_count != 1
        || write.projection.node_count != 2
        || write.projection.edge_count != 1
    {
        return Err("Objective input did not publish the exact Memory/KG projection".into());
    }
    let mut support = b"hepta.objective-product.memory-kg-support.v1\0".to_vec();
    support.extend_from_slice(approved_snapshot.as_array());
    support.extend_from_slice(&serde_json::to_vec(&write)?);
    let context_item = codex_hepta_agentd::CognitiveContextItem {
        memory_id: memory.id.memory_id.as_str().into(),
        revision: memory.id.revision,
        content: memory.content.clone(),
        content_sha256: memory.content_sha256.as_str().into(),
    };
    let (writer, _) = owners::learning_with_objective(
        &root.join("retrieval-learning"),
        owners::WitnessMode::Writable,
        now_ms,
        Digest32::of_bytes(b"native-retrieval-capture-assignment-ledger"),
        objective_digest,
    )?;
    Ok(ObjectiveMemory {
        current: Arc::new(CurrentRetrieval {
            owner,
            body_generation,
            context,
        }),
        learning: Arc::new(CognitiveRetrievalLearningSink::new(writer)),
        evidence: MemoryEvidence {
            write,
            approved_snapshot,
            support_digest: Digest32::of_bytes(&support),
            context_item,
        },
    })
}
