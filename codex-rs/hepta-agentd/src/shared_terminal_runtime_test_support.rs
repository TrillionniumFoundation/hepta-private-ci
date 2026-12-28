//! Synthetic test credentials, actual durable owners and Fleet/Memory stores.
#[cfg(not(windows))]
use std::fs::File;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::LedgerWitnessStore;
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

#[path = "native_terminal_owners_test_support.rs"]
mod owners;
pub(crate) use owners::digest;

#[cfg(windows)]
#[path = "witness_failure_test_support.rs"]
mod witness_failure;

pub(crate) enum WitnessMode {
    Writable,
    // Preserve the existing fixture selector. Unix recovers a read-only handle;
    // Windows injects the post-initialization witness length fault below.
    ReadOnly,
}

// The unit suite retains its established assertion boundary. Shared setup
// itself returns errors so the public integration can propagate every failure.
pub(super) struct Signing(
    owners::Signing,
    #[cfg(windows)] Option<witness_failure::WitnessTailFault>,
);

impl std::ops::Deref for Signing {
    type Target = owners::Signing;
    fn deref(&self) -> &Self::Target {
        &self.0
    }
}

impl Signing {
    #[cfg(windows)]
    pub(super) fn remove_injected_witness_tail(&self) {
        self.1
            .as_ref()
            .expect("witness fault was armed")
            .remove_injected_tail()
            .expect("remove only the injected witness byte");
    }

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

pub(super) fn decision(name: &str) -> codex_hepta_learning_ledger::ProductionDecisionV2 {
    owners::decision(name).expect("fixture Decision")
}

pub(super) fn artifact_owner(
    path: &Path,
    now: u64,
) -> codex_hepta_learning_artifacts::LearningArtifactOwnerService {
    owners::artifact_owner(path, now).expect("fixture artifact owner")
}

pub(super) fn learning(
    path: &Path,
    mode: WitnessMode,
    now: u64,
) -> (Arc<IntuitionPolicyLearningSink>, Signing) {
    #[cfg(windows)]
    let mut witness_fault = None;
    let (writer, signing) = owners::learning_with_witness_file(
        path,
        |witness_file, binding| {
            let witness = match mode {
                WitnessMode::Writable => LedgerWitnessStore::create(witness_file, binding)?,
                WitnessMode::ReadOnly => {
                    #[cfg(windows)]
                    {
                        let writable =
                            LedgerWitnessStore::create(witness_file.try_clone()?, binding)?;
                        witness_fault =
                            Some(witness_failure::WitnessTailFault::capture(witness_file)?);
                        writable
                    }
                    #[cfg(not(windows))]
                    {
                        let writable = LedgerWitnessStore::create(witness_file, binding)?;
                        drop(writable);
                        LedgerWitnessStore::recover(File::open(path.join("witness"))?, binding)?
                    }
                }
            };
            Ok(witness)
        },
        now,
    )
    .expect("fixture learning owner");
    #[cfg(windows)]
    if let Some(fault) = &witness_fault {
        fault
            .arm()
            .expect("arm witness tail fault after owner initialization");
    }
    #[cfg(windows)]
    let signing = Signing(signing, witness_fault);
    #[cfg(not(windows))]
    let signing = Signing(signing);
    (Arc::new(IntuitionPolicyLearningSink::new(writer)), signing)
}

pub(crate) struct Fixture {
    pub root: tempfile::TempDir,
    pub registry: FleetRegistry,
    pub identity: AgentdIdentity,
    pub config: AgentdConfig,
    pub artifact_config: codex_hepta_learning_artifacts::LearningArtifactOwnerServiceConfigV1,
    pub state: Arc<AgentdState>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub(super) signing: Signing,
    pub source: Arc<CognitiveStore>,
    pub handle: SharedTerminalRuntimeHandleV1,
    pub cancellation: CancellationToken,
    pub owner: Option<SharedTerminalRuntimeOwnerV1>,
}

impl Fixture {
    pub async fn new(mode: WitnessMode) -> Self {
        let root = tempfile::tempdir().expect("temporary root");
        let canonical = root.path().canonicalize().expect("canonical root");
        let fleet_path = canonical.join("fleet");
        let fleet = HeptaFleetRoot::parse(fleet_path.clone()).expect("fleet root");
        #[cfg(windows)]
        {
            // The unregistered source owner starts below this host-owned parent.
            // Create the fixture parents privately before Fleet initializes them;
            // existing ownership or ACLs are never repaired.
            let _fleet = codex_utils_path::create_private_state_directory(&fleet_path)
                .expect("private fixture fleet");
            let _agents =
                codex_utils_path::create_private_state_directory(fleet.layout().agents_root())
                    .expect("private fixture agent parent");
        }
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
        let now = owners::now_ms().expect("native millisecond clock");
        let (learning, signing) = learning(&canonical.join("learning"), mode, now);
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
        let source = Arc::new(
            CognitiveStore::open(&fleet.layout().agent(&source_id))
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
        let artifact_config = owners::new_artifact_config(&canonical.join("artifacts"), now)
            .expect("artifact config");
        let artifacts = codex_hepta_learning_artifacts::LearningArtifactOwnerService::open(
            artifact_config.clone(),
        )
        .expect("fixture artifact owner");
        let (bootstrap, handle) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            /*spawn_generation*/ 1,
            replay,
            Arc::clone(&learning),
            artifacts,
            /*capacity*/ 1,
        )
        .expect("native bootstrap");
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
        registry
            .compare_and_transition(
                &identity.agent_id,
                /*expected_generation*/ 1,
                AgentLifecycle::Running,
            )
            .expect("running");
        state.refresh_generation().expect("current generation");
        Self {
            root,
            registry,
            identity,
            config,
            artifact_config,
            state,
            learning,
            signing,
            source,
            handle,
            cancellation: CancellationToken::new(),
            owner: Some(owner),
        }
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
