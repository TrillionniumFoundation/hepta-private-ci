//! Reuse the genuine signed supervisor and exact-cut SQLite fixture above.
//! Unrelated external CURRENT fields remain explicit test inputs, not product sources.

#[path = "memory_request_authority_tests.rs"]
mod memory_request;

use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::ProductionWriterError;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::sqlite_owner_cue_profile_digest;
use codex_hepta_memory::sqlite_owner_retrieval_policy_v1;
use codex_hepta_memory_retrieval::EngramDynamicsPolicyV1;
use codex_hepta_memory_retrieval::EngramSnapshotV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;

use super::*;
use crate::CurrentMemoryRetrievalContext;
use crate::ProductionAuthorityRetrievalContext;
use crate::cognitive_context;

struct ExternalContext {
    owner: AgentId,
    spawn: u64,
    context: RetrievalExecutionContextV1,
    on_read: Box<dyn Fn() -> Result<(), String> + Send + Sync>,
}

impl CurrentMemoryRetrievalContext for ExternalContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if owner != &self.owner || body_generation != self.spawn {
            return Err("external test context owner or spawn mismatch".to_string());
        }
        (self.on_read)()?;
        Ok(self.context.clone())
    }
}

async fn context(fixture: &SnapshotFixture) -> (Arc<CognitiveStore>, RetrievalExecutionContextV1) {
    let runtime = fixture.host.cognitive_runtime();
    let store = Arc::clone(
        runtime
            .available_store()
            .unwrap_or_else(|| panic!("exact existing owner")),
    );
    let now = i64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_else(|error| panic!("clock: {error:?}"))
            .as_secs(),
    )
    .unwrap_or_else(|error| panic!("bounded time: {error:?}"));
    let cut = store
        .lane_c_snapshot(
            &CognitiveAccess::agent_private(fixture.config.identity().agent_id.clone()),
            &CognitiveScope::AgentPrivate,
            now,
        )
        .await
        .unwrap_or_else(|error| panic!("real SQLite cut: {error:?}"));
    let external = Digest32::of_bytes(b"unrelated explicit external test generations");
    let policy = sqlite_owner_retrieval_policy_v1()
        .unwrap_or_else(|error| panic!("original policy: {error:?}"));
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("test:live-authority-read")
            .unwrap_or_else(|error| panic!("purpose: {error:?}")),
        memory_ledger_frontier: cut.frontiers().memory,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        tombstone_frontier: cut.frontiers().tombstone,
        source_ledger_frontier: cut.frontiers().source,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(/*value*/ 1)
            .unwrap_or_else(|error| panic!("external compact: {error:?}")),
        prompt_registry_revision: Revision::new(/*value*/ 1)
            .unwrap_or_else(|error| panic!("external prompt: {error:?}")),
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: fixture.host.writer().authority().authority_epoch,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector.clone(),
        objective_digest: external,
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: EngramSnapshotV1::new(vector.digest(), external, Vec::new(), Vec::new())
            .unwrap_or_else(|error| {
                panic!("empty external graph grants no read or effect authority: {error:?}")
            }),
        dynamics_policy: EngramDynamicsPolicyV1::product_default()
            .unwrap_or_else(|error| panic!("original dynamics: {error:?}")),
    };
    context
        .validate()
        .unwrap_or_else(|error| panic!("full original context contract: {error:?}"));
    (store, context)
}

fn provider(
    fixture: &SnapshotFixture,
    context: RetrievalExecutionContextV1,
    on_read: impl Fn() -> Result<(), String> + Send + Sync + 'static,
) -> Arc<dyn CurrentMemoryRetrievalContext> {
    Arc::new(
        ProductionAuthorityRetrievalContext::new(
            Arc::clone(&fixture.host),
            Arc::new(ExternalContext {
                owner: fixture.config.identity().agent_id.clone(),
                spawn: fixture.config.identity().spawn_generation,
                context,
                on_read: Box::new(on_read),
            }),
        )
        .unwrap_or_else(|error| {
            panic!("reuse the verified owner, without another writer: {error:?}")
        }),
    )
}

