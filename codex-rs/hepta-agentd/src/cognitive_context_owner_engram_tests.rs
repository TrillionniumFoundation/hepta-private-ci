use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveEngramMutationV1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::ForgetMemoryDraft;
use codex_hepta_memory::KgEntityFactDraft;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_memory::StableMemoryId;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::CurrentMemoryRetrievalContext;
use crate::OwnerEngramRetrievalContext;
use crate::cognitive_context;
use crate::cognitive_context::source;

struct ExternalFixture {
    owner: AgentId,
    context: RetrievalExecutionContextV1,
    calls: AtomicUsize,
    on_call: Box<dyn Fn(usize) -> Result<(), String> + Send + Sync>,
}

impl CurrentMemoryRetrievalContext for ExternalFixture {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != 1 {
            return Err("fixture external owner/generation mismatch".to_string());
        }
        (self.on_call)(self.calls.fetch_add(1, Ordering::SeqCst))?;
        Ok(self.context.clone())
    }
}

struct Fixture {
    _temp: tempfile::TempDir,
    store: CognitiveStore,
    owner: AgentId,
    memory: StableMemoryId,
    context: RetrievalExecutionContextV1,
    now: i64,
}

fn source_draft(event: &str) -> SourceDraft {
    SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::ExplicitMemoryDirective,
        event_key: event.to_string(),
        content: event.as_bytes().to_vec(),
        observed_at_unix_seconds: 0,
    }
}

async fn fixture(suffix: u16) -> Fixture {
    let temp = tempfile::tempdir().expect("temp");
    let fleet = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet).expect("fleet");
    let owner = AgentId::parse(format!("00000000-0000-4000-8000-{suffix:012}")).expect("owner");
    let layout = HeptaFleetRoot::parse(std::fs::canonicalize(fleet).expect("canonical fleet"))
        .expect("fleet root")
        .layout()
        .agent(&owner);
    let store = CognitiveStore::open(&layout)
        .await
        .expect("same SQLite owner");
    let access = CognitiveAccess::agent_private(owner.clone());
    let now = super::now_seconds().expect("clock");
    let cut = store
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, now)
        .await
        .expect("cut");
    let publication = store
        .publish_engram_source(
            &access,
            &cut,
            CognitiveEngramMutationV1::Remember {
                source: &source_draft("lemon orchard evidence"),
                draft: &MemoryDraft {
                    stable_key: "lemon".to_string(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "lemon orchard evidence".to_string(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 0,
                        valid_to_unix_seconds: None,
                        citations: Vec::new(),
                    },
                },
                facts: &KgFactSetDraft {
                    entities: vec![KgEntityFactDraft {
                        key: "lemon".to_string(),
                        entity_type: "concept".to_string(),
                        label: "lemon".to_string(),
                    }],
                    relations: Vec::new(),
                },
            },
            now,
        )
        .await
        .expect("real durable publication");
    let cut = publication.source.cut();
    let policy = sqlite_owner_retrieval_policy_v1().expect("existing product policy");
    // These external owner values are fixtures. This test does not establish a
    // production provider for model, Prompt, encoder, compaction or authority.
    let external = Digest32::of_bytes(b"explicit external test owner");
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("test:agentd-owner-engram").expect("purpose"),
        memory_ledger_frontier: cut.frontiers().memory,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        tombstone_frontier: cut.frontiers().tombstone,
        source_ledger_frontier: cut.frontiers().source,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(/*value*/ 1).expect("fixture compact"),
        prompt_registry_revision: Revision::new(/*value*/ 1).expect("fixture Prompt"),
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let acquired = u64::try_from(now).expect("time") * 1000;
    let original = publication
        .source
        .bind_context(vector.clone(), acquired, acquired + 5_000)
        .expect("owner graph");
    // The original provider's graph remains a valid external input. It is
    // deliberately different, so the bound production graph must replace it.
    let mut fixture_nodes = original.nodes;
    for node in &mut fixture_nodes {
        node.threshold = FixedQ32::ZERO;
    }
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector.clone(),
        objective_digest: external,
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: EngramSnapshotV1::new(
            vector.digest(),
            external,
            fixture_nodes,
            original.synapses,
        )
        .expect("external graph fixture"),
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("original dynamics"),
    };
    context.validate().expect("original provider contract");
    Fixture {
        _temp: temp,
        store,
        owner,
        memory: publication.write.memory.id.memory_id,
        context,
        now,
    }
}

fn provider(
    fixture: &Fixture,
    context: RetrievalExecutionContextV1,
    on_call: impl Fn(usize) -> Result<(), String> + Send + Sync + 'static,
) -> Arc<dyn CurrentMemoryRetrievalContext> {
    Arc::new(OwnerEngramRetrievalContext::new(Arc::new(
        ExternalFixture {
            owner: fixture.owner.clone(),
            context,
            calls: AtomicUsize::new(0),
            on_call: Box::new(on_call),
        },
    )))
}

