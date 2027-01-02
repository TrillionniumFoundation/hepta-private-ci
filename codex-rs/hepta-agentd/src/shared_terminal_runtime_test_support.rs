//! Synthetic test credentials, actual durable owners and Fleet/Memory stores.
use std::path::Path;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;
use tokio::task::JoinHandle;
use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdIdentity;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1;

pub(crate) use crate::native_terminal_owners_test_support as owners;
pub(crate) use owners::WitnessMode;
pub(crate) use owners::artifact_owner_config;
pub(crate) use owners::digest;
pub(crate) use owners::reopen_artifact_owner;

// The unit suite retains its established assertion boundary. Shared setup
// itself returns errors so the public integration can propagate every failure.
pub(crate) struct Signing(pub(crate) owners::Signing);

impl std::ops::Deref for Signing {
    type Target = owners::Signing;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl Signing {
    pub fn sign(
        &self,
        role: codex_hepta_learning_ledger::LearningEvidenceRoleV1,
        payload: &[u8],
    ) -> codex_hepta_learning_ledger::SignedLearningEvidenceV1 {
        self.0.sign(role, payload).expect("fixture evidence")
    }

    pub fn sign_until(
        &self,
        role: codex_hepta_learning_ledger::LearningEvidenceRoleV1,
        payload: &[u8],
        expires_at: u64,
    ) -> codex_hepta_learning_ledger::SignedLearningEvidenceV1 {
        self.0
            .sign_until(role, payload, expires_at)
            .expect("fixture evidence window")
    }
}

pub(crate) fn id(value: &str) -> codex_hepta_types::StableId {
    owners::id(value).expect("fixture stable ID")
}

pub(crate) fn decision(name: &str) -> codex_hepta_learning_ledger::ProductionDecisionV2 {
    owners::decision(name).expect("fixture Decision")
}

pub(super) fn artifact_owner(
    path: &Path,
    now: u64,
) -> codex_hepta_learning_artifacts::LearningArtifactOwnerService {
    owner_or_fail(owners::artifact_owner(path, now))
}

fn owner_or_fail<T>(result: Result<T, impl std::fmt::Debug>) -> T {
    result.expect("fixture artifact owner")
}

pub(super) fn learning(
    path: &Path,
    mode: WitnessMode,
    now: u64,
) -> (Arc<IntuitionPolicyLearningSink>, Signing) {
    // Windows cannot recover a read-only witness: its mandatory sync needs a
    // writable handle. Bootstrap the real owner normally, then reuse the
    // qualification-only write failure at its witness advance boundary. Unix
    // keeps the original read-only handle control. All terminal receipt and
    // poisoned-witness assertions run against the same actual durable writer.
    let fail_witness_write = cfg!(windows) && matches!(&mode, WitnessMode::ReadOnly);
    let bootstrap_mode = if fail_witness_write {
        WitnessMode::Writable
    } else {
        mode
    };
    let (mut writer, signing) =
        owners::learning(path, bootstrap_mode, now).expect("fixture learning owner");
    if fail_witness_write {
        writer.qualification_fail_next_witness_write();
    }
    (
        Arc::new(IntuitionPolicyLearningSink::new(writer)),
        Signing(signing),
    )
}

#[derive(Clone, Copy)]
enum Startup {
    Starting,
    Running,
}

pub(crate) struct Fixture {
    pub root: tempfile::TempDir,
    pub registry: FleetRegistry,
    pub identity: AgentdIdentity,
    pub config: AgentdConfig,
    pub state: Arc<AgentdState>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub(crate) signing: Signing,
    pub source: Arc<CognitiveStore>,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub cancellation: CancellationToken,
    pub owner: Option<SharedTerminalRuntimeOwnerV1>,
}

impl Fixture {
    pub async fn new(mode: WitnessMode) -> Self {
        Self::with_bootstrap(mode, std::convert::identity).await
    }

    pub async fn with_bootstrap(
        mode: WitnessMode,
        configure: impl FnOnce(SharedTerminalRuntimeBootstrapV1) -> SharedTerminalRuntimeBootstrapV1,
    ) -> Self {
        Self::with_startup(
            mode,
            configure,
            Startup::Running,
            digest("native-objective"),
        )
        .await
    }

    /// Cold-process fixtures leave Fleet promotion to the actual daemon probe.
    pub async fn starting(mode: WitnessMode) -> Self {
        Self::with_startup(
            mode,
            std::convert::identity,
            Startup::Starting,
            digest("native-objective"),
        )
        .await
    }

