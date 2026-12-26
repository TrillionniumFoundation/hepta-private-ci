//! Real bounded UDS + SQLite owner tests with authored Memory and readiness.
//! No provider, human-consent attestation, model execution or training is simulated.
use super::*;
use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdIdentity;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use std::fs::Permissions;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use tokio_util::sync::CancellationToken;

struct Fixture {
    _temp: tempfile::TempDir,
    registry: FleetRegistry,
    state: Arc<AgentdState>,
    store: Arc<CognitiveStore>,
    client: AgentdClient,
    request: SharedReplayGrantRequestV1,
    cancellation: CancellationToken,
    task: Option<tokio::task::JoinHandle<Result<(), crate::AgentdError>>>,
}

impl Fixture {
    async fn new() -> anyhow::Result<Self> {
        // Keep the control socket path short independently of TMPDIR.
        let temp = tempfile::Builder::new()
            .prefix("rply")
            .permissions(Permissions::from_mode(/*mode*/ 0o700))
            .tempdir_in("/tmp")?;
        let root = temp.path().canonicalize()?;
        let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
        let registry = FleetRegistry::initialize(fleet.clone())?;
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let consumer = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13")?;
        let owner_workspace = root.join("owner");
        let consumer_workspace = root.join("consumer");
        std::fs::create_dir(&owner_workspace)?;
        std::fs::create_dir(&consumer_workspace)?;
        let record = registry.register(AgentManifest::new(
            owner.clone(),
            WorkspaceBinding::new(&owner_workspace, &fleet)?,
            ResourceBudget::local_default(),
        )?)?;
        registry.register(AgentManifest::new(
            consumer.clone(),
            WorkspaceBinding::new(&consumer_workspace, &fleet)?,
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
            workspace: owner_workspace,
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
        state.attach_cognitive_store(Arc::clone(&store))?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 1,
            AgentLifecycle::Running,
        )?;
        state.refresh_generation()?;
        state.mark_runtime_prerequisites_ready()?;
        state.mark_app_server_ready()?;
        let access = CognitiveAccess::agent_private(owner);
        let citation = store
            .append_source(
                &access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::ExplicitMemoryDirective,
                    event_key: "replay.owner.control".into(),
                    content: b"authored exact source".to_vec(),
                    observed_at_unix_seconds: 100,
                },
            )
            .await?;
        let memory = store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: "replay.owner.control".into(),
                    revision: MemoryRevisionDraft {
                        scope: CognitiveScope::AgentPrivate,
                        content: "authored source revision".into(),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 100,
                        valid_to_unix_seconds: None,
                        citations: vec![citation],
                    },
                },
            )
            .await?;
        let now = i64::try_from(
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)?
                .as_secs(),
        )?;
        let request = SharedReplayGrantRequestV1 {
            memory_id: memory.id.memory_id.as_str().into(),
            memory_revision: memory.id.revision,
            content_sha256: memory.content_sha256,
            owner_scope: MemoryFederationScopeKind::AgentPrivate,
            consumer_agent_id: consumer.clone(),
            consumer_workspace_sha256: workspace_binding_digest(&consumer_workspace),
            parameter_scope: "explicit.local.head".into(),
            artifact_consumer: consumer,
            expires_at_unix_seconds: now + 60,
            expected_policy_revision: 0,
        };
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
            store,
            client,
            request,
            cancellation,
            task: Some(task),
        })
    }

    fn consumer(&self) -> FederationConsumerAccess {
        FederationConsumerAccess::new(
            self.request.consumer_agent_id.clone(),
            self.request.consumer_workspace_sha256.clone(),
        )
    }

    fn purpose(&self) -> SharedExperiencePurposeV1 {
        SharedExperiencePurposeV1::Replay {
            parameter_scope: self.request.parameter_scope.clone(),
            artifact_consumer: self.request.artifact_consumer.clone(),
        }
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
async fn explicit_replay_client_uses_owner_cas_and_current_read_then_withdraws()
-> anyhow::Result<()> {
    let f = Fixture::new().await?;
    let ack = f.client.memory_replay_grant(f.request.clone()).await?;
    assert_eq!(ack.mutation, SharedReplayMutationV1::Granted);
    assert!(ack.owner_generation_current);
    assert_eq!(f.client.memory_replay_grant(f.request.clone()).await?, ack);
    let admitted = f
        .store
        .read_shared_experience(&f.consumer(), &ack.policy_id, &f.purpose())
        .await?;
    assert_eq!(admitted.memory().content_sha256, f.request.content_sha256);
    assert_eq!(admitted.policy_revision(), ack.policy_revision);
    assert!(
        f.store
            .read_shared_experience(
                &f.consumer(),
                &ack.policy_id,
                &SharedExperiencePurposeV1::Recall
            )
            .await
            .is_err()
    );
    let foreign = FederationConsumerAccess::new(
        f.request.consumer_agent_id.clone(),
        Sha256Digest::for_bytes(b"foreign workspace"),
    );
    assert!(
        f.store
            .read_shared_experience(&foreign, &ack.policy_id, &f.purpose())
            .await
            .is_err()
    );
    let mut drift = f.request.clone();
    drift.expires_at_unix_seconds += 1;
    assert!(f.client.memory_replay_grant(drift).await.is_err());
    f.store.revalidate_shared_experience(&admitted).await?;
    let revoke = SharedReplayRevokeRequestV1 {
        policy_id: ack.policy_id.clone(),
        expected_policy_revision: ack.policy_revision,
        owner_scope: f.request.owner_scope,
    };
    let mut wrong_scope = revoke.clone();
    wrong_scope.owner_scope = MemoryFederationScopeKind::WorkspacePrivate;
    assert!(f.client.memory_replay_revoke(wrong_scope).await.is_err());
    f.store.revalidate_shared_experience(&admitted).await?;
    let withdrawn = f.client.memory_replay_revoke(revoke.clone()).await?;
    assert_eq!(
        withdrawn,
        SharedReplayAcknowledgementV1 {
            policy_id: ack.policy_id,
            policy_revision: ack.policy_revision + 1,
            mutation: SharedReplayMutationV1::Revoked,
            owner_generation_current: true,
        }
    );
    assert_eq!(f.client.memory_replay_revoke(revoke).await?, withdrawn);
    assert!(
        f.store
            .revalidate_shared_experience(&admitted)
            .await
            .is_err()
    );
    f.shutdown().await
}

#[tokio::test]
async fn explicit_replay_refuses_wrong_source_workspace_consumer_and_unready_owner()
-> anyhow::Result<()> {
    let f = Fixture::new().await?;
    let mut variants = Vec::new();
    let mut request = f.request.clone();
    request.memory_revision += 1;
    variants.push(request);
    let mut request = f.request.clone();
    request.owner_scope = MemoryFederationScopeKind::WorkspacePrivate;
    variants.push(request);
    let mut request = f.request.clone();
    request.expected_policy_revision = 1;
    variants.push(request);
    let mut request = f.request.clone();
    request.content_sha256 = Sha256Digest::for_bytes(b"different source");
    variants.push(request);
    let mut request = f.request.clone();
    request.consumer_workspace_sha256 = Sha256Digest::for_bytes(b"foreign workspace");
    variants.push(request);
    let mut request = f.request.clone();
    request.consumer_agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c99")?;
    request.artifact_consumer = request.consumer_agent_id.clone();
    variants.push(request);
    let mut request = f.request.clone();
    request.expires_at_unix_seconds = 1;
    variants.push(request);
    for request in variants {
        assert!(f.client.memory_replay_grant(request).await.is_err());
    }
    let detached = f.state.cognitive.lock().unwrap().take();
    assert!(
        f.client
            .memory_replay_grant(f.request.clone())
            .await
            .is_err()
    );
    *f.state.cognitive.lock().unwrap() = detached;
    let ack = f.client.memory_replay_grant(f.request.clone()).await?;
    assert_eq!(ack.policy_revision, 1);
    f.registry.compare_and_transition(
        &f.state.identity.agent_id,
        /*expected_generation*/ 2,
        AgentLifecycle::Draining,
    )?;
    assert!(
        f.client
            .memory_replay_grant(f.request.clone())
            .await
            .is_err()
    );
    f.shutdown().await
}

#[tokio::test]
async fn committed_replay_acknowledgement_survives_later_generation_cut() -> anyhow::Result<()> {
    let f = Fixture::new().await?;
    let ack = f.client.memory_replay_grant(f.request.clone()).await?;
    f.registry.compare_and_transition(
        &f.state.identity.agent_id,
        /*expected_generation*/ 2,
        AgentLifecycle::Draining,
    )?;
    // Exercise the same post-commit finalizer with a real committed policy and
    // a real later registry generation, without a fake grant or new store write.
    let late = f.state.replay_acknowledgement(
        ack.policy_id.clone(),
        ack.policy_revision,
        ack.mutation,
        /*admitted_generation*/ 2,
    );
    assert_eq!(
        late,
        SharedReplayAcknowledgementV1 {
            owner_generation_current: false,
            ..ack
        }
    );
    assert_eq!(
        f.store
            .read_shared_experience(&f.consumer(), &late.policy_id, &f.purpose())
            .await?
            .policy_revision(),
        late.policy_revision
    );
    assert!(
        f.client
            .memory_replay_grant(f.request.clone())
            .await
            .is_err()
    );
    f.shutdown().await
}