async fn read_context(
    fixture: &Fixture,
    current: &Arc<dyn CurrentMemoryRetrievalContext>,
) -> Result<crate::CognitiveContextSnapshot, super::CognitiveContextError> {
    cognitive_context::read_with_retrieval_context(
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        Some(current),
    )
    .await
}

async fn revalidate_context(
    fixture: &Fixture,
    current: &Arc<dyn CurrentMemoryRetrievalContext>,
    response: &crate::CognitiveContextSnapshot,
) -> Result<crate::CognitiveContextRevalidation, super::CognitiveContextError> {
    cognitive_context::revalidate_with_retrieval_context(
        cognitive_context::test_context_plans(),
        &fixture.store,
        &fixture.owner,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        /*body_generation*/ 1,
        Some(current),
    )
    .await
}

async fn revoke(store: &CognitiveStore, owner: &AgentId, memory: &StableMemoryId) {
    store
        .forget_with_kg(
            &CognitiveAccess::agent_private(owner.clone()),
            memory,
            /*expected_revision*/ 1,
            &source_draft("actual withdrawal"),
            &ForgetMemoryDraft {
                scope: CognitiveScope::AgentPrivate,
                reason: "actual withdrawal".to_string(),
                valid_from_unix_seconds: 0,
                citations: Vec::new(),
            },
        )
        .await
        .expect("original revoke commits");
}

#[tokio::test]
async fn owner_engram_context_uses_same_cut_and_delivers_v2_recall() {
    let fixture = fixture(/*suffix*/ 281).await;
    let current = provider(&fixture, fixture.context.clone(), |_| Ok(()));
    let owner_cut = source::read_owner_cut(
        &fixture.store,
        &fixture.owner,
        current.engram_source(),
        fixture.now,
    )
    .await
    .expect("real owner cut");
    let loaded = source::load(
        &current,
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
    )
    .await
    .expect("external context");
    let bound = owner_cut
        .bind(loaded, fixture.now)
        .expect("same-cut binding");
    let actual = fixture
        .store
        .read_current_engram_source(
            &CognitiveAccess::agent_private(fixture.owner.clone()),
            &CognitiveScope::AgentPrivate,
            fixture.now,
        )
        .await
        .expect("current owner");
    assert_eq!(owner_cut.cut(), actual.cut());
    let acquired = u64::try_from(fixture.now).expect("time") * 1000;
    assert_eq!(
        bound.context.engram_snapshot,
        actual
            .bind_context(
                fixture.context.generation_vector.clone(),
                acquired,
                acquired + 5_000
            )
            .expect("exact graph")
    );
    assert_ne!(
        bound.context.engram_snapshot,
        fixture.context.engram_snapshot
    );
    let response = read_context(&fixture, &current)
        .await
        .expect("actual owner read");
    // v2 projection activates the actual owner-derived graph. The consumer
    // must deliver a real item and retain same-owner validation at final use.
    assert_eq!(response.items.len(), 1);
    assert!(response.plan.as_ref().expect("plan").read_allowed);
    let validated = revalidate_context(&fixture, &current, &response)
        .await
        .expect("same owner final use");
    assert_eq!(validated.read_digest, response.read_digest);
    assert_eq!(validated.verified_item_count, 1);
}

#[tokio::test]
async fn owner_engram_context_rejects_cross_cut_without_rebasing_external_fields() {
    let fixture = fixture(/*suffix*/ 282).await;
    let current = provider(&fixture, fixture.context.clone(), |_| Ok(()));
    fixture
        .store
        .append_source(
            &CognitiveAccess::agent_private(fixture.owner.clone()),
            &source_draft("new durable source frontier"),
        )
        .await
        .expect("source write");
    let before = fixture
        .store
        .recovery_anchor()
        .await
        .expect("before rejected read");
    let result = read_context(&fixture, &current).await;
    assert!(matches!(
        result,
        Err(super::CognitiveContextError::Store(
            CognitiveStoreError::Conflict(_)
        ))
    ));
    assert_eq!(
        fixture
            .store
            .recovery_anchor()
            .await
            .expect("after rejected read"),
        before
    );
}

#[tokio::test]
async fn owner_engram_context_rechecks_revoke_before_publication() {
    let fixture = fixture(/*suffix*/ 283).await;
    let store = fixture.store.clone();
    let owner = fixture.owner.clone();
    let memory = fixture.memory.clone();
    let current = provider(&fixture, fixture.context.clone(), move |call| {
        if call == 1 {
            tokio::runtime::Handle::current().block_on(revoke(&store, &owner, &memory));
        }
        Ok(())
    });
    let before = fixture
        .store
        .recovery_anchor()
        .await
        .expect("before withdrawal");
    assert!(read_context(&fixture, &current).await.is_err());
    assert_ne!(
        fixture
            .store
            .recovery_anchor()
            .await
            .expect("withdrawal committed"),
        before
    );
}