    pub async fn for_objective(mode: WitnessMode, objective: codex_hepta_types::Digest32) -> Self {
        Self::with_startup(mode, std::convert::identity, Startup::Running, objective).await
    }

    pub async fn starting_for_objective(
        mode: WitnessMode,
        objective: codex_hepta_types::Digest32,
    ) -> Self {
        Self::with_startup(mode, std::convert::identity, Startup::Starting, objective).await
    }

    async fn with_startup(
        mode: WitnessMode,
        configure: impl FnOnce(SharedTerminalRuntimeBootstrapV1) -> SharedTerminalRuntimeBootstrapV1,
        startup: Startup,
        objective: codex_hepta_types::Digest32,
    ) -> Self {
        Self::with_configured_owners(
            |path, now| {
                let (writer, signing) = owners::learning_for_objective(path, mode, now, objective)
                    .expect("fixture objective owner");
                (
                    Arc::new(IntuitionPolicyLearningSink::new(writer)),
                    Signing(signing),
                )
            },
            |path, now| (artifact_owner(path, now), ()),
            configure,
            startup,
        )
        .await
        .0
    }

    pub(crate) async fn with_learning(
        make: impl FnOnce(&Path, u64) -> (Arc<IntuitionPolicyLearningSink>, Signing),
    ) -> Self {
        Self::with_owners(make, |path, now| (artifact_owner(path, now), ()))
            .await
            .0
    }

    /// Preserve the exact initial lease and trust for a same-principal cold reopen.
    pub(crate) async fn with_artifact_pins(
        mode: WitnessMode,
    ) -> (
        Self,
        codex_hepta_learning_artifacts::LearningArtifactOwnerServiceConfigV1,
    ) {
        Self::with_owners(
            |path, now| learning(path, mode, now),
            |path, now| {
                std::fs::create_dir(path).expect("fixture artifact directory");
                let config = owner_or_fail(owners::artifact_owner_config(path, now));
                let owner = owner_or_fail(
                    codex_hepta_learning_artifacts::LearningArtifactOwnerService::open(
                        config.clone(),
                    ),
                );
                (owner, config)
            },
        )
        .await
    }

    async fn with_owners<T>(
        make: impl FnOnce(&Path, u64) -> (Arc<IntuitionPolicyLearningSink>, Signing),
        open: impl FnOnce(
            &Path,
            u64,
        ) -> (
            codex_hepta_learning_artifacts::LearningArtifactOwnerService,
            T,
        ),
    ) -> (Self, T) {
        Self::with_configured_owners(make, open, std::convert::identity, Startup::Running).await
    }

