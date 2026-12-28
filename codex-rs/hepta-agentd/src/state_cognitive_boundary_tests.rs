use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;

use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdIdentity;
use crate::intuition_policy_serving::ServingProfile;
use crate::state::AgentdState;

async fn fixture() -> anyhow::Result<(tempfile::TempDir, AgentdState, Arc<DurableCognitiveStore>)> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    #[cfg(unix)]
    fs::set_permissions(&root, fs::Permissions::from_mode(0o700))?;
    let fleet_path = root.join("fleet");
    let fleet_root = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let manifest = AgentManifest::new(
        agent_id.clone(),
        WorkspaceBinding::new(&workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?;
    let record = registry.register(manifest)?;
    registry.compare_and_transition(
        &agent_id,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    let identity = AgentdIdentity {
        agent_id,
        layout: record.layout.clone(),
        spawn_generation: 1,
        fleet_root: fleet_path,
        workspace,
        resources: record.manifest.resources,
        home_root: record.layout.home_root().to_path_buf(),
        run_root: record.layout.run_root().to_path_buf(),
        control_socket: record.layout.agentd_control_socket().to_path_buf(),
        app_server_socket: record.layout.app_server_socket().to_path_buf(),
    };
    let state = AgentdState::new_with_intuition_profile(
        identity,
        registry,
        /*event_capacity*/ 16,
        ServingProfile::Test,
    )?;
    let store = Arc::new(DurableCognitiveStore::open(&state.identity.layout).await?);
    state.attach_cognitive_store(store.clone())?;
    Ok((temp, state, store))
}

#[tokio::test]
async fn native_boundary_preserves_the_live_owner_and_does_not_enter_recovery() {
    let (_temp, state, store) = fixture().await.expect("real cognitive owner");
    let before = store
        .recovery_anchor()
        .await
        .expect("original store anchor");
    let error = state
        .cognitive_error_response(
            /*request_id*/ 1,
            /*current_generation*/ 1,
            CognitiveStoreError::NativeBoundary(
                "native revision reply binding differs".to_string(),
            ),
        )
        .expect_err("native integrity failure must remain an error");
    assert!(
        matches!(error, AgentdError::CognitiveStore(CognitiveStoreError::NativeBoundary(message))
        if message == "native revision reply binding differs")
    );
    let retained = state
        .cognitive
        .lock()
        .expect("owner lock")
        .clone()
        .expect("owner retained");
    assert!(Arc::ptr_eq(&retained.read_store, &store));
    assert!(!state.is_fenced().expect("generation remains unfenced"));
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .expect("unchanged store anchor"),
        before
    );
}

#[tokio::test]
async fn original_corrupt_error_still_releases_the_owner_for_existing_recovery() {
    let (_temp, state, _store) = fixture().await.expect("real cognitive owner");
    state
        .cognitive_error_response(
            /*request_id*/ 1,
            /*current_generation*/ 1,
            CognitiveStoreError::Corrupt("original storage corruption".to_string()),
        )
        .expect("existing unavailable response");
    assert!(state.cognitive.lock().expect("owner lock").is_none());
}

#[tokio::test]
async fn owner_engram_receipt_corruption_keeps_the_original_storage_dispatch() {
    use codex_hepta_cognitive_types::lane_c::LaneCGenerationVectorV1;
    use codex_hepta_memory::CognitiveEngramMutationV1;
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
    use codex_hepta_types::Digest32;
    use codex_hepta_types::Generation;
    use codex_hepta_types::Revision;
    use codex_hepta_types::StableId;

    struct ExternalFixture {
        owner: AgentId,
        context: RetrievalExecutionContextV1,
    }

    impl crate::CurrentMemoryRetrievalContext for ExternalFixture {
        fn current(
            &self,
            owner: &AgentId,
            body_generation: u64,
        ) -> Result<RetrievalExecutionContextV1, String> {
            if owner != &self.owner || body_generation != 1 {
                return Err("external fixture owner/generation mismatch".to_string());
            }
            Ok(self.context.clone())
        }
    }

    let (_temp, state, store) = fixture().await.expect("real attached owner");
    let owner = state.identity.agent_id.clone();
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let now = now_seconds().expect("actual clock");
    let cut = store
        .lane_c_snapshot(&access, &scope, now)
        .await
        .expect("actual empty cut");
    let published = store
        .publish_engram_source(
            &access,
            &cut,
            CognitiveEngramMutationV1::Remember {
                source: &SourceDraft {
                    scope: scope.clone(),
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "receipt-boundary".to_string(),
                    content: b"lemon evidence".to_vec(),
                    observed_at_unix_seconds: 0,
                },
                draft: &MemoryDraft {
                    stable_key: "lemon".to_string(),
                    revision: MemoryRevisionDraft {
                        scope: scope.clone(),
                        content: "lemon evidence".to_string(),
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
        .expect("original Memory/KG publication");
    let cut = published.source.cut();
    let policy = sqlite_owner_retrieval_policy_v1().expect("original retrieval policy");
    // External fields are explicit fixtures; the source supplies only its real
    // five owner frontiers. This does not establish a full production provider.
    let external = Digest32::of_bytes(b"explicit boundary test external owner");
    let vector = LaneCGenerationVectorV1 {
        scope_id: cut.scope_id().clone(),
        purpose_id: StableId::new("test:owner-corruption").expect("purpose"),
        memory_ledger_frontier: cut.frontiers().memory,
        source_ledger_frontier: cut.frontiers().source,
        tombstone_frontier: cut.frontiers().tombstone,
        knowledge_fact_frontier: cut.frontiers().knowledge_facts,
        knowledge_graph_generation: cut.frontiers().knowledge_graph,
        compact_checkpoint_generation: Generation::new(/*value*/ 1).expect("external compact"),
        prompt_registry_revision: Revision::new(/*value*/ 1).expect("external Prompt"),
        retrieval_profile_digest: policy.digest(),
        encoder_preprocessor_digest: external,
        authority_epoch: 1,
        model_digest: external,
        tokenizer_digest: external,
        template_digest: external,
        tool_schema_digest: external,
    };
    let acquired = u64::try_from(now).expect("time") * 1000;
    let context = RetrievalExecutionContextV1 {
        generation_vector: vector.clone(),
        objective_digest: external,
        approved_context_digest: cut.snapshot().snapshot_digest,
        cue_profile_digest: sqlite_owner_cue_profile_digest(),
        retrieval_policy: policy,
        engram_snapshot: published
            .source
            .bind_context(vector, acquired, acquired + 5_000)
            .expect("actual graph"),
        dynamics_policy: EngramDynamicsPolicyV1::product_default().expect("original dynamics"),
    };
    context.validate().expect("external input contract");
    assert!(
        state
            .cognitive_retrieval_context
            .set(Arc::new(crate::OwnerEngramRetrievalContext::new(Arc::new(
                ExternalFixture {
                    owner: owner.clone(),
                    context
                }
            ))))
            .is_ok()
    );
    state
        .registry
        .compare_and_transition(
            &owner,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )
        .expect("running owner");
    state.refresh_generation().expect("actual lifecycle");
    state
        .mark_runtime_prerequisites_ready()
        .expect("attached original store");
    state
        .mark_app_server_ready()
        .expect("original readiness fence");
    let healthy = state
        .response(
            /*request_id*/ 2,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::CognitiveContext {
                query: "lemon".to_string(),
                limit: 4,
            },
        )
        .await
        .expect("real dispatch before damage");
    assert!(matches!(
        healthy.payload,
        AgentdPayload::CognitiveContext(_)
    ));
    assert!(Arc::ptr_eq(
        &state
            .cognitive
            .lock()
            .expect("owner lock")
            .as_ref()
            .expect("attached")
            .read_store,
        &store
    ));

    // Test-only disk damage, not a second production writer. Restore the exact
    // original trigger so the observed failure is the receipt, not schema drift.
    // Preserve the full canonical filename as SQLite URL data. In particular,
    // a Windows verbatim prefix contains '?' rather than a query delimiter.
    let database_path = store
        .path()
        .to_str()
        .expect("fixture database path is UTF-8")
        .bytes()
        .map(|byte| format!("%{byte:02X}"))
        .collect::<String>();
    let fault_url = format!("sqlite://{database_path}");
    assert_eq!(
        fault_url
            .parse::<sqlx::sqlite::SqliteConnectOptions>()
            .expect("encoded existing filename")
            .get_filename(),
        store.path(),
    );
    let fault = codex_state::SqliteConfig::open_existing_lazy_durable_evidence_url(
        &fault_url,
        sqlx::sqlite::SqlitePoolOptions::new().max_connections(/*max*/ 1),
    )
    .expect("existing actual SQLite file");
    let mut transaction = fault.begin().await.expect("fault transaction");
    let original_trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema WHERE name = 'kg_projection_generation_semantics_no_update'",
    )
    .fetch_one(&mut *transaction)
    .await
    .expect("original immutable receipt trigger");
    const ORIGINAL_TRIGGER: &str = "CREATE TRIGGER kg_projection_generation_semantics_no_update\nBEFORE UPDATE ON kg_projection_generation_semantics BEGIN\n    SELECT RAISE(ABORT, 'KG projection generation semantics are immutable');\nEND";
    assert_eq!(original_trigger, ORIGINAL_TRIGGER);
    sqlx::query("DROP TRIGGER kg_projection_generation_semantics_no_update")
        .execute(&mut *transaction)
        .await
        .expect("inject disk fault");
    let changed = sqlx::query(
        "UPDATE kg_projection_generation_semantics SET publication_sha256 = ? WHERE generation = ?",
    )
    .bind(Digest32::of_bytes(b"damaged original publication receipt").to_string())
    .bind(i64::try_from(published.source.generation()).expect("actual generation"))
    .execute(&mut *transaction)
    .await
    .expect("damage actual receipt");
    assert_eq!(changed.rows_affected(), 1);
    sqlx::query(ORIGINAL_TRIGGER)
        .execute(&mut *transaction)
        .await
        .expect("restore exact schema");
    let restored_trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_schema WHERE name = 'kg_projection_generation_semantics_no_update'",
    )
    .fetch_one(&mut *transaction)
    .await
    .expect("restored immutable receipt trigger");
    assert_eq!(restored_trigger, original_trigger);
    transaction.commit().await.expect("fault committed");
    fault.close().await;
    assert!(matches!(
        store.read_current_engram_source(&access, &scope, now).await,
        Err(CognitiveStoreError::Corrupt(_))
    ));
    let response = state
        .response(
            /*request_id*/ 3,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::CognitiveContext {
                query: "lemon".to_string(),
                limit: 4,
            },
        )
        .await
        .expect("original corruption dispatch");
    assert_eq!(
        serde_json::to_value(response.payload).expect("actual payload"),
        serde_json::to_value(cognitive_control_unavailable())
            .expect("original storage error payload")
    );
    assert!(state.cognitive.lock().expect("owner lock").is_none());
}
