use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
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
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::CurrentMemoryRetrievalContext;

use crate::cognitive_context::CognitiveContextError;
use crate::cognitive_context::read_with_retrieval_context;

#[derive(Clone)]
struct SwitchingContext {
    owner: AgentId,
    generation: u64,
    first: RetrievalExecutionContextV1,
    later: RetrievalExecutionContextV1,
    switch_after_first: bool,
    calls: Arc<AtomicUsize>,
}

impl CurrentMemoryRetrievalContext for SwitchingContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != self.generation {
            return Err("wrong retrieval host identity".to_string());
        }
        let call = self.calls.fetch_add(1, Ordering::SeqCst);
        if self.switch_after_first && call > 0 {
            Ok(self.later.clone())
        } else {
            Ok(self.first.clone())
        }
    }
}

struct MutatingOwnerContext {
    owner: AgentId,
    store: CognitiveStore,
    context: RetrievalExecutionContextV1,
    mutate_on_call: usize,
    calls: AtomicUsize,
}

impl CurrentMemoryRetrievalContext for MutatingOwnerContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("wrong retrieval host identity".to_string());
        }
        if self.calls.fetch_add(1, Ordering::SeqCst) == self.mutate_on_call {
            tokio::runtime::Handle::current()
                .block_on(self.store.append_source(
                    &CognitiveAccess::agent_private(owner.clone()),
                    &SourceDraft {
                        scope: CognitiveScope::AgentPrivate,
                        kind: LedgerSourceKind::ExplicitMemoryDirective,
                        event_key: "source-during-context-validation".to_string(),
                        content:
                            b"owner source changed during external context validation".to_vec(),
                        observed_at_unix_seconds: 100,
                    },
                ))
                .map_err(|error| error.to_string())?;
        }
        Ok(self.context.clone())
    }
}

async fn fixture(
    suffix: u16,
) -> (
    tempfile::TempDir,
    CognitiveStore,
    AgentId,
    RetrievalExecutionContextV1,
    String,
) {
    let temp = tempfile::tempdir().unwrap();
    let fleet = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet).unwrap();
    // The macOS TMPDIR may contain /var -> /private/var indirection.
    // Resolve the fixture parent; production canonical-path checks remain strict.
    let fleet = std::fs::canonicalize(&fleet).unwrap();
    let owner = AgentId::parse(format!("00000000-0000-4000-8000-{suffix:012}")).unwrap();
    let layout = HeptaFleetRoot::parse(fleet).unwrap().layout().agent(&owner);
    let store = CognitiveStore::open(&layout).await.unwrap();
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(
            &access,
            &SourceDraft {
                scope: scope.clone(),
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "hnmf-context-test".to_string(),
                content: b"lemon evidence".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .unwrap();
    let first = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "first".to_string(),
                revision: MemoryRevisionDraft {
                    scope: scope.clone(),
                    content: "lemon first".to_string(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: 100,
                    valid_to_unix_seconds: None,
                    citations: vec![citation.clone()],
                },
            },
        )
        .await
        .unwrap();
    let second = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "second".to_string(),
                revision: MemoryRevisionDraft {
                    scope: scope.clone(),
                    content: "lemon second".to_string(),
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: 100,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await
        .unwrap();

    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs();
    let now = i64::try_from(now).unwrap();
    let cut = store.lane_c_snapshot(&access, &scope, now).await.unwrap();
    let retrieval_policy = sqlite_owner_retrieval_policy_v1().unwrap();
    let profile = retrieval_policy.digest();
    let external = Digest32::of_bytes(b"hnmf-context-external");
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("purpose:agentd-hnmf-context").unwrap(),
        memory_ledger_frontier: cut.frontiers().memory,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        tombstone_frontier: cut.frontiers().tombstone,
        source_ledger_frontier: cut.frontiers().source,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(1).unwrap(),
        prompt_registry_revision: Revision::new(1).unwrap(),
        retrieval_profile_digest: profile,
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let vector_digest = vector.digest();
    // Deliberately support only the second memory. HNMF recall must narrow the
    // full owner-generated candidate set to this record before learned ranking.
    let node = EngramNodeV1 {
        node_id: StableId::new("node:second").unwrap(),
        population: EngramPopulationV1::SemanticConcept,
        support: vec![EngramSupportV1 {
            record_id: StableId::new(second.id.memory_id.as_str()).unwrap(),
            record_revision: Revision::new(second.id.revision).unwrap(),
        }],
        threshold: codex_hepta_types::FixedQ32::ZERO,
        confidence: ProbabilityQ32::ONE,
        generation_vector_digest: vector_digest,
    };
    let engram_snapshot = EngramSnapshotV1::new(
        vector_digest,
        Digest32::of_bytes(b"agentd-hnmf-engram-generation"),
        vec![node],
        Vec::new(),
    )
    .unwrap();
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector,
        objective_digest: Digest32::of_bytes(b"retrieve relevant verified memory"),
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy,
        engram_snapshot,
        dynamics_policy: EngramDynamicsPolicyV1::product_default().unwrap(),
    };
    context.validate().unwrap();
    (
        temp,
        store,
        owner,
        context,
        first.id.memory_id.as_str().to_string(),
    )
}

