#![cfg(test)]

//! Real control socket, production mutation capability and SQLite owner.
//! App Server readiness and the grant verifier are explicit test seams.

use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::InventoryCellOwnerV1;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_paths::HeptaFleetRoot;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use crate::AgentdClient;
use crate::AgentdControlServer;
use crate::AgentdIdentity;
use crate::AgentdState;

pub(crate) fn private_tempdir() -> tempfile::TempDir {
    let mut builder = tempfile::Builder::new();
    builder.prefix("inventory-control-");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        builder.permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700));
    }
    builder.tempdir().expect("private fixture directory")
}

pub(crate) struct ControlFixture {
    _root: tempfile::TempDir,
    pub(crate) store: Arc<InventoryCellOwnerV1>,
    pub(crate) writer: Arc<ProductionDurableWriter>,
    pub(crate) revoked: Arc<AtomicBool>,
    pub(crate) state: Arc<AgentdState>,
    pub(crate) registry: FleetRegistry,
    pub(crate) client: AgentdClient,
    cancellation: CancellationToken,
    control: Option<JoinHandle<Result<(), crate::AgentdError>>>,
}

impl ControlFixture {
    pub(crate) async fn new() -> Self {
        let root = private_tempdir();
        let canonical_root = root.path().canonicalize().expect("canonical fixture root");
        let fleet_path = canonical_root.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("real fleet registry");
        let workspace = canonical_root.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c81").expect("owner");
        let registered = registry
            .register(
                AgentManifest::new(
                    owner.clone(),
                    WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("agent manifest"),
            )
            .expect("register real agent");
        registry
            .compare_and_transition(
                &owner,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .expect("starting");
        let identity = AgentdIdentity {
            agent_id: owner.clone(),
            layout: registered.layout.clone(),
            spawn_generation: 1,
            fleet_root: fleet_path,
            workspace,
            resources: registered.manifest.resources,
            home_root: registered.layout.home_root().to_path_buf(),
            run_root: registered.layout.run_root().to_path_buf(),
            control_socket: registered.layout.agentd_control_socket().to_path_buf(),
            app_server_socket: registered.layout.app_server_socket().to_path_buf(),
        };
        let state = Arc::new(
            AgentdState::new_with_intuition_profile(
                identity.clone(),
                registry.clone(),
                /*event_capacity*/ 16,
                crate::intuition_policy_serving::ServingProfile::Development,
            )
            .expect("explicit development control state"),
        );
        let read_store = CognitiveStore::open(&registered.layout)
            .await
            .expect("actual SQLite store");
        let expires_at = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_secs()
            .checked_add(/*rhs*/ 3_600)
            .expect("expiry");
        let authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"inventory runtime fixture grant"),
            /*authority_epoch*/ 1,
            /*owner_epoch*/ 1,
            expires_at,
            ProductionAuthorityToken::from_verified_bytes(
                b"inventory runtime fixture token".to_vec(),
            )
            .expect("test authority token"),
        )
        .expect("test authority");
        let revoked = Arc::new(AtomicBool::new(/*v*/ false));
        let expected = authority.clone();
        let revocation = Arc::clone(&revoked);
        let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(
            move |actual: &ProductionAuthorityLease, actual_owner: &AgentId| {
                if actual != &expected || actual_owner != &expected.agent_id {
                    Err("fixture authority identity differs".to_owned())
                } else if revocation.load(Ordering::SeqCst) {
                    Err("fixture authority revoked".to_owned())
                } else {
                    Ok(())
                }
            },
        );
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                read_store.clone(),
                authority,
                verifier,
                "inventory-runtime-fixture",
                /*generation*/ 1,
            )
            .await
            .expect("actual live-verified production writer"),
        );
        let store = Arc::new(InventoryCellOwnerV1::new(Arc::clone(&writer)).expect("typed owner"));
        state
            .attach_cognitive_store(Arc::new(read_store))
            .expect("same recovered read owner");
        registry
            .compare_and_transition(
                &owner,
                /*expected_generation*/ 1,
                AgentLifecycle::Running,
            )
            .expect("running");
        state.refresh_generation().expect("current generation");
        let cancellation = CancellationToken::new();
        let server = AgentdControlServer::bind(
            identity.control_socket.clone(),
            Arc::clone(&state),
            cancellation.clone(),
        )
        .await
        .expect("real bounded control socket");
        let control = Some(tokio::spawn(server.run()));
        let client = AgentdClient::new(identity.control_socket, owner, /*spawn_generation*/ 1)
            .expect("actual control client");
        Self {
            _root: root,
            store,
            writer,
            revoked,
            state,
            registry,
            client,
            cancellation,
            control,
        }
    }

    pub(crate) fn ready(&self) {
        self.state
            .mark_runtime_prerequisites_ready()
            .expect("real prerequisites");
        self.state
            .mark_app_server_ready()
            .expect("first App Server readiness");
    }

    pub(crate) fn access(&self) -> CognitiveAccess {
        CognitiveAccess::agent_private(self.state.identity().agent_id.clone())
    }

    /// Retain the original failed request while allowing a bounded observation
    /// of the already-running server's existing failure-only phase diagnostic.
    /// Successful requests do not cancel, join, or issue another request.
    pub(crate) async fn observe_control_failure<T>(
        &mut self,
        result: Result<T, crate::AgentdError>,
    ) -> Result<T, crate::AgentdError> {
        if result.is_err() {
            self.cancellation.cancel();
            if let Some(mut control) = self.control.take() {
                match tokio::time::timeout(std::time::Duration::from_secs(/*secs*/ 2), &mut control)
                    .await
                {
                    Ok(outcome) => {
                        eprintln!("inventory fixture server after failed request: {outcome:?}");
                    }
                    Err(_) => {
                        control.abort();
                        eprintln!(
                            "inventory fixture server observation expired; abort requested; original request error retained"
                        );
                    }
                }
            }
        }
        result
    }

    pub(crate) async fn finish(mut self) {
        self.cancellation.cancel();
        self.control
            .take()
            .expect("control task")
            .await
            .expect("join control")
            .expect("control result");
    }
}

impl Drop for ControlFixture {
    fn drop(&mut self) {
        self.cancellation.cancel();
    }
}