#[tokio::test]
async fn owner_engram_context_rechecks_revoke_at_final_use() {
    let fixture = fixture(/*suffix*/ 284).await;
    let current = provider(&fixture, fixture.context.clone(), |_| Ok(()));
    let response = read_context(&fixture, &current)
        .await
        .expect("published read");
    revoke(&fixture.store, &fixture.owner, &fixture.memory).await;
    let after = fixture
        .store
        .recovery_anchor()
        .await
        .expect("revoked owner");
    assert!(
        revalidate_context(&fixture, &current, &response)
            .await
            .is_err()
    );
    assert_eq!(
        fixture
            .store
            .recovery_anchor()
            .await
            .expect("revalidation is read only"),
        after
    );
}

#[tokio::test]
async fn owner_engram_context_keeps_external_reread_and_error_priority() {
    let fixture = fixture(/*suffix*/ 285).await;
    let current = provider(&fixture, fixture.context.clone(), |call| {
        if call > 0 {
            Err("external authority revoked".to_string())
        } else {
            Ok(())
        }
    });
    assert!(matches!(
        read_context(&fixture, &current).await,
        Err(super::CognitiveContextError::RetrievalContextUnavailable)
    ));
    fixture
        .store
        .append_source(
            &CognitiveAccess::agent_private(fixture.owner.clone()),
            &source_draft("stale vector as well"),
        )
        .await
        .expect("actual drift");
    let refused = provider(&fixture, fixture.context.clone(), |_| {
        Err("external authority unavailable".to_string())
    });
    assert!(matches!(
        read_context(&fixture, &refused).await,
        Err(super::CognitiveContextError::RetrievalContextUnavailable)
    ));
}

#[tokio::test]
async fn owner_engram_context_rejects_observation_clock_rollback() {
    let fixture = fixture(/*suffix*/ 286).await;
    let current = provider(&fixture, fixture.context.clone(), |_| Ok(()));
    let later = source::read_owner_cut(
        &fixture.store,
        &fixture.owner,
        current.engram_source(),
        fixture.now + 1,
    )
    .await
    .expect("later actual cut");
    let expected = later
        .bind(
            source::load(
                &current,
                &fixture.store,
                &fixture.owner,
                /*body_generation*/ 1,
            )
            .await
            .expect("external"),
            fixture.now + 1,
        )
        .expect("bound later")
        .binding;
    let earlier = source::read_owner_cut(
        &fixture.store,
        &fixture.owner,
        current.engram_source(),
        fixture.now,
    )
    .await
    .expect("earlier identical durable cut");
    let actual = earlier
        .bind(
            source::load(
                &current,
                &fixture.store,
                &fixture.owner,
                /*body_generation*/ 1,
            )
            .await
            .expect("external"),
            fixture.now,
        )
        .expect("bound earlier")
        .binding;
    assert_eq!(actual.digest, expected.digest);
    assert!(
        matches!(actual.revalidate(expected), Err(super::CognitiveContextError::Store(CognitiveStoreError::Invalid(message))) if message == "snapshot clock regressed")
    );
}

#[tokio::test]
async fn owner_engram_context_unavailable_graph_keeps_the_original_writer() {
    let temp = tempfile::tempdir().expect("temp");
    let fleet = temp.path().join("fleet");
    std::fs::create_dir_all(&fleet).expect("fleet");
    let owner = AgentId::parse("00000000-0000-4000-8000-000000000287").expect("owner");
    let layout = HeptaFleetRoot::parse(std::fs::canonicalize(fleet).expect("canonical fleet"))
        .expect("fleet root")
        .layout()
        .agent(&owner);
    let store = CognitiveStore::open(&layout).await.expect("actual owner");
    let before = store.recovery_anchor().await.expect("before optional read");
    let unavailable = source::read_owner_cut(
        &store,
        &owner,
        crate::MemoryRetrievalEngramSource::CognitiveStore,
        super::now_seconds().expect("clock"),
    )
    .await;
    assert!(matches!(
        unavailable,
        Err(super::CognitiveContextError::RetrievalContextUnavailable)
    ));
    assert_eq!(
        store.recovery_anchor().await.expect("unchanged owner"),
        before
    );
    store
        .append_source(
            &CognitiveAccess::agent_private(owner),
            &source_draft("original writer remains usable"),
        )
        .await
        .expect("original writer");
    assert_ne!(
        store.recovery_anchor().await.expect("new original write"),
        before
    );
}