#[tokio::test]
async fn current_hnmf_context_filters_owner_candidates_before_delivery() {
    let (_temp, store, owner, context, excluded_id) = fixture(131).await;
    let expected_id = context.engram_snapshot.nodes[0].support[0]
        .record_id
        .as_str()
        .to_string();
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: context.clone(),
        later: context,
        switch_after_first: false,
        calls: Arc::new(AtomicUsize::new(0)),
    });
    let result = read_with_retrieval_context(&store, &owner, 1, "lemon", 4, None, Some(&provider))
        .await
        .unwrap();
    assert_eq!(result.items.len(), 1);
    assert_eq!(result.items[0].memory_id, expected_id);
    assert_ne!(result.items[0].memory_id, excluded_id);
}

#[tokio::test]
async fn changed_hnmf_context_before_publication_fails_closed() {
    let (_temp, store, owner, first, _excluded_id) = fixture(132).await;
    let mut later = first.clone();
    later.objective_digest = Digest32::of_bytes(b"changed objective");
    later.validate().unwrap();
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first,
        later,
        switch_after_first: true,
        calls: Arc::new(AtomicUsize::new(0)),
    });
    assert!(matches!(
        read_with_retrieval_context(&store, &owner, 1, "lemon", 4, None, Some(&provider),).await,
        Err(CognitiveContextError::RetrievalContextUnavailable)
    ));
}

#[tokio::test]
async fn final_use_revalidation_rejects_changed_hnmf_context() {
    let (_temp, store, owner, first, _) = fixture(133).await;
    let stable: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: first.clone(),
        later: first.clone(),
        switch_after_first: false,
        calls: Arc::new(AtomicUsize::new(0)),
    });
    let snapshot = read_with_retrieval_context(&store, &owner, 1, "lemon", 4, None, Some(&stable))
        .await
        .unwrap();
    let accepted = crate::cognitive_context::revalidate_with_retrieval_context(
        crate::cognitive_context::test_context_plans(),
        &store,
        &owner,
        &snapshot.snapshot_digest,
        &snapshot.read_digest,
        snapshot.omitted_records,
        &snapshot.items,
        snapshot.plan.as_ref(),
        None,
        1,
        Some(&stable),
    )
    .await
    .unwrap();
    assert_eq!(accepted.read_digest, snapshot.read_digest);
    let mut changed = first;
    changed.objective_digest = Digest32::of_bytes(b"changed after publication");
    let changed: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: changed.clone(),
        later: changed,
        switch_after_first: false,
        calls: Arc::new(AtomicUsize::new(0)),
    });
    let rejected = crate::cognitive_context::revalidate_with_retrieval_context(
        crate::cognitive_context::test_context_plans(),
        &store,
        &owner,
        &snapshot.snapshot_digest,
        &snapshot.read_digest,
        snapshot.omitted_records,
        &snapshot.items,
        snapshot.plan.as_ref(),
        None,
        1,
        Some(&changed),
    )
    .await;
    assert!(matches!(
        rejected,
        Err(CognitiveContextError::Store(
            codex_hepta_memory::CognitiveStoreError::Conflict(_)
        ))
    ));
}

#[tokio::test]
async fn owner_drift_during_hnmf_publication_validation_fails_closed() {
    let (_temp, store, owner, context, _) = fixture(134).await;
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(MutatingOwnerContext {
        owner: owner.clone(),
        store: store.clone(),
        context,
        mutate_on_call: 1,
        calls: AtomicUsize::new(0),
    });
    let result =
        read_with_retrieval_context(&store, &owner, 1, "lemon", 4, None, Some(&provider)).await;
    assert!(
        matches!(
            &result,
            Err(CognitiveContextError::Store(
                codex_hepta_memory::CognitiveStoreError::Conflict(_)
            ))
        ),
        "owner drift must fail publication: {result:?}"
    );
}

#[tokio::test]
async fn owner_drift_during_hnmf_final_use_validation_fails_closed() {
    let (_temp, store, owner, context, _) = fixture(135).await;
    let stable: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: context.clone(),
        later: context.clone(),
        switch_after_first: false,
        calls: Arc::new(AtomicUsize::new(0)),
    });
    let response = read_with_retrieval_context(&store, &owner, 1, "lemon", 4, None, Some(&stable))
        .await
        .unwrap();
    let mutating: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(MutatingOwnerContext {
        owner: owner.clone(),
        store: store.clone(),
        context,
        mutate_on_call: 1,
        calls: AtomicUsize::new(0),
    });
    let result = crate::cognitive_context::revalidate_with_retrieval_context(
        crate::cognitive_context::test_context_plans(),
        &store,
        &owner,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        None,
        1,
        Some(&mutating),
    )
    .await;
    assert!(
        matches!(
            &result,
            Err(CognitiveContextError::Store(
                codex_hepta_memory::CognitiveStoreError::Conflict(_)
            ))
        ),
        "owner drift must fail final use: {result:?}"
    );
}