fn replace_signed(path: &Path, revoked: bool) {
    let mut signed: SignedProductionWriterBootstrapV1 = serde_json::from_slice(
        &fs::read(path)
            .unwrap_or_else(|error| panic!("current genuine signed publication: {error:?}")),
    )
    .unwrap_or_else(|error| panic!("bootstrap: {error:?}"));
    signed.claims.revoked = revoked;
    let key = SigningKey::from_bytes(&[47; 32]);
    signed.signature = key
        .sign(
            &production_writer_bootstrap_payload_v1(&signed.claims)
                .unwrap_or_else(|error| panic!("original payload: {error:?}")),
        )
        .to_bytes()
        .to_vec();
    let parent = path
        .parent()
        .unwrap_or_else(|| panic!("external authority directory"));
    let mut pending = tempfile::NamedTempFile::new_in(parent)
        .unwrap_or_else(|error| panic!("private successor: {error:?}"));
    pending
        .as_file()
        .set_permissions(fs::Permissions::from_mode(0o600))
        .unwrap_or_else(|error| panic!("private mode: {error:?}"));
    pending
        .write_all(
            &serde_json::to_vec(&signed).unwrap_or_else(|error| panic!("signed bytes: {error:?}")),
        )
        .unwrap_or_else(|error| panic!("write: {error:?}"));
    pending
        .as_file()
        .sync_all()
        .unwrap_or_else(|error| panic!("file sync: {error:?}"));
    pending
        .persist(path)
        .unwrap_or_else(|error| panic!("atomic external replacement: {error:?}"));
    fs::File::open(parent)
        .unwrap_or_else(|error| panic!("authority directory: {error:?}"))
        .sync_all()
        .unwrap_or_else(|error| panic!("directory sync: {error:?}"));
}

async fn read(
    fixture: &SnapshotFixture,
    store: &CognitiveStore,
    current: &Arc<dyn CurrentMemoryRetrievalContext>,
) -> Result<crate::CognitiveContextSnapshot, cognitive_context::CognitiveContextError> {
    cognitive_context::read_with_retrieval_context_and_learning(
        &fixture.state.context_plans,
        store,
        &fixture.config.identity().agent_id,
        fixture.config.identity().spawn_generation,
        "lemon",
        /*limit*/ 4,
        /*ranker*/ None,
        Some(current),
        /*learning_sink*/ None,
        /*request_id*/ None,
    )
    .await
}

#[tokio::test]
async fn live_authority_retrieval_preserves_context_and_distinct_spawn_lease() {
    let fixture = SnapshotFixture::with_prior_fleet_spawn(/*prior_spawn*/ true).await;
    let (store, original) = context(&fixture).await;
    let current = provider(&fixture, original.clone(), || Ok(()));
    let before = fixture
        .host
        .writer()
        .recovery_anchor()
        .await
        .expect("before read");
    assert_eq!(fixture.host.spawn_generation(), 5);
    assert_eq!(fixture.host.writer().generation(), 1);
    assert_eq!(
        current
            .current(
                &fixture.config.identity().agent_id,
                /*body_generation*/ 5
            )
            .expect("unchanged external context"),
        original
    );
    let response = read(&fixture, &store, &current)
        .await
        .expect("actual owner retrieval");
    assert!(
        response.items.is_empty(),
        "the authority adapter cannot invent content"
    );
    let acknowledged = cognitive_context::revalidate_with_retrieval_context(
        &fixture.state.context_plans,
        &store,
        &fixture.config.identity().agent_id,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        fixture.config.identity().spawn_generation,
        Some(&current),
    )
    .await
    .expect("actual final-use boundary");
    assert_eq!(
        acknowledged,
        crate::CognitiveContextRevalidation {
            snapshot_digest: response.snapshot_digest.clone(),
            read_digest: response.read_digest.clone(),
            verified_item_count: 0,
        }
    );
    assert!(!response.plan.as_ref().expect("original plan").read_allowed);
    assert_eq!(
        fixture
            .host
            .writer()
            .recovery_anchor()
            .await
            .expect("after read"),
        before
    );
    assert!(
        current
            .current(
                &fixture.config.identity().agent_id,
                /*body_generation*/ 1
            )
            .is_err()
    );
    let attached = fixture
        .config
        .with_production_writer_host(Arc::clone(&fixture.host))
        .expect("same writer")
        .with_cognitive_retrieval_context(current)
        .expect("exact attached authority");
    assert_eq!(attached.identity().spawn_generation, 5);
}

