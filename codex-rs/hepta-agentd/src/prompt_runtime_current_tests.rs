use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveEngramMutationV1;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::KgEntityFactDraft;
use codex_hepta_memory::KgFactSetDraft;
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
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use crate::OwnerEngramRetrievalContext;
use crate::cognitive_context;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_prompt_registry::FactorSource;
use codex_hepta_prompt_registry::Lifecycle;
use codex_hepta_prompt_registry::PromptFactor;
use codex_hepta_prompt_registry::final_use_revoke_binding;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::collections::BTreeSet;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture id")
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn now_unix_ms() -> u64 {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_millis(),
    )
    .expect("bounded clock")
}

fn factor() -> PromptFactor {
    PromptFactor {
        factor_id: id("factor:retrieval-current"),
        proposer_id: id("proposer:retrieval-current"),
        semantic_version: id("v1"),
        semantic_purpose: "retrieve current evidence".to_string(),
        authority_class: "registered_prompt_factor".to_string(),
        eligible_objective_dimensions: vec![id("dimension:truth")],
        content_digest: digest("prompt retrieval current"),
        source: FactorSource::GovernedInternal,
        lifecycle: Lifecycle::Draft,
    }
}

fn revoke_prompt(
    pipeline: &AgentdPromptPipelineOwner,
    authority: &FinalUseAuthority,
    key: &SigningKey,
) {
    let actor = id("reviewer:retrieval-current");
    let scope = digest("scope:retrieval-current");
    let reason = digest("revoke prompt at actual owner");
    let now = now_unix_ms();
    let mut registry = pipeline.registry.lock().expect("registry owner");
    let current_factor = registry
        .registry()
        .expect("available registry")
        .factor(&factor().factor_id)
        .cloned()
        .expect("registered factor");
    let binding = final_use_revoke_binding(&current_factor, &actor, scope, reason, now)
        .expect("original final-use binding");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "authority:prompt-current".to_string(),
        authority_epoch: 1,
        grant_id: "grant:prompt-current-revoke".to_string(),
        nonce: [82; 32],
        binding,
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 30_000,
    };
    let signed = SignedFinalUseGrant {
        signature: key
            .sign(&grant.signing_bytes().expect("grant bytes"))
            .to_bytes()
            .to_vec(),
        grant,
    };
    registry
        .revoke_factor_final_use(
            authority,
            &signed,
            &current_factor.factor_id,
            &actor,
            scope,
            reason,
            now,
        )
        .expect("actual durable signed revocation");
}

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
    pipeline: Arc<AgentdPromptPipelineOwner>,
    authority: Arc<FinalUseAuthority>,
    key: SigningKey,
    store: CognitiveStore,
    owner: AgentId,
    context: RetrievalExecutionContextV1,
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
    let pipeline = Arc::new(
        AgentdPromptPipelineOwner::open_state_dirs(
            &temp.path().join("registry"),
            &temp.path().join("runtime"),
            /*maximum_registry_records*/ 64,
        )
        .expect("actual product pipeline"),
    );
    pipeline
        .registry
        .lock()
        .expect("original writer")
        .register_factor(factor())
        .expect("register factor");
    let prompt = pipeline.current_registry().expect("actual Prompt current");
    let key = SigningKey::from_bytes(&[81; 32]);
    let authority = Arc::new(
        FinalUseAuthority::open_state_dir(
            &temp.path().join("authority"),
            "authority:prompt-current".to_string(),
            key.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 1,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("original authority"),
    );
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
    let now = i64::try_from(now_unix_ms() / 1000).expect("seconds");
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
    // Memory and Prompt are actual owners. Other external components are fixtures;
    // this does not establish the complete production CURRENT provider.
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
        prompt_registry_revision: prompt.revision,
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
        pipeline,
        authority,
        key,
        store,
        owner,
        context,
    }
}

fn provider(
    fixture: &Fixture,
    on_call: impl Fn(usize) -> Result<(), String> + Send + Sync + 'static,
) -> Arc<dyn CurrentMemoryRetrievalContext> {
    Arc::new(PromptBoundRetrievalContext::new(
        Arc::clone(&fixture.pipeline),
        Arc::new(OwnerEngramRetrievalContext::new(Arc::new(
            ExternalFixture {
                owner: fixture.owner.clone(),
                context: fixture.context.clone(),
                calls: AtomicUsize::new(0),
                on_call: Box::new(on_call),
            },
        ))),
    ))
}