#[tokio::test]
async fn owner_drift_during_hnmf_wrapper_validation_fails_closed() {
    let (_temp, store, owner, context, _) = fixture(136).await;
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(MutatingOwnerContext {
        owner: owner.clone(),
        store: store.clone(),
        context,
        mutate_on_call: 2,
        calls: AtomicUsize::new(0),
    });
    let result =
        read_with_retrieval_context(&store, &owner, 1, "lemon", 4, None, Some(&provider)).await;
    assert!(
        matches!(
            &result,
            Err(CognitiveContextError::Store(
                codex_hepta_memory::CognitiveStoreError::Conflict(_)
            ))
        ),
        "owner drift must fail publication: {result:?}"
    );
}

#[derive(Clone, Copy)]
enum FinalUseLeaseBoundary {
    StillCurrent,
    ExpiredDuringCoreRead,
}

struct FinalUseLeaseContext {
    owner: AgentId,
    context: RetrievalExecutionContextV1,
    plans: Arc<crate::cognitive_context::ContextPlanningHostV1>,
    calls: Arc<AtomicUsize>,
    boundary: FinalUseLeaseBoundary,
}

impl CurrentMemoryRetrievalContext for FinalUseLeaseContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("wrong retrieval host identity".to_string());
        }
        let call = self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        if call == 1 && matches!(self.boundary, FinalUseLeaseBoundary::ExpiredDuringCoreRead) {
            // Advance only this private fixture's lease boundary while the
            // real core read is awaiting its retrieval-context provider.
            let mut leases = self.plans.leases.lock().unwrap();
            assert_eq!(leases.len(), 1);
            leases.values_mut().next().unwrap().expires_at = std::time::Instant::now();
        }
        Ok(self.context.clone())
    }
}

async fn check_final_use_lease_boundary(boundary: FinalUseLeaseBoundary) {
    let (_temp, store, owner, context, _) = fixture(/*suffix*/ 137).await;
    let plans = Arc::new(crate::cognitive_context::ContextPlanningHostV1::default());
    let stable: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(SwitchingContext {
        owner: owner.clone(),
        generation: 1,
        first: context.clone(),
        later: context.clone(),
        switch_after_first: false,
        calls: Arc::default(),
    });
    let response = crate::cognitive_context::read_with_retrieval_context_and_learning(
        &plans,
        &store,
        &owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        Some(&stable),
        /*learning_sink*/ None,
        /*request_id*/ None,
    )
    .await
    .unwrap();
    {
        // Control the fixture clock boundary without sleeps or a global lease.
        let mut leases = plans.leases.lock().unwrap();
        assert_eq!(leases.len(), 1);
        leases.values_mut().next().unwrap().expires_at = std::time::Instant::now()
            .checked_add(std::time::Duration::from_secs(/*secs*/ 3_600))
            .unwrap();
    }
    let calls = Arc::new(AtomicUsize::default());
    let provider: Arc<dyn CurrentMemoryRetrievalContext> = Arc::new(FinalUseLeaseContext {
        owner: owner.clone(),
        context,
        plans: Arc::clone(&plans),
        calls: Arc::clone(&calls),
        boundary,
    });
    let result = crate::cognitive_context::revalidate_with_retrieval_context(
        &plans,
        &store,
        &owner,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        /*body_generation*/ 1,
        Some(&provider),
    )
    .await;
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    match boundary {
        FinalUseLeaseBoundary::StillCurrent => assert_eq!(
            result.unwrap(),
            crate::CognitiveContextRevalidation {
                snapshot_digest: response.snapshot_digest,
                read_digest: response.read_digest,
                verified_item_count: u16::try_from(response.items.len()).unwrap(),
            }
        ),
        FinalUseLeaseBoundary::ExpiredDuringCoreRead => {
            let error = result.unwrap_err();
            let CognitiveContextError::Store(codex_hepta_memory::CognitiveStoreError::Conflict(
                message,
            )) = error
            else {
                panic!("expected the original lease conflict, got {error:?}");
            };
            assert_eq!(message, "context plan monotonic lease expired");
        }
    }
}

#[tokio::test]
async fn final_use_rejects_lease_expired_during_awaited_core_read() {
    check_final_use_lease_boundary(FinalUseLeaseBoundary::ExpiredDuringCoreRead).await;
}

#[tokio::test]
async fn final_use_preserves_success_while_original_lease_is_current() {
    check_final_use_lease_boundary(FinalUseLeaseBoundary::StillCurrent).await;
}
