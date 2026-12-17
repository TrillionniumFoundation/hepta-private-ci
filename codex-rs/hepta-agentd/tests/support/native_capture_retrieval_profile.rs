//! Explicit temporary retrieval owner for the physical capture fixture.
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

use crate::TestResult;
use crate::owners;

struct CurrentRetrieval {
    owner: AgentId,
    context: RetrievalExecutionContextV1,
}

impl CurrentMemoryRetrievalContext for CurrentRetrieval {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("retrieval capture fixture owner or generation changed".into());
        }
        Ok(self.context.clone())
    }
}

pub(super) async fn enroll(
    seed: &CognitiveStore,
    root: &Path,
    now_ms: u64,
) -> TestResult<(
    Arc<dyn CurrentMemoryRetrievalContext>,
    Arc<CognitiveRetrievalLearningSink>,
)> {
    let owner = seed.owner_agent_id().clone();
    let access = CognitiveAccess::agent_private(owner.clone());
    let seconds = i64::try_from(now_ms / 1_000)?;
    let citation = seed
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "native.capture.retrieval.source".into(),
                content: b"kumquat is the verified retrieval capture cue".to_vec(),
                observed_at_unix_seconds: seconds,
            },
        )
        .await?;
    let memory = seed
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "native.capture.retrieval.memory".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: "kumquat is the verified retrieval capture cue".into(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: seconds,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await?;
    let cut = seed
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, seconds)
        .await?;
    let policy = sqlite_owner_retrieval_policy_v1()?;
    let external = Digest32::of_bytes(b"native-capture-retrieval-fixture-external");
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
        objective_digest: owners::digest("native-objective"),
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: engram,
        dynamics_policy: EngramDynamicsPolicyV1::product_default()?,
    };
    context.validate()?;
    let (writer, _) = owners::learning_with_binding(
        &root.join("retrieval-learning"),
        owners::WitnessMode::Writable,
        now_ms,
        Digest32::of_bytes(b"native-retrieval-capture-assignment-ledger"),
    )?;
    Ok((
        Arc::new(CurrentRetrieval { owner, context }),
        Arc::new(CognitiveRetrievalLearningSink::new(writer)),
    ))
}