#[tokio::test]
async fn live_authority_signed_revoke_rejects_final_use_and_cannot_resurrect() {
    let fixture = SnapshotFixture::new().await;
    let (store, original) = context(&fixture).await;
    let current = provider(&fixture, original, || Ok(()));
    let response = read(&fixture, &store, &current)
        .await
        .expect("read before revocation");
    let before = fixture
        .host
        .writer()
        .recovery_anchor()
        .await
        .expect("before revoke");
    replace_signed(&fixture.verifier.source.path, /*revoked*/ true);
    let result = cognitive_context::revalidate_with_retrieval_context(
        &fixture.state.context_plans,
        &store,
        &fixture.config.identity().agent_id,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        fixture.config.identity().spawn_generation,
        Some(&current),
    )
    .await;
    assert!(matches!(
        result,
        Err(
            cognitive_context::CognitiveContextError::ProductionAuthority(
                ProductionWriterError::AuthorityRejected(_)
            )
        )
    ));
    replace_signed(&fixture.verifier.source.path, /*revoked*/ false);
    assert!(matches!(
        read(&fixture, &store, &current).await,
        Err(
            cognitive_context::CognitiveContextError::ProductionAuthority(
                ProductionWriterError::AuthorityRejected(_)
            )
        )
    ));
    assert_eq!(
        fixture
            .host
            .writer()
            .recovery_anchor()
            .await
            .expect("unchanged owner"),
        before
    );
}

#[tokio::test]
async fn live_authority_rechecks_signed_publication_after_provider_await() {
    let fixture = SnapshotFixture::new().await;
    let (store, original) = context(&fixture).await;
    let path = fixture.verifier.source.path.clone();
    let current = provider(&fixture, original, move || {
        replace_signed(&path, /*revoked*/ true);
        Ok(())
    });
    let before = fixture
        .host
        .writer()
        .recovery_anchor()
        .await
        .expect("before read");
    assert!(matches!(
        read(&fixture, &store, &current).await,
        Err(
            cognitive_context::CognitiveContextError::ProductionAuthority(
                ProductionWriterError::AuthorityRejected(_)
            )
        )
    ));
    assert_eq!(
        fixture
            .host
            .writer()
            .recovery_anchor()
            .await
            .expect("after refusal"),
        before
    );
}

#[tokio::test]
async fn live_authority_rejects_foreign_owner_attachment_and_stale_external_epoch() {
    let fixture = SnapshotFixture::new().await;
    let (store, mut original) = context(&fixture).await;
    let current = provider(&fixture, original.clone(), || Ok(()));
    let foreign = SnapshotFixture::new().await;
    assert!(
        foreign
            .config
            .with_production_writer_host(Arc::clone(&foreign.host))
            .expect("independent real owner")
            .with_cognitive_retrieval_context(current)
            .is_err()
    );
    original.generation_vector.authority_epoch += 1;
    original.engram_snapshot = EngramSnapshotV1::new(
        original.generation_vector.digest(),
        original.engram_snapshot.engram_generation_digest,
        Vec::new(),
        Vec::new(),
    )
    .expect("self-consistent external context with the wrong authority epoch");
    original
        .validate()
        .expect("wrong epoch is still structurally valid");
    let wrong_epoch = provider(&fixture, original, || Ok(()));
    assert!(matches!(
        read(&fixture, &store, &wrong_epoch).await,
        Err(cognitive_context::CognitiveContextError::RetrievalContextUnavailable)
    ));
    fixture
        .host
        .writer()
        .verify_current_authority()
        .await
        .expect("actual owner remains valid");
}