    async fn with_configured_owners<T>(
        make: impl FnOnce(&Path, u64) -> (Arc<IntuitionPolicyLearningSink>, Signing),
        open: impl FnOnce(
            &Path,
            u64,
        ) -> (
            codex_hepta_learning_artifacts::LearningArtifactOwnerService,
            T,
        ),
        configure: impl FnOnce(SharedTerminalRuntimeBootstrapV1) -> SharedTerminalRuntimeBootstrapV1,
        startup: Startup,
    ) -> (Self, T) {
        // A real daemon binds Fleet sockets beneath this canonical root. Keep
        // that root short on Unix without changing the process-wide TMPDIR.
        #[cfg(unix)]
        let root = {
            let parent = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR")
                .map(std::path::PathBuf::from)
                .unwrap_or_else(|| std::path::PathBuf::from("/tmp"));
            assert!(parent.is_absolute(), "absolute fixture socket parent");
            tempfile::Builder::new()
                .prefix("hepta-st-")
                .tempdir_in(parent)
                .expect("short Unix fixture root")
        };
        #[cfg(not(unix))]
        let root = tempfile::tempdir().expect("temporary root");
        let canonical = root.path().canonicalize().expect("canonical root");
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
        // The unregistered source is opened below through Memory's private
        // ancestor contract. Prepare these fixture-owned ancestors before Fleet
        // creates its ordinary directory layout.
        #[cfg(windows)]
        let _fleet_directory =
            codex_utils_path::open_private_state_directory(fleet.layout().fleet_root().as_path())
                .expect("private fixture fleet root");
        #[cfg(windows)]
        let _agents_directory =
            codex_utils_path::open_private_state_directory(fleet.layout().agents_root())
                .expect("private fixture agents root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("fleet");
        let workspace = canonical.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("agent");
        let record = registry
            .register(
                AgentManifest::new(
                    agent_id.clone(),
                    WorkspaceBinding::new(&workspace, &fleet).expect("workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("manifest"),
            )
            .expect("register");
        registry
            .compare_and_transition(
                &agent_id,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .expect("starting");
        let config = AgentdConfig::load(
            fleet_path,
            agent_id.clone(),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("real config");
        let identity = config.identity().clone();
        #[cfg(unix)]
        for path in [&identity.control_socket, &identity.app_server_socket] {
            std::os::unix::net::SocketAddr::from_pathname(path)
                .expect("canonical fixture socket fits the platform path limit");
        }
        let now = owners::now_ms().expect("native millisecond clock");
        let (learning, signing) = make(&canonical.join("learning"), now);
        let pins = AgentdIntuitionPolicyPinsV2 {
            policy_profile_digest: digest("native-policy-profile"),
            policy_digest: digest("native-policy"),
            policy_generation: codex_hepta_intuition::PolicyGeneration::new(/*value*/ 1)
                .expect("policy generation"),
            objective_class_digest: digest("native-objective-class"),
            model_artifact_digest: digest("native-model"),
            scorer_contract_digest: digest("native-scorer"),
            calibration_artifact_digest: digest("native-calibration"),
            ood_artifact_digest: digest("native-ood"),
            risk_rule_digest: digest("native-risk-rule"),
            rng_owner_digest: None,
        };
        let host = Arc::new(
            AgentdIntuitionPolicyHostV1::new_product(
                agent_id.clone(),
                /*spawn_generation*/ 1,
                Arc::clone(&signing.verifier),
                pins,
                Arc::clone(&learning),
            )
            .expect("product intuition owner"),
        );
        let source_id =
            AgentId::parse("00000000-0000-4000-8000-000000000031").expect("source owner");
        let source_workspace = canonical.join("source-workspace");
        std::fs::create_dir(&source_workspace).expect("source workspace");
        let source_record = registry
            .register(
                AgentManifest::new(
                    source_id,
                    WorkspaceBinding::new(&source_workspace, &fleet)
                        .expect("source workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("source manifest"),
            )
            .expect("register the source Memory owner in the original Fleet");
        let source = Arc::new(
            CognitiveStore::open(&source_record.layout)
                .await
                .expect("source Memory"),
        );
        let consumer_store = Arc::new(
            CognitiveStore::open(&identity.layout)
                .await
                .expect("consumer Memory"),
        );
        let replay = AgentdSharedReplayHostV1::new(
            Arc::clone(&source),
            FederationConsumerAccess::new(
                agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            "native.terminal".into(),
            agent_id,
        )
        .expect("Replay host");
        let (artifacts, pins) = open(&canonical.join("artifacts"), now);
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            /*spawn_generation*/ 1,
            replay,
            Arc::clone(&learning),
            artifacts,
            /*capacity*/ 1,
        )
        .expect("native bootstrap");
        let bootstrap = configure(bootstrap);
        let mut config = config
            .with_intuition_policy_host(Arc::clone(&host))
            .expect("attach product host")
            .with_shared_terminal_runtime(bootstrap)
            .expect("attach same owner");
        let owner = config
            .take_shared_terminal_runtime()
            .expect("one owner transfer");
        assert!(config.take_shared_terminal_runtime().is_none());
        let state = Arc::new(
            AgentdState::new(
                identity.clone(),
                registry.clone(),
                /*event_capacity*/ 16,
            )
            .expect("actual Agentd state"),
        );
        state
            .intuition_policy
            .set(host)
            .map_err(|_| "duplicate host")
            .expect("attach state host");
        state
            .attach_cognitive_store(consumer_store)
            .expect("attach Memory");
        state
            .mark_runtime_prerequisites_ready()
            .expect("runtime stores and revocation baseline");
        if matches!(startup, Startup::Running) {
            registry
                .compare_and_transition(
                    &identity.agent_id,
                    /*expected_generation*/ 1,
                    AgentLifecycle::Running,
                )
                .expect("running");
        }
        state.refresh_generation().expect("current generation");
        let fixture = Self {
            root,
            registry,
            identity,
            config,
            state,
            learning,
            signing,
            source,
            handle,
            cancellation: CancellationToken::new(),
            owner: Some(owner),
        };
        (fixture, pins)
    }

    pub fn start(&mut self) -> JoinHandle<Result<(), crate::AgentdError>> {
        tokio::spawn(
            self.owner
                .take()
                .expect("owner starts once")
                .run(Arc::clone(&self.state), self.cancellation.clone()),
        )
    }
}
