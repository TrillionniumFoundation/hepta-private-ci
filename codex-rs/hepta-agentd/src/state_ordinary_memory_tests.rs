//! Real local socket and original SQLite owner. The authored stored source is
//! not a live capture fixture; App Server tests cover that independent boundary.
use super::*;
use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdIdentity;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionCognitiveMutation;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::fs::Permissions;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

struct Verifier;
impl ProductionAuthorityVerifier for Verifier {
    fn verify(&self, _: &ProductionAuthorityLease, _: &AgentId) -> Result<(), String> {
        Ok(())
    }
}

struct Fixture {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    state: Arc<AgentdState>,
    writer: Arc<ProductionDurableWriter>,
    client: AgentdClient,
    cancellation: CancellationToken,
    task: Option<tokio::task::JoinHandle<Result<(), crate::AgentdError>>>,
}

impl Fixture {
    async fn new() -> anyhow::Result<Self> {
        let temp = tempfile::Builder::new()
            .prefix("obsv")
            .permissions(Permissions::from_mode(/*mode*/ 0o700))
            .tempdir_in("/tmp")?;
        let root = temp.path().canonicalize()?;
        let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let workspace = root.join("owner");
        std::fs::create_dir(&workspace)?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            WorkspaceBinding::new(&workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )?;
        let identity = AgentdIdentity {
            agent_id: owner.clone(),
            layout: record.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet.as_path().to_path_buf(),
            workspace,
            resources: record.manifest.resources,
            home_root: record.layout.home_root().to_path_buf(),
            run_root: record.layout.run_root().to_path_buf(),
            control_socket: record.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: record.layout.app_server_socket().to_path_buf(),
        };
        let state = Arc::new(AgentdState::new(
            identity.clone(),
            registry.clone(),
            /*event_capacity*/ 16,
        )?);
        let store = Arc::new(CognitiveStore::open(&identity.layout).await?);
        state.attach_cognitive_store(store)?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )?;
        state.refresh_generation()?;
        state.mark_runtime_prerequisites_ready()?;
        state.mark_app_server_ready()?;
        let lease_expires_at_unix_seconds = SystemTime::now()
            .duration_since(UNIX_EPOCH)?
            .as_secs()
            .checked_add(/*rhs*/ 3600)
            .ok_or_else(|| anyhow::anyhow!("authored fixture authority expiry overflow"))?;
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner,
            codex_hepta_contracts::Sha256Digest::for_bytes(b"authored operator fixture"),
            /*authority_epoch*/ 8,
            /*owner_epoch*/ 9,
            lease_expires_at_unix_seconds,
            ProductionAuthorityToken::from_verified_bytes(b"authored token".to_vec())?,
        )?;
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                CognitiveStore::open(&identity.layout).await?,
                authority,
                Arc::new(Verifier),
                "ordinary-operator",
                /*generation*/ 1,
            )
            .await?,
        );
        let cancellation = CancellationToken::new();
        let server = AgentdControlServer::bind(
            identity.control_socket.clone(),
            Arc::clone(&state),
            cancellation.clone(),
        )
        .await?;
        let task = tokio::spawn(server.run());
        let client = AgentdClient::new(
            identity.control_socket,
            identity.agent_id,
            /*spawn_generation*/ 1,
        )?;
        Ok(Self {
            _temp: temp,
            registry,
            state,
            writer,
            client,
            cancellation,
            task: Some(task),
        })
    }
    async fn shutdown(mut self) -> anyhow::Result<()> {
        self.cancellation.cancel();
        if let Some(task) = self.task.take() {
            task.await??;
        }
        Ok(())
    }
}
impl Drop for Fixture {
    fn drop(&mut self) {
        self.cancellation.cancel();
    }
}