#[tokio::test]
async fn live_authority_exact_cut_reopen_requires_new_publication_lease() {
    let fixture = SnapshotFixture::new().await;
    let (store, original) = context(&fixture).await;
    let current = provider(&fixture, original.clone(), || Ok(()));
    let old_response = read(&fixture, &store, &current)
        .await
        .expect("old instance read");
    let writer = fixture.host.writer();
    let retained_cut = writer
        .recovery_anchor()
        .await
        .expect("independently retain exact cut");
    let authority = writer.authority().clone();
    let lease_id = writer.lease_id().to_string();
    let lease_generation = writer.generation();
    // Close actual workers and release every owner/reader handle before recovery.
    // This uses the existing exact-cut recovery contract, not a new opener.
    drop(current);
    drop(writer);
    let SnapshotFixture {
        state,
        host,
        verifier,
        config,
        registry,
        _directory,
    } = fixture;
    store.as_ref().clone().close().await;
    drop(store);
    drop(state);
    drop(host);
    let live: Arc<dyn ProductionAuthorityVerifier> = verifier.clone();
    let host = Arc::new(
        AgentdProductionWriterHost::open_with_recovery(
            &config,
            CognitiveRecoveryRequirement::ExactCurrentCut(&retained_cut),
            authority,
            live,
            lease_id,
            lease_generation,
        )
        .await
        .expect("recover the exact same authority and durable lease"),
    );
    let state = Arc::new(
        AgentdState::new_with_intuition_profile(
            config.identity().clone(),
            registry.clone(),
            /*event_capacity*/ 16,
            ServingProfile::Test,
        )
        .expect("fresh serving instance"),
    );
    state
        .production_writer
        .set(Arc::clone(&host))
        .expect("one recovered owner");
    state
        .refresh_generation()
        .expect("same observed Fleet lifecycle");
    let recovered = SnapshotFixture {
        state,
        host,
        verifier,
        config,
        registry,
        _directory,
    };
    let (store, actual) = context(&recovered).await;
    assert_eq!(actual, original);
    let current = provider(&recovered, actual, || Ok(()));
    assert!(matches!(
        cognitive_context::revalidate_with_retrieval_context(
            &recovered.state.context_plans,
            &store,
            &recovered.config.identity().agent_id,
            &old_response.snapshot_digest,
            &old_response.read_digest,
            old_response.omitted_records,
            &old_response.items,
            old_response.plan.as_ref(),
            /*ranker*/ None,
            recovered.config.identity().spawn_generation,
            Some(&current),
        )
        .await,
        Err(cognitive_context::CognitiveContextError::Store(
            CognitiveStoreError::Conflict(_)
        ))
    ));
    let response = read(&recovered, &store, &current)
        .await
        .expect("fresh instance read");
    let acknowledged = cognitive_context::revalidate_with_retrieval_context(
        &recovered.state.context_plans,
        &store,
        &recovered.config.identity().agent_id,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        response.plan.as_ref(),
        /*ranker*/ None,
        recovered.config.identity().spawn_generation,
        Some(&current),
    )
    .await
    .expect("fresh process-owned publication is usable");
    assert_eq!(
        acknowledged,
        crate::CognitiveContextRevalidation {
            snapshot_digest: response.snapshot_digest,
            read_digest: response.read_digest,
            verified_item_count: 0,
        }
    );
    assert_eq!(
        recovered
            .host
            .writer()
            .recovery_anchor()
            .await
            .expect("read-only reopened cut"),
        retained_cut
    );
}

#[tokio::test]
async fn live_authority_storage_failure_keeps_original_owner_isolation() {
    let fixture = SnapshotFixture::new().await;
    let (store, original) = context(&fixture).await;
    let current = provider(&fixture, original, || Ok(()));
    fixture
        .state
        .attach_cognitive_store(Arc::clone(&store))
        .expect("same existing store");
    assert!(
        fixture
            .state
            .cognitive_retrieval_context
            .set(Arc::clone(&current))
            .is_ok()
    );
    fixture
        .state
        .mark_runtime_prerequisites_ready()
        .expect("store ready");
    fixture
        .state
        .mark_app_server_ready()
        .expect("control ready");
    let response = fixture
        .state
        .response(
            /*request_id*/ 81,
            /*spawn_generation*/ 1,
            AgentdMethod::CognitiveContext {
                query: "lemon".to_string(),
                limit: 4,
            },
        )
        .await
        .expect("genuine control read");
    assert!(matches!(
        response.payload,
        AgentdPayload::CognitiveContext(_)
    ));
    // Fault injection into this private fixture, not a second production writer.
    let pool = crate::sqlite_test_fixture::open_test_fixture_pool(
        SqlitePoolOptions::new().max_connections(/*max*/ 1),
        SqliteConnectOptions::new()
            .filename(store.path())
            .create_if_missing(false),
    )
    .await
    .expect("fixture fault connection");
    sqlx::query("ALTER TABLE cognitive_local_leases RENAME TO test_missing_lease_journal")
        .execute(&pool)
        .await
        .expect("make the actual required journal unavailable");
    pool.close().await;
    assert!(matches!(
        read(&fixture, &store, &current).await,
        Err(cognitive_context::CognitiveContextError::Store(
            CognitiveStoreError::Unavailable(_)
        ))
    ));
    let failed = fixture
        .state
        .response(
            /*request_id*/ 82,
            /*spawn_generation*/ 1,
            AgentdMethod::CognitiveContext {
                query: "lemon".to_string(),
                limit: 4,
            },
        )
        .await
        .expect("original typed store failure response");
    assert!(
        matches!(failed.payload, AgentdPayload::Error { ref code, .. }
        if code == "cognitive_control_unavailable")
    );
    fixture
        .state
        .attach_cognitive_store(store)
        .expect("fatal store branch removed its old owner slot");
}
