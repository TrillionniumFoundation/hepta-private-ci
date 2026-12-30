//! Composition checks reuse existing signed qualification material and real
//! temporary Fleet, Memory, ledger and witness owners. No deployment is started.

use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LedgerWitnessStore;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_paths::HeptaFleetRoot;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceBootstrapV1;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;

#[path = "native_terminal_owners_test_support.rs"]
pub(super) mod owners;

#[derive(Default)]
pub(super) struct UncalledProvider(pub(super) AtomicUsize);

impl AgentdIntelligenceInvocationProviderV1 for UncalledProvider {
    fn build(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.0.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Err(AgentdError::Invalid("bootstrap invoked a provider".into()))
    }
}

pub(super) enum TerminalBinding {
    Current,
    OtherAgent,
    NextGeneration,
}

pub(super) struct Setup {
    pub(super) root: tempfile::TempDir,
    pub(super) config: AgentdConfig,
    pub(super) bootstrap: AgentdIntelligenceBootstrapV1,
    pub(super) handle: SharedTerminalRuntimeHandleV1,
    pub(super) provider: Arc<UncalledProvider>,
    pub(super) learning: Arc<IntuitionPolicyLearningSink>,
    pub(super) signed: super::super::Fixture,
}

pub(super) fn reopen(identity: &AgentdIdentity) -> Result<AgentdConfig, AgentdError> {
    AgentdConfig::load(
        identity.fleet_root.clone(),
        identity.agent_id.clone(),
        identity.spawn_generation,
        identity.home_root.clone(),
        identity.run_root.clone(),
        identity.home_root.clone(),
        identity.workspace.clone(),
    )
}

pub(super) fn ledger(path: &Path, trust: ActivatedLearningTrustV1) -> Arc<IntuitionPolicyLearningSink> {
    std::fs::create_dir(path).expect("ledger directory");
    let create = |name| {
        OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("owner file")
    };
    let binding = owners::digest("bootstrap-ledger-binding");
    let durable = DurableLedger::create(create("ledger"), binding, /*max_records*/ 64)
        .expect("durable ledger");
    let witness =
        LedgerWitnessStore::create(create("witness"), binding).expect("independent witness");
    let directory = owners::open_directory(path).expect("directory handle");
    Arc::new(IntuitionPolicyLearningSink::new(
        LedgerWriter::from_durable(durable, witness, trust, &directory, &directory)
            .expect("activated production writer"),
    ))
}

impl Setup {
    pub(super) async fn new(binding: TerminalBinding) -> Self {
        let root = tempfile::tempdir().expect("temporary root");
        let path = root.path().canonicalize().expect("canonical root");
        let fleet = HeptaFleetRoot::parse(path.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet.clone()).expect("fleet registry");
        let workspace = path.join("workspace");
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
            .expect("registration");
        registry
            .compare_and_transition(
                &agent_id,
                /*expected_generation*/ 0,
                AgentLifecycle::Starting,
            )
            .expect("starting");
        let config = AgentdConfig::load(
            path.join("fleet"),
            agent_id.clone(),
            /*spawn_generation*/ 1,
            record.layout.home_root().to_path_buf(),
            record.layout.run_root().to_path_buf(),
            record.layout.home_root().to_path_buf(),
            workspace,
        )
        .expect("live writer lock");
        let identity = config.identity();
        let (signed, trust) = super::super::signed::signed_fixture();
        let authority_file = path.join("authority.json");
        super::super::write_authority_file(
            &authority_file,
            &signed.owners,
            signed.request.snapshot.revocation_frontier_digest(),
        );
        let learning = ledger(&path.join("learning"), trust.clone());
        let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031").expect("source");
        let source_workspace = path.join("source-workspace");
        std::fs::create_dir(&source_workspace).expect("source workspace");
        registry
            .register(
                AgentManifest::new(
                    source_id.clone(),
                    WorkspaceBinding::new(&source_workspace, &fleet)
                        .expect("source workspace binding"),
                    ResourceBudget::local_default(),
                )
                .expect("source manifest"),
            )
            .expect("complete source Fleet registration");
        let source = Arc::new(
            CognitiveStore::open(&fleet.layout().agent(&source_id))
                .await
                .expect("real Memory store"),
        );
        let replay = AgentdSharedReplayHostV1::new(
            source,
            FederationConsumerAccess::new(
                agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&identity.workspace),
            ),
            "native.terminal".into(),
            agent_id.clone(),
        )
        .expect("consumer identity only, no Replay grant");
        let (terminal_agent, generation) = match binding {
            TerminalBinding::Current => (agent_id, 1),
            TerminalBinding::OtherAgent => (source_id, 1),
            TerminalBinding::NextGeneration => (agent_id, 2),
        };
        let (terminal, handle) = SharedTerminalRuntimeBootstrapV1::new(
            terminal_agent,
            generation,
            replay,
            Arc::clone(&learning),
            owners::artifact_owner(&path.join("artifacts"), owners::now_ms().expect("clock"))
                .expect("existing artifact qualification owner"),
            /*capacity*/ 1,
        )
        .expect("terminal owner");
        let provider = Arc::new(UncalledProvider::default());
        let pins = AgentdIntuitionPolicyPinsV2 {
            policy_profile_digest: owners::digest("bootstrap-profile"),
            policy_digest: signed.inputs.intuition_request.policy_digest,
            policy_generation: codex_hepta_intuition::PolicyGeneration::new(
                signed.inputs.intuition_request.policy_generation,
            )
            .expect("generation"),
            objective_class_digest: signed.inputs.intuition_request.objective_class_digest,
            model_artifact_digest: owners::digest("bootstrap-model"),
            scorer_contract_digest: owners::digest("bootstrap-scorer"),
            calibration_artifact_digest: signed
                .inputs
                .intuition_request
                .calibration
                .artifact_digest,
            ood_artifact_digest: signed.inputs.intuition_request.ood.artifact_digest,
            risk_rule_digest: owners::digest("bootstrap-risk"),
            rng_owner_digest: None,
        };
        Self {
            root,
            config,
            bootstrap: AgentdIntelligenceBootstrapV1 {
                authority_file,
                authority_verifier: super::super::authority_verifier(),
                evaluation_trust: trust,
                invocation_provider: provider.clone(),
                policy_pins: pins,
                learning: Arc::clone(&learning),
                shared_terminal: terminal,
            },
            handle,
            provider,
            learning,
            signed,
        }
    }
}

pub(super) fn assert_writer_owned(identity: &AgentdIdentity) {
    let error = reopen(identity)
        .err()
        .expect("live writer must reject a duplicate");
    assert!(matches!(error, AgentdError::Invalid(message)
        if message.contains("already has a live writer lock")));
}

pub(super) fn assert_empty(config: &mut AgentdConfig) {
    assert!(config.intelligence_product_runner().is_none());
    assert!(config.intelligence_invocation_provider().is_none());
    assert!(config.intuition_policy_host().is_none());
    assert!(config.take_shared_terminal_runtime().is_none());
}

