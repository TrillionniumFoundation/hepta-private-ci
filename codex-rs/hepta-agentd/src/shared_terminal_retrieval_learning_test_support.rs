//! Test policy inputs over the actual SQLite owner; no substitute store or writer.
use super::super::*;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramNodeV1;
use codex_hepta_memory_retrieval::EngramPopulationV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_memory_retrieval::EngramSupportV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::CurrentMemoryRetrievalContext;

pub(super) struct Context {
    identity: AgentdIdentity,
    store: CognitiveStore,
    context: RetrievalExecutionContextV1,
    pub memory_id: String,
    pub revision: u64,
    pub content_sha256: String,
    pub calls: AtomicUsize,
    pub mutate_on_call: AtomicUsize,
}

impl Context {
    pub async fn seed(store: &CognitiveStore, identity: &AgentdIdentity) -> Arc<Self> {
        let access = CognitiveAccess::agent_private(identity.agent_id.clone());
        let scope = CognitiveScope::AgentPrivate;
        let citation = store
            .append_source(
                &access,
                &SourceDraft {
                    scope: scope.clone(),
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "shared-retrieval-source".into(),
                    content: b"lemon evidence".to_vec(),
                    observed_at_unix_seconds: 100,
                },
            )
            .await
            .expect("original SQLite source");
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "shared-lemon".into(),
                    revision: MemoryRevisionDraft {
                        scope: scope.clone(),
                        content: "lemon shared memory".into(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 100,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await
            .expect("original SQLite memory");
        let now = i64::try_from(crate::authbus_ingress::now_ms().expect("clock") / 1000)
            .expect("seconds");
        let cut = store
            .lane_c_snapshot(&access, &scope, now)
            .await
            .expect("owner cut");
        let retrieval_policy = sqlite_owner_retrieval_policy_v1().expect("policy");
        let external = digest("shared-retrieval-external");
        let vector = LaneCGenerationVectorV1 {
            scope_id: cut.scope_id().clone(),
            purpose_id: StableId::new("purpose:shared-retrieval").expect("purpose"),
            memory_ledger_frontier: cut.frontiers().memory,
            knowledge_fact_frontier: cut.frontiers().knowledge_facts,
            tombstone_frontier: cut.frontiers().tombstone,
            source_ledger_frontier: cut.frontiers().source,
            knowledge_graph_generation: cut.frontiers().knowledge_graph,
            compact_checkpoint_generation: Generation::new(1).expect("generation"),
            prompt_registry_revision: Revision::new(1).expect("revision"),
            retrieval_profile_digest: retrieval_policy.digest(),
            encoder_preprocessor_digest: external,
            authority_epoch: 1,
            model_digest: external,
            tokenizer_digest: external,
            template_digest: external,
            tool_schema_digest: external,
        };
        let vector_digest = vector.digest();
        let node = EngramNodeV1 {
            node_id: StableId::new("node:shared-lemon").expect("node"),
            population: EngramPopulationV1::SemanticConcept,
            support: vec![EngramSupportV1 {
                record_id: StableId::new(memory.id.memory_id.as_str()).expect("memory ID"),
                record_revision: Revision::new(memory.id.revision).expect("memory revision"),
            }],
            threshold: FixedQ32::ZERO,
            confidence: ProbabilityQ32::ONE,
            generation_vector_digest: vector_digest,
        };
        let context = RetrievalExecutionContextV1 {
            generation_vector: vector,
            objective_digest: digest("native-objective"),
            approved_context_digest: cut.snapshot().snapshot_digest,
            cue_profile_digest: sqlite_owner_cue_profile_digest(),
            retrieval_policy,
            engram_snapshot: EngramSnapshotV1::new(
                vector_digest,
                digest("shared-retrieval-engram"),
                vec![node],
                Vec::new(),
            )
            .expect("engram"),
            dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("dynamics"),
        };
        context.validate().expect("current fixture context");
        Arc::new(Self {
            identity: identity.clone(),
            store: store.clone(),
            context,
            memory_id: memory.id.memory_id.as_str().to_string(),
            revision: memory.id.revision,
            content_sha256: memory.content_sha256.as_str().to_string(),
            calls: AtomicUsize::new(0),
            mutate_on_call: AtomicUsize::new(usize::MAX),
        })
    }
}

impl CurrentMemoryRetrievalContext for Context {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.identity.agent_id || body_generation != self.identity.spawn_generation {
            return Err("wrong retrieval host identity".into());
        }
        if self.calls.fetch_add(1, Ordering::SeqCst) == self.mutate_on_call.load(Ordering::SeqCst) {
            tokio::runtime::Handle::current()
                .block_on(self.store.append_source(
                    &CognitiveAccess::agent_private(owner.clone()),
                    &SourceDraft {
                        scope: CognitiveScope::AgentPrivate,
                        kind: LedgerSourceKind::ExplicitMemoryDirective,
                        event_key: "shared-source-drift".into(),
                        content: b"source changed before assignment".to_vec(),
                        observed_at_unix_seconds: 100,
                    },
                ))
                .map_err(|error| error.to_string())?;
        }
        Ok(self.context.clone())
    }
}

pub(super) fn learning_bytes(root: &Path) -> [Vec<u8>; 2] {
    ["ledger", "witness"].map(|name| {
        std::fs::read(root.join("learning").join(name)).expect("original learning bytes")
    })
}