#[tokio::test]
async fn prompt_current_owner_reaches_memory_recall_and_revokes_final_use() {
    let fixture = fixture(/*suffix*/ 291).await;
    let current = provider(&fixture, |_| Ok(()));
    assert_eq!(
        current.engram_source(),
        MemoryRetrievalEngramSource::CognitiveStore
    );
    assert_eq!(
        current
            .current(&fixture.owner, /*body_generation*/ 1)
            .expect("actual current"),
        fixture.context
    );
    let anchor = fixture.store.recovery_anchor().await.expect("before read");
    let response = cognitive_context::read_with_retrieval_context(
        &fixture.store,
        &fixture.owner,
        /*body_generation*/ 1,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        Some(&current),
    )
    .await
    .expect("actual composed read");
    assert_eq!(response.items.len(), 1);
    assert!(response.plan.as_ref().expect("plan").read_allowed);
    let valid = cognitive_context::revalidate_with_retrieval_context(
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
        Some(&current),
    )
    .await
    .expect("actual final use");
    assert_eq!(valid.verified_item_count, 1);
    assert_eq!(
        fixture.store.recovery_anchor().await.expect("after read"),
        anchor
    );
    let before = fixture.pipeline.current_registry().expect("before revoke");
    revoke_prompt(&fixture.pipeline, &fixture.authority, &fixture.key);
    let after = fixture.pipeline.current_registry().expect("after revoke");
    assert!(after.revision > before.revision);
    assert_eq!(after.revocation_frontier, after.revision.get());
    assert_ne!(after.snapshot_digest, before.snapshot_digest);
    assert!(
        current
            .current(&fixture.owner, /*body_generation*/ 1)
            .is_err()
    );
    assert!(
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
            Some(&current)
        )
        .await
        .is_err()
    );
    assert_eq!(
        fixture
            .store
            .recovery_anchor()
            .await
            .expect("read-only rejection"),
        anchor
    );
}

#[tokio::test]
async fn prompt_current_owner_rejects_revocation_during_context_acquisition_and_publication() {
    for (suffix, revoke_at_call) in [(292, 0), (293, 1)] {
        let fixture = fixture(suffix).await;
        let pipeline = Arc::clone(&fixture.pipeline);
        let authority = Arc::clone(&fixture.authority);
        let key = fixture.key.clone();
        let current = provider(&fixture, move |call| {
            if call == revoke_at_call {
                revoke_prompt(&pipeline, &authority, &key);
            }
            Ok(())
        });
        let before = fixture
            .store
            .recovery_anchor()
            .await
            .expect("before rejected read");
        let response = cognitive_context::read_with_retrieval_context(
            &fixture.store,
            &fixture.owner,
            /*body_generation*/ 1,
            "lemon",
            /*limit*/ 4,
            /*ranker*/ None,
            Some(&current),
        )
        .await;
        assert!(matches!(
            response,
            Err(cognitive_context::CognitiveContextError::RetrievalContextUnavailable)
        ));
        assert_eq!(
            fixture
                .store
                .recovery_anchor()
                .await
                .expect("unchanged Memory owner"),
            before
        );
        assert!(
            fixture
                .pipeline
                .current_registry()
                .expect("committed Prompt revoke")
                .revocation_frontier
                > 0
        );
    }
}

#[test]
fn prompt_current_owner_rejects_busy_and_poisoned_lock_then_reopens_exact_state() {
    let temp = tempfile::tempdir().expect("temp");
    let registry_path = temp.path().join("registry");
    let runtime_path = temp.path().join("runtime");
    let pipeline = Arc::new(
        AgentdPromptPipelineOwner::open_state_dirs(
            &registry_path,
            &runtime_path,
            /*maximum_registry_records*/ 64,
        )
        .expect("actual owner"),
    );
    pipeline
        .registry
        .lock()
        .expect("writer")
        .register_factor(factor())
        .expect("actual publication");
    let before = pipeline.current_registry().expect("current");
    {
        let _held = pipeline.registry.lock().expect("original owner occupied");
        assert!(matches!(
            pipeline.current_registry(),
            Err(AgentdPromptPipelineError::CandidateSource(_))
        ));
    }
    assert_eq!(
        pipeline.current_registry().expect("current after release"),
        before
    );
    let poison_owner = Arc::clone(&pipeline);
    assert!(
        std::thread::spawn(move || {
            let _held = poison_owner.registry.lock().expect("lock to poison");
            panic!("intentional owner-thread failure");
        })
        .join()
        .is_err()
    );
    assert!(matches!(
        pipeline.current_registry(),
        Err(AgentdPromptPipelineError::StatePoisoned)
    ));
    drop(pipeline);
    let reopened = AgentdPromptPipelineOwner::open_state_dirs(
        &registry_path,
        &runtime_path,
        /*maximum_registry_records*/ 64,
    )
    .expect("original durable reopen");
    assert_eq!(
        reopened.current_registry().expect("reconciled current"),
        before
    );
}