#[tokio::test]
async fn original_operator_socket_requires_installed_host_and_reads_real_historical_commit()
-> anyhow::Result<()> {
    let fixture = Fixture::new().await?;
    let enable = OrdinaryMemoryControlV1::Enable {
        thread_id: "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c14".into(),
    };
    assert!(
        fixture
            .client
            .ordinary_memory_control(enable.clone())
            .await
            .is_err()
    );
    assert!(
        !serde_json::to_string(&fixture.client.capabilities().await?)?
            .contains(codex_hepta_agent_protocol::ORDINARY_MEMORY_CONTROL_CAPABILITY)
    );
    let capability = Arc::new(fixture.writer.cognitive_mutation_capability()?);
    fixture
        .state
        .ordinary_memory
        .set(Arc::new(codex_app_server::OrdinaryMemoryHostV1::new(
            capability.clone(),
        )))
        .unwrap();
    // The real writer does not fabricate a live ThreadManager or thread.
    assert!(
        fixture
            .client
            .ordinary_memory_control(enable.clone())
            .await
            .is_err()
    );
    assert!(
        serde_json::to_string(&fixture.client.capabilities().await?)?
            .contains(codex_hepta_agent_protocol::ORDINARY_MEMORY_CONTROL_CAPABILITY)
    );
    let access = CognitiveAccess::agent_private(fixture.state.identity.agent_id.clone());
    let source = SourceDraft {
        scope: CognitiveScope::AgentPrivate,
        kind: LedgerSourceKind::TurnSummary,
        event_key: "authored-operator-source".into(),
        content: b"authored private source; not a captured turn".to_vec(),
        observed_at_unix_seconds: 100,
    };
    let draft = MemoryDraft {
        stable_key: "authored-operator-memory".into(),
        revision: MemoryRevisionDraft {
            scope: CognitiveScope::AgentPrivate,
            content: String::from_utf8(source.content.clone())?,
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: 100,
            valid_to_unix_seconds: None,
            citations: Vec::new(),
        },
    };
    let facts = KgFactSetDraft::default();
    let query = capability
        .prepare_remember_query(&access, &source, &draft, &facts)
        .await?;
    capability
        .remember_prepared(&query, &access, &source, &draft, &facts)
        .await?;
    let committed = fixture.writer.recovery_anchor().await?;
    let wire = query_wire(query.clone()).unwrap();
    let response = fixture
        .client
        .ordinary_memory_control(OrdinaryMemoryControlV1::ReadCommit {
            query: wire.clone(),
        })
        .await?;
    assert!(response.owner_current_observed);
    assert!(matches!(
        &response.result,
        OrdinaryMemoryResultV1::ReadBack {
            outcome: OrdinaryMemoryReadOutcomeV1::Committed { .. },
            ..
        }
    ));
    let encoded = serde_json::to_string(&response)?;
    assert!(!encoded.contains("authored private source"));
    assert_eq!(fixture.writer.recovery_anchor().await?, committed);
    let mut changed = query;
    changed.lease_id.push_str("-foreign");
    assert!(
        fixture
            .client
            .ordinary_memory_control(OrdinaryMemoryControlV1::ReadCommit {
                query: query_wire(changed).unwrap()
            })
            .await
            .is_err()
    );
    fixture.registry.compare_and_transition(
        &fixture.state.identity.agent_id,
        /*expected_generation*/ 2,
        AgentLifecycle::Draining,
    )?;
    // The exact production post-action formatter preserves a known historical
    // result after a real later Fleet cut; it does not claim atomic Fleet/SQL.
    let late = fixture
        .state
        .ordinary_memory_response(/*generation*/ 2, response.result.clone());
    let AgentdPayload::OrdinaryMemory(late) = late else {
        panic!("historical result erased");
    };
    assert!(!late.owner_current_observed);
    assert_eq!(late.result, response.result);
    assert!(
        fixture
            .client
            .ordinary_memory_control(OrdinaryMemoryControlV1::ReadCommit { query: wire })
            .await
            .is_err()
    );
    assert!(
        fixture
            .client
            .ordinary_memory_control(enable)
            .await
            .is_err()
    );
    assert_eq!(fixture.writer.recovery_anchor().await?, committed);
    fixture.shutdown().await
}

#[tokio::test]
async fn ordinary_memory_host_respects_the_current_restricted_model_profiles() -> anyhow::Result<()>
{
    use crate::app_runtime::AppServerModelToolProfile;
    use crate::app_runtime::app_server_runtime_options_for_agent_test_profile;
    use codex_features::Feature;
    use codex_hepta_memory::CognitiveRuntime;

    let fixture = Fixture::new().await?;
    let store = fixture
        .state
        .cognitive
        .lock()
        .unwrap()
        .as_ref()
        .cloned()
        .expect("fixture attached the original cognitive owner");
    let capability: Arc<dyn ProductionCognitiveMutation> =
        Arc::new(fixture.writer.cognitive_mutation_capability()?);
    for model_tools in [
        AppServerModelToolProfile::ExplicitContextOnly,
        AppServerModelToolProfile::NotesSeedOnly,
        #[cfg(target_os = "linux")]
        AppServerModelToolProfile::OriginalNotes,
        #[cfg(target_os = "linux")]
        AppServerModelToolProfile::OriginalDesktop,
    ] {
        let options = app_server_runtime_options_for_agent_test_profile(
            &fixture.state.identity,
            Arc::clone(&fixture.state),
            CognitiveRuntime::Available(Arc::clone(&store)),
            Some(Arc::clone(&capability)),
            model_tools,
        )?;
        assert!(options.hepta_cognitive_production_mutation.is_none());
        assert!(options.hepta_ordinary_memory_host.is_none());
        assert!(fixture.state.ordinary_memory.get().is_none());
        assert_eq!(
            options.required_feature_states.get(&Feature::HeptaMemory),
            Some(&false)
        );
        assert_eq!(
            options
                .required_feature_states
                .get(&Feature::HeptaCognitiveWrite),
            Some(&false)
        );
    }

    let options = app_server_runtime_options_for_agent_test_profile(
        &fixture.state.identity,
        Arc::clone(&fixture.state),
        CognitiveRuntime::Available(Arc::clone(&store)),
        Some(Arc::clone(&capability)),
        AppServerModelToolProfile::Standard,
    )?;
    let installed = fixture
        .state
        .ordinary_memory
        .get()
        .expect("standard profile retains the embedding-owned host");
    assert!(Arc::ptr_eq(
        options
            .hepta_ordinary_memory_host
            .as_ref()
            .expect("same host is supplied to App Server"),
        installed
    ));
    assert!(Arc::ptr_eq(
        options
            .hepta_cognitive_production_mutation
            .as_ref()
            .expect("standard profile retains the original capability"),
        &capability
    ));
    assert_eq!(
        installed.owner_agent_id(),
        fixture.state.identity.agent_id.as_str()
    );
    assert_eq!(
        options
            .required_feature_states
            .get(&Feature::HeptaCognitiveWrite),
        Some(&true)
    );
    assert!(
        app_server_runtime_options_for_agent_test_profile(
            &fixture.state.identity,
            Arc::clone(&fixture.state),
            CognitiveRuntime::Available(store),
            Some(capability),
            AppServerModelToolProfile::Standard,
        )
        .is_err()
    );
    assert!(Arc::ptr_eq(
        fixture
            .state
            .ordinary_memory
            .get()
            .expect("duplicate installation leaves the existing owner intact"),
        installed
    ));
    fixture.shutdown().await
}
