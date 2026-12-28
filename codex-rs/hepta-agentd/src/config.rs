use std::ffi::OsString;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_memory::MemoryFederationHostProfile;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;

use crate::AgentdError;

#[cfg(unix)]
#[path = "config_checkpointed_objective.rs"]
mod checkpointed_objective;
#[cfg(unix)]
pub(crate) use checkpointed_objective::CheckpointedCanonicalIntelligenceConfig;
#[cfg(unix)]
pub(crate) use checkpointed_objective::CheckpointedObjectiveOwnerConfig;
#[cfg(all(test, unix))]
pub(crate) use checkpointed_objective::tests::fixture as checkpointed_objective_test_config;

#[path = "config_finite_application.rs"]
mod finite_application;

#[path = "config_episodic.rs"]
mod episodic;

#[path = "config_dev_memory.rs"]
mod dev_memory;

#[path = "config_circuit_task.rs"]
mod circuit_task;

#[cfg(target_os = "linux")]
#[path = "config_run_start_retention.rs"]
mod run_start_retention;

#[cfg(target_os = "linux")]
#[path = "config_source_capture.rs"]
mod source_capture;

#[cfg(target_os = "linux")]
#[path = "config_q24_successor.rs"]
mod q24_successor;

#[cfg(target_os = "linux")]
#[path = "config_initial_q24.rs"]
mod initial_q24;

#[path = "config_q24_circuit_task.rs"]
#[cfg(target_os = "linux")]
mod q24_circuit_task;

#[cfg(target_os = "linux")]
#[path = "config_q24_completed_history.rs"]
mod q24_completed_history;

#[cfg(target_os = "linux")]
#[path = "config_q24_outcome.rs"]
mod q24_outcome;

#[cfg(target_os = "linux")]
#[path = "config_resident_learning.rs"]
mod resident_learning;

#[cfg(target_os = "linux")]
#[path = "config_root_learning.rs"]
mod root_learning;

#[path = "config_sockets.rs"]
mod sockets;
pub(crate) use sockets::AgentdSocketInputs;

#[cfg(target_os = "linux")]
#[path = "config_root_handoff.rs"]
mod root_handoff;
#[cfg(target_os = "linux")]
pub use root_handoff::PreparedRootAgentdConfig;
#[cfg(target_os = "linux")]
pub use root_handoff::drop_root_native_owner_credentials;

pub const HEPTA_AGENT_ID_ENV: &str = "HEPTA_AGENT_ID";
pub const HEPTA_AGENT_GENERATION_ENV: &str = "HEPTA_AGENT_GENERATION";
pub const HEPTA_AGENT_HOME_ENV: &str = "HEPTA_AGENT_HOME";
pub const HEPTA_AGENT_RUN_ROOT_ENV: &str = "HEPTA_AGENT_RUN_ROOT";
pub const HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV: &str = "HEPTA_COGNITIVE_RETRIEVAL_MODE";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIdentity {
    pub agent_id: AgentId,
    pub layout: HeptaAgentLayout,
    pub spawn_generation: u64,
    pub fleet_root: PathBuf,
    pub workspace: PathBuf,
    pub resources: ResourceBudget,
    pub home_root: PathBuf,
    pub run_root: PathBuf,
    pub control_socket: PathBuf,
    pub app_server_socket: PathBuf,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CognitiveRetrievalMode {
    Compatibility,
    Shadow,
    Canary,
    HnmfRequired,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum CognitiveRetrievalApplication {
    Compatibility,
    ObserveOnly,
    Apply,
}

/// Deterministic request-ID routing; this is not randomized experiment allocation.
pub const COGNITIVE_RETRIEVAL_CANARY_DENOMINATOR: u64 = 16;

impl CognitiveRetrievalMode {
    #[must_use]
    pub const fn requires_current_context(self) -> bool {
        !matches!(self, Self::Compatibility)
    }

    #[must_use]
    pub(crate) const fn application(self, request_id: u64) -> CognitiveRetrievalApplication {
        match self {
            Self::Compatibility => CognitiveRetrievalApplication::Compatibility,
            Self::Shadow => CognitiveRetrievalApplication::ObserveOnly,
            Self::Canary => {
                if request_id.is_multiple_of(COGNITIVE_RETRIEVAL_CANARY_DENOMINATOR) {
                    CognitiveRetrievalApplication::Apply
                } else {
                    CognitiveRetrievalApplication::ObserveOnly
                }
            }
            Self::HnmfRequired => CognitiveRetrievalApplication::Apply,
        }
    }
}

impl CognitiveRetrievalApplication {
    #[must_use]
    pub(crate) const fn applies_selection(self) -> bool {
        matches!(self, Self::Apply)
    }
}

fn parse_cognitive_retrieval_mode(
    value: Option<OsString>,
) -> Result<CognitiveRetrievalMode, AgentdError> {
    let Some(value) = value.filter(|value| !value.is_empty()) else {
        return Ok(CognitiveRetrievalMode::Compatibility);
    };
    let value = value.into_string().map_err(|_| {
        AgentdError::Invalid(format!(
            "{HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV} must be UTF-8"
        ))
    })?;
    match value.as_str() {
        "compatibility" => Ok(CognitiveRetrievalMode::Compatibility),
        "shadow" => Ok(CognitiveRetrievalMode::Shadow),
        "canary" => Ok(CognitiveRetrievalMode::Canary),
        "required" | "hnmf-required" => Ok(CognitiveRetrievalMode::HnmfRequired),
        _ => Err(AgentdError::Invalid(format!(
            "{HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV} must be compatibility, shadow, canary, required or hnmf-required"
        ))),
    }
}

fn parse_cognitive_retrieval_mode_selection(
    value: Option<OsString>,
) -> Result<Option<CognitiveRetrievalMode>, AgentdError> {
    let explicit = value.as_ref().is_some_and(|value| !value.is_empty());
    let mode = parse_cognitive_retrieval_mode(value)?;
    Ok(explicit.then_some(mode))
}

fn cognitive_retrieval_mode_from_process_environment()
-> Result<Option<CognitiveRetrievalMode>, AgentdError> {
    parse_cognitive_retrieval_mode_selection(std::env::var_os(HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV))
}

enum WriterSource {
    OrdinaryPath,
    #[cfg(target_os = "linux")]
    RootDescriptor(std::sync::Arc<File>),
}

pub struct AgentdConfig {
    borrowed_provider_auth_store: Option<codex_app_server::BorrowedProviderAuthStore>,
    identity: AgentdIdentity,
    sockets: AgentdSocketInputs,
    registry: FleetRegistry,
    authbus_trust_file: Option<PathBuf>,
    dev_memory_owner_file: Option<PathBuf>,
    evidence_trust_file: Option<PathBuf>,
    automation_effect_host_file: Option<PathBuf>,
    evidence_recovery_frontier_file: Option<PathBuf>,
    evidence_recovery_frontier_trust_file: Option<PathBuf>,
    objective_profile_file: Option<PathBuf>,
    #[cfg(unix)]
    checkpointed_objective_owner: Option<checkpointed_objective::CheckpointedObjectiveOwnerConfig>,
    #[cfg(unix)]
    checkpointed_canonical_intelligence: Option<CheckpointedCanonicalIntelligenceConfig>,
    notes_objective: Option<crate::AgentdNotesObjectiveConfig>,
    desktop_objective: Option<crate::AgentdDesktopObjectiveConfig>,
    original_notes_seed_only: bool,
    #[cfg(target_os = "linux")]
    notes_ui: Option<crate::AgentdNotesUiRuntime>,
    #[cfg(target_os = "linux")]
    notes_thread_tools: Option<crate::AgentdNotesThreadToolRuntime>,
    #[cfg(target_os = "linux")]
    pub(crate) paired_training_consumer:
        Option<crate::paired_preparation::training::consumer::OriginalPairedTrainingConsumer>,
    #[cfg(target_os = "linux")]
    desktop_thread_tools: Option<crate::AgentdDesktopThreadToolRuntime>,
    objective_input_owner: Option<std::sync::Arc<crate::AgentdObjectiveInputOwnerV1>>,
    predecision_input_owner: Option<std::sync::Arc<crate::AgentdPredecisionInputOwnerV1>>,
    cell_learning_observation_owner:
        Option<std::sync::Arc<crate::AgentdCellLearningObservationOwnerV1>>,
    authbus_checkpoint_file: Option<PathBuf>,
    cognitive_ranker: Option<std::sync::Arc<crate::PinnedCognitiveRanker>>,
    episodic_snapshot_import: Option<std::sync::Arc<crate::episodic_import::EpisodicImportIngress>>,
    production_operations: Option<crate::AgentdProductionOperationRuntimeConfig>,
    compaction_recovery_runtime: Option<crate::AgentdCompactionRecoveryRuntimeConfigV1>,
    production_writer_host: Option<std::sync::Arc<crate::AgentdProductionWriterHost>>,
    native_memory_cell: Option<std::sync::Arc<crate::AgentdNativeMemoryCell>>,
    native_memory_registration: Option<std::sync::Arc<crate::AgentdNativeMemoryRegistrationV1>>,
    #[cfg(target_os = "linux")]
    native_memory_process_host:
        Option<std::sync::Arc<crate::native_memory_host_bootstrap::NativeMemoryProcessHost>>,
    cognitive_retrieval_mode: CognitiveRetrievalMode,
    cognitive_retrieval_mode_explicit: bool,
    memory_federation_host_profile: MemoryFederationHostProfile,
    cognitive_retrieval_context: Option<std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
    cognitive_retrieval_learning: Option<std::sync::Arc<crate::CognitiveRetrievalLearningSink>>,
    memory_cell_persistence: Option<std::sync::Arc<crate::AgentdMemoryCellPersistenceHostV1>>,
    plasticity_bootstrap: Option<crate::PlasticityRuntimeBootstrapV1>,
    learning_iteration_bootstrap: Option<crate::LearningIterationRuntimeBootstrapV1>,
    #[cfg(target_os = "linux")]
    root_learning_inputs: Option<crate::AgentdRootLearningInputsV1>,
    #[cfg(target_os = "linux")]
    resident_learning_delivery: Option<crate::AgentdRootResidentDeliveryV3>,
    terminal_learning_bootstrap: Option<crate::TerminalLearningRuntimeBootstrapV1>,
    shared_terminal_bootstrap: Option<crate::SharedTerminalRuntimeBootstrapV1>,
    native_capture_bootstrap: Option<crate::NativeCaptureProcessBootstrapV1>,
    cell_evidence_bootstrap: Option<crate::AgentdCellEvidenceBootstrapV1>,
    neuron_generation_bootstrap: Option<crate::NeuronGenerationRuntimeBootstrapV2>,
    circuit_task_bootstrap: Option<crate::CircuitTaskRuntimeBootstrapV1>,
    #[cfg(target_os = "linux")]
    original_q24_outcome_control:
        Option<std::sync::Arc<crate::OriginalCellQ24TaskLedgerProducerV1>>,
    #[cfg(target_os = "linux")]
    original_q24_completed_history: Option<
        std::sync::Arc<crate::root_completed_learning_history::OriginalCompletedLearningHistoryV1>,
    >,
    circuit_task_invocation:
        Option<std::sync::Arc<dyn crate::AgentdCircuitTaskInvocationProviderV1>>,
    #[cfg(target_os = "linux")]
    original_source_close: Option<crate::circuit_task::OriginalCircuitSourceCloseV1>,
    #[cfg(target_os = "linux")]
    original_source_capture:
        Option<crate::production_launcher::source_capture::OriginalSourceCaptureRequestV1>,
    #[cfg(target_os = "linux")]
    original_run_start_retention:
        Option<crate::production_launcher::run_start_retention::OriginalInitialRunStartRetainerV1>,
    intuition_policy_host: Option<std::sync::Arc<crate::AgentdIntuitionPolicyHostV1>>,
    intelligence_product_runner: Option<std::sync::Arc<crate::AgentdIntelligenceProductRunnerV1>>,
    intelligence_invocation_provider:
        Option<std::sync::Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>>,
    intelligence_physical_host: Option<std::sync::Arc<dyn crate::AgentdIntelligencePhysicalHostV1>>,
    #[cfg(unix)]
    registered_software: Option<std::sync::Arc<crate::RegisteredSoftwareExecutionHostV1>>,
    // Drop original facade state before the final registered process-owner file.
    _writer_lock: std::sync::Arc<File>,
}

impl AgentdConfig {
    pub fn from_process_environment() -> Result<Self, AgentdError> {
        let cognitive_retrieval_mode = cognitive_retrieval_mode_from_process_environment()?;
        let fleet_root = required_path(codex_hepta_paths::HEPTA_FLEET_ROOT_ENV)?;
        let agent_id = required_utf8(HEPTA_AGENT_ID_ENV)?;
        let spawn_generation = required_utf8(HEPTA_AGENT_GENERATION_ENV)?
            .parse::<u64>()
            .map_err(|_| {
                AgentdError::Invalid(format!(
                    "{HEPTA_AGENT_GENERATION_ENV} must be an unsigned integer"
                ))
            })?;
        let home_root = required_path(HEPTA_AGENT_HOME_ENV)?;
        let run_root = required_path(HEPTA_AGENT_RUN_ROOT_ENV)?;
        let codex_home = required_path("CODEX_HOME")?;
        let current_dir = std::env::current_dir()?;
        Self::load(
            fleet_root,
            AgentId::parse(agent_id).map_err(|error| AgentdError::Invalid(error.to_string()))?,
            spawn_generation,
            home_root,
            run_root,
            codex_home,
            current_dir,
        )
        .map(|config| match cognitive_retrieval_mode {
            Some(mode) => config.with_cognitive_retrieval_mode(mode),
            None => config,
        })
    }

    #[allow(clippy::too_many_arguments)]
    pub fn load(
        fleet_root: PathBuf,
        agent_id: AgentId,
        spawn_generation: u64,
        home_root: PathBuf,
        run_root: PathBuf,
        codex_home: PathBuf,
        current_dir: PathBuf,
    ) -> Result<Self, AgentdError> {
        Self::load_with_writer_source(
            fleet_root,
            agent_id,
            spawn_generation,
            home_root,
            run_root,
            codex_home,
            current_dir,
            WriterSource::OrdinaryPath,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn load_with_writer_source(
        fleet_root: PathBuf,
        agent_id: AgentId,
        spawn_generation: u64,
        home_root: PathBuf,
        run_root: PathBuf,
        codex_home: PathBuf,
        current_dir: PathBuf,
        writer_source: WriterSource,
    ) -> Result<Self, AgentdError> {
        if spawn_generation == 0 {
            return Err(AgentdError::Invalid(
                "spawn generation must be non-zero".to_string(),
            ));
        }
        let typed_fleet_root = HeptaFleetRoot::parse(fleet_root.clone())
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        require_canonical(&fleet_root, "fleet root")?;
        let registry = FleetRegistry::open_existing(typed_fleet_root)?;
        let record = registry
            .load()?
            .agent(&agent_id)
            .cloned()
            .ok_or_else(|| AgentdError::Invalid(format!("unknown fleet agent {agent_id}")))?;

        if record.lifecycle.lifecycle != AgentLifecycle::Starting
            || record.lifecycle.generation != spawn_generation
        {
            return Err(AgentdError::GenerationFenced(format!(
                "agent {agent_id} expected Starting generation {spawn_generation}, found {:?} generation {}",
                record.lifecycle.lifecycle, record.lifecycle.generation
            )));
        }
        require_exact_path(&home_root, record.layout.home_root(), "agent home")?;
        require_exact_path(&run_root, record.layout.run_root(), "agent run root")?;
        require_exact_path(&codex_home, record.layout.home_root(), "Codex home")?;
        let workspace = current_dir.canonicalize()?;
        if workspace != record.manifest.workspace.as_path() {
            return Err(AgentdError::Invalid(format!(
                "process workspace {} does not match manifest {}",
                workspace.display(),
                record.manifest.workspace.as_path().display()
            )));
        }

        let writer_lock = match writer_source {
            WriterSource::OrdinaryPath => std::sync::Arc::new(
                OpenOptions::new()
                    .create(true)
                    .truncate(false)
                    .read(true)
                    .write(true)
                    .open(record.layout.writer_lock())?,
            ),
            #[cfg(target_os = "linux")]
            WriterSource::RootDescriptor(file) => file,
        };
        writer_lock.try_lock().map_err(|error| {
            AgentdError::Invalid(format!(
                "agent {agent_id} already has a live writer lock: {error}"
            ))
        })?;
        let layout = record.layout;
        let control_socket = layout.agentd_control_socket().to_path_buf();
        let app_server_socket = layout.app_server_socket().to_path_buf();

        Ok(Self {
            borrowed_provider_auth_store: None,
            identity: AgentdIdentity {
                agent_id,
                layout,
                spawn_generation,
                fleet_root,
                workspace,
                resources: record.manifest.resources,
                home_root,
                run_root,
                control_socket,
                app_server_socket,
            },
            registry,
            sockets: AgentdSocketInputs::Bind,
            _writer_lock: writer_lock,
            authbus_trust_file: None,
            dev_memory_owner_file: None,
            evidence_trust_file: None,
            automation_effect_host_file: None,
            evidence_recovery_frontier_file: None,
            evidence_recovery_frontier_trust_file: None,
            objective_profile_file: None,
            #[cfg(unix)]
            checkpointed_objective_owner: None,
            #[cfg(unix)]
            checkpointed_canonical_intelligence: None,
            notes_objective: None,
            desktop_objective: None,
            original_notes_seed_only: false,
            #[cfg(target_os = "linux")]
            notes_ui: None,
            #[cfg(target_os = "linux")]
            notes_thread_tools: None,
            #[cfg(target_os = "linux")]
            paired_training_consumer: None,
            #[cfg(target_os = "linux")]
            desktop_thread_tools: None,
            objective_input_owner: None,
            predecision_input_owner: None,
            cell_learning_observation_owner: None,
            authbus_checkpoint_file: None,
            cognitive_ranker: None,
            episodic_snapshot_import: None,
            production_operations: None,
            compaction_recovery_runtime: None,
            production_writer_host: None,
            native_memory_cell: None,
            native_memory_registration: None,
            #[cfg(target_os = "linux")]
            native_memory_process_host: None,
            cognitive_retrieval_mode: CognitiveRetrievalMode::Compatibility,
            cognitive_retrieval_mode_explicit: false,
            memory_federation_host_profile: MemoryFederationHostProfile::default(),
            cognitive_retrieval_context: None,
            cognitive_retrieval_learning: None,
            memory_cell_persistence: None,
            plasticity_bootstrap: None,
            learning_iteration_bootstrap: None,
            #[cfg(target_os = "linux")]
            root_learning_inputs: None,
            #[cfg(target_os = "linux")]
            resident_learning_delivery: None,
            terminal_learning_bootstrap: None,
            shared_terminal_bootstrap: None,
            native_capture_bootstrap: None,
            cell_evidence_bootstrap: None,
            neuron_generation_bootstrap: None,
            circuit_task_bootstrap: None,
            #[cfg(target_os = "linux")]
            original_q24_outcome_control: None,
            #[cfg(target_os = "linux")]
            original_q24_completed_history: None,
            circuit_task_invocation: None,
            #[cfg(target_os = "linux")]
            original_source_close: None,
            #[cfg(target_os = "linux")]
            original_source_capture: None,
            #[cfg(target_os = "linux")]
            original_run_start_retention: None,
            intuition_policy_host: None,
            intelligence_product_runner: None,
            intelligence_invocation_provider: None,
            intelligence_physical_host: None,
            #[cfg(unix)]
            registered_software: None,
        })
    }

    /// Select a deny-only App Server for the unused Notes thread seed.
    /// The retained production attachment is installed only by the final owner.
    #[cfg(target_os = "linux")]
    pub fn with_original_notes_seed_only(mut self) -> Result<Self, AgentdError> {
        crate::notes_thread_execution::inspect(&self.identity.home_root)?;
        self.original_notes_seed_only = true;
        Ok(self)
    }

    pub(crate) fn original_notes_seed_only(&self) -> bool {
        self.original_notes_seed_only
    }

    /// Attach an explicitly opened same-host provider store without changing
    /// this agent's private data home or granting any learning authority.
    pub fn with_borrowed_provider_auth_store(
        mut self,
        store: codex_app_server::BorrowedProviderAuthStore,
    ) -> Result<Self, AgentdError> {
        if self.borrowed_provider_auth_store.is_some() {
            return Err(AgentdError::Invalid(
                "provider auth store already configured".into(),
            ));
        }
        store.require_runtime_home(&self.identity.home_root)?;
        self.borrowed_provider_auth_store = Some(store);
        Ok(self)
    }

    pub(crate) fn take_borrowed_provider_auth_store(
        &mut self,
    ) -> Option<codex_app_server::BorrowedProviderAuthStore> {
        self.borrowed_provider_auth_store.take()
    }

    /// Explicit owner-managed public-key/route registry. No file is generated
    /// or trusted implicitly; the runtime validates and reloads it before use.
    pub fn with_authbus_trust_file(mut self, path: PathBuf) -> Self {
        self.authbus_trust_file = Some(path);
        self
    }

    pub(crate) fn authbus_trust_file(&self) -> Option<&Path> {
        self.authbus_trust_file.as_deref()
    }

    /// Explicit multi-issuer role registry for kernel.evidence product ingress.
    /// The file is owner-controlled and revalidated at each append boundary.
    pub fn with_evidence_trust_file(mut self, path: PathBuf) -> Self {
        self.evidence_trust_file = Some(path);
        self
    }

    pub(crate) fn evidence_trust_file(&self) -> Option<&Path> {
        self.evidence_trust_file.as_deref()
    }

    /// Optional restore/startup gate backed by a signed frontier and a signer
    /// trust file from outside the Agent home rollback domain. Both files are
    /// required together.
    pub fn with_evidence_recovery_frontier_files(
        mut self,
        frontier_file: PathBuf,
        signer_trust_file: PathBuf,
    ) -> Self {
        self.evidence_recovery_frontier_file = Some(frontier_file);
        self.evidence_recovery_frontier_trust_file = Some(signer_trust_file);
        self
    }

    pub(crate) fn evidence_recovery_frontier_files(&self) -> Option<(&Path, &Path)> {
        match (
            self.evidence_recovery_frontier_file.as_deref(),
            self.evidence_recovery_frontier_trust_file.as_deref(),
        ) {
            (Some(frontier), Some(trust)) => Some((frontier, trust)),
            _ => None,
        }
    }

    /// Attach one protected provider/final-use configuration, fixed at startup.
    pub fn with_automation_effect_host_file(mut self, path: PathBuf) -> Self {
        self.automation_effect_host_file = Some(path);
        self
    }

    pub(crate) fn automation_effect_host_file(&self) -> Option<&Path> {
        self.automation_effect_host_file.as_deref()
    }

    /// Explicit owner-managed objective admission profile. A request cannot
    /// select or replace this file; changing it requires a new process generation.
    pub fn with_objective_profile_file(mut self, path: PathBuf) -> Self {
        self.objective_profile_file = Some(path);
        self
    }

    pub(crate) fn objective_profile_file(&self) -> Option<&Path> {
        self.objective_profile_file.as_deref()
    }

    /// Independently retained replay witness. Production signed ingress requires
    /// this alongside the trust file; it must live outside the Agent home.
    pub fn with_authbus_checkpoint_file(mut self, path: PathBuf) -> Self {
        self.authbus_checkpoint_file = Some(path);
        self
    }

    pub(crate) fn authbus_checkpoint_file(&self) -> Option<&Path> {
        self.authbus_checkpoint_file.as_deref()
    }

    /// Attach an explicitly selected, read-only learned consumer. The host must
    /// authenticate the selection and current revocation witness independently.
    /// No CLI/environment default manufactures an evaluator or selection.
    pub fn with_cognitive_ranker(
        mut self,
        ranker: std::sync::Arc<crate::PinnedCognitiveRanker>,
    ) -> Result<Self, AgentdError> {
        ranker
            .require_identity(&self.identity.agent_id, self.identity.spawn_generation)
            .map_err(AgentdError::Invalid)?;
        if self.cognitive_ranker.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive ranker already configured".to_string(),
            ));
        }
        self.cognitive_ranker = Some(ranker);
        Ok(self)
    }

    /// Attach the original selected genesis model to ordinary cognitive reads.
    /// This distinct initial-only route preserves CURRENT/selector revalidation
    /// and cannot satisfy the evaluated-child product qualification contract.
    pub fn attach_selected_initial_neural_cognitive_bootstrap(
        &mut self,
        input: crate::InitialNeuralCognitiveBootstrapV2,
    ) -> Result<(), AgentdError> {
        if self.cognitive_ranker.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive ranker already configured".to_owned(),
            ));
        }
        let ranker = crate::PinnedCognitiveRanker::load_selected_initial_neural(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            input,
        )
        .map_err(AgentdError::Invalid)?;
        self.cognitive_ranker = Some(std::sync::Arc::new(ranker));
        Ok(())
    }

    /// Reconstruct independent selection from complete original owner inputs,
    /// then attach its exact published model to the ordinary cognitive request
    /// path. Missing or invalid inputs fail installation; no default is inferred.
    pub fn with_evaluated_cognitive_bootstrap(
        self,
        input: crate::EvaluatedCognitiveBootstrapV1,
    ) -> Result<Self, AgentdError> {
        let ranker = crate::cognitive_bootstrap::load_evaluated_cognitive_bootstrap_v1(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            input,
        )
        .map_err(AgentdError::Invalid)?;
        self.with_cognitive_ranker(ranker)
    }

    /// Attach the exact neural family through the same canonical product
    /// qualification and selector owners, then the ordinary cognitive path.
    /// The host must supply the existing inference/FinalUse port explicitly;
    /// a descriptor or local qualification fixture cannot grant installation.
    pub fn with_evaluated_neural_cognitive_bootstrap(
        self,
        input: crate::EvaluatedNeuralCognitiveBootstrapV1,
    ) -> Result<Self, AgentdError> {
        let ranker = crate::cognitive_bootstrap::load_evaluated_neural_cognitive_bootstrap_v1(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            input,
        )
        .map_err(AgentdError::Invalid)?;
        self.with_cognitive_ranker(ranker)
    }

    pub(crate) fn cognitive_ranker(&self) -> Option<std::sync::Arc<crate::PinnedCognitiveRanker>> {
        self.cognitive_ranker.clone()
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn require_unconfigured_production_hosts(&self) -> Result<(), AgentdError> {
        if self.production_writer_host.is_some() || self.production_operations.is_some() {
            return Err(AgentdError::Invalid(
                "production host is already configured".to_string(),
            ));
        }
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn install_production_hosts(
        &mut self,
        host: std::sync::Arc<crate::AgentdProductionWriterHost>,
        mut operations: crate::AgentdProductionOperationRuntimeConfig,
    ) -> Result<(), AgentdError> {
        self.require_unconfigured_production_hosts()?;
        operations.verifier = self.retain_production_verifier(operations.verifier);
        operations.validate_for(self)?;
        let writer = host.writer();
        if writer.owner_agent_id() != &self.identity.agent_id
            || host.spawn_generation() != self.identity.spawn_generation
            || writer.authority() != &operations.authority
            || writer.lease_id() != operations.lease_id
            || writer.generation() != operations.lease_generation
        {
            return Err(AgentdError::GenerationFenced(
                "production recovered writer identity differs from Agentd".to_string(),
            ));
        }
        // After every metadata callback and recovery await, recheck the same
        // live verifier immediately before publishing either handle.
        operations
            .verifier
            .verify_sender_process_binding(
                &operations.authority,
                &self.identity.agent_id,
                &operations.lease_id,
                operations.lease_generation,
                self.identity.spawn_generation,
            )
            .map_err(AgentdError::GenerationFenced)?;
        // No fallible operation follows either assignment. The caller has
        // revalidated this same original owner before this exclusive commit.
        self.production_writer_host = Some(host);
        self.production_operations = Some(operations);
        Ok(())
    }

    /// Attach an externally-authorized long-lived production operation host.
    /// Default process-environment startup never manufactures or loads this
    /// authority; an embedding must provide the complete verified runtime
    /// configuration explicitly.
    pub fn with_production_operations(
        mut self,
        mut operations: crate::AgentdProductionOperationRuntimeConfig,
    ) -> Result<Self, AgentdError> {
        operations.validate_for(&self)?;
        if self.production_operations.is_some() {
            return Err(AgentdError::Invalid(
                "production operation runtime already configured".to_string(),
            ));
        }
        operations.verifier = self.retain_production_verifier(operations.verifier);
        self.production_operations = Some(operations);
        Ok(self)
    }

    pub(crate) fn take_production_operations(
        &mut self,
    ) -> Option<crate::AgentdProductionOperationRuntimeConfig> {
        self.production_operations.take()
    }

    /// Schedule bounded metadata recovery for an explicitly opened compaction
    /// host. The embedding supplies its recovered production writer and clock;
    /// default process startup does not manufacture either authority.
    pub fn with_compaction_recovery_runtime(
        mut self,
        recovery: crate::AgentdCompactionRecoveryRuntimeConfigV1,
    ) -> Result<Self, AgentdError> {
        if self.compaction_recovery_runtime.is_some() {
            return Err(AgentdError::Invalid(
                "compaction recovery runtime already configured".to_string(),
            ));
        }
        recovery.require_configuration(&self)?;
        self.compaction_recovery_runtime = Some(recovery);
        Ok(self)
    }

    pub(crate) fn take_compaction_recovery_runtime(
        &mut self,
    ) -> Option<crate::AgentdCompactionRecoveryRuntimeConfigV1> {
        self.compaction_recovery_runtime.take()
    }

    /// Attach an externally verified production cognitive writer to normal
    /// Agentd composition. Agentd never manufactures this authority.
    pub fn with_production_writer_host(
        mut self,
        host: std::sync::Arc<crate::AgentdProductionWriterHost>,
    ) -> Result<Self, AgentdError> {
        if self.production_writer_host.is_some() {
            return Err(AgentdError::Invalid(
                "production cognitive writer host already configured".to_string(),
            ));
        }
        let writer = host.writer();
        if writer.owner_agent_id() != &self.identity.agent_id {
            return Err(AgentdError::GenerationFenced(
                "production cognitive writer owner does not match Agentd identity".to_string(),
            ));
        }
        if host.spawn_generation() != self.identity.spawn_generation {
            return Err(AgentdError::GenerationFenced(format!(
                "production cognitive writer generation {} does not match Agentd spawn generation {}",
                host.spawn_generation(),
                self.identity.spawn_generation
            )));
        }
        self.production_writer_host = Some(host);
        Ok(self)
    }

    pub(crate) fn production_writer_host(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdProductionWriterHost>> {
        self.production_writer_host.clone()
    }

    /// Explicit native decoder opt-in on the already recovered production
    /// writer; neither a query nor daemon startup can choose model authority.
    #[cfg(feature = "qualification-cognitive-write")]
    pub fn with_native_memory_cell(
        mut self,
        cell: std::sync::Arc<crate::AgentdNativeMemoryCell>,
    ) -> Result<Self, AgentdError> {
        let host = self.production_writer_host.as_ref().ok_or_else(|| {
            AgentdError::Invalid(
                "native memory requires the recovered production writer host".to_string(),
            )
        })?;
        if self.native_memory_cell.is_some()
            || self.native_memory_registration.is_some()
            || !std::sync::Arc::ptr_eq(&cell.writer, &host.writer())
        {
            return Err(AgentdError::Invalid(
                "native memory owner differs from registered production host".to_string(),
            ));
        }
        self.native_memory_cell = Some(cell);
        Ok(self)
    }

    pub(crate) fn native_memory_cell(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdNativeMemoryCell>> {
        self.native_memory_cell.clone()
    }

    /// Install external NDU/clock owners after Agentd attaches its actual
    /// Objective runtime and recovered writer. No run is required at startup.
    pub fn with_native_memory_registration(
        mut self,
        registration: std::sync::Arc<crate::AgentdNativeMemoryRegistrationV1>,
    ) -> Result<Self, AgentdError> {
        if self.native_memory_registration.is_some() || self.native_memory_cell.is_some() {
            return Err(AgentdError::Invalid(
                "native memory is already configured".to_string(),
            ));
        }
        self.native_memory_registration = Some(registration);
        Ok(self)
    }

    pub(crate) fn native_memory_registration(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdNativeMemoryRegistrationV1>> {
        self.native_memory_registration.clone()
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn with_native_memory_process_host(
        mut self,
        host: std::sync::Arc<crate::native_memory_host_bootstrap::NativeMemoryProcessHost>,
    ) -> Result<Self, AgentdError> {
        if self.native_memory_process_host.is_some() {
            return Err(AgentdError::Invalid(
                "native memory process host is already configured".into(),
            ));
        }
        self.native_memory_process_host = Some(host);
        Ok(self)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn native_memory_process_host(
        &self,
    ) -> Option<std::sync::Arc<crate::native_memory_host_bootstrap::NativeMemoryProcessHost>> {
        self.native_memory_process_host.clone()
    }

    /// Select a startup retrieval profile. Compatibility keeps owner-ranked
    /// delivery; Shadow evaluates HNMF without applying its selection; Canary
    /// applies it to request IDs divisible by 16. HnmfRequired always applies it.
    /// Every non-compatibility mode requires an authenticated current context
    /// and fails closed instead of silently falling back.
    pub fn with_cognitive_retrieval_mode(mut self, mode: CognitiveRetrievalMode) -> Self {
        self.cognitive_retrieval_mode = mode;
        self.cognitive_retrieval_mode_explicit = true;
        self
    }

    pub(crate) fn cognitive_retrieval_mode(&self) -> CognitiveRetrievalMode {
        if !self.cognitive_retrieval_mode_explicit && self.cognitive_retrieval_context.is_some() {
            CognitiveRetrievalMode::HnmfRequired
        } else {
            self.cognitive_retrieval_mode
        }
    }

    /// Attach an authenticated external-generation/engram currentness source.
    /// The ordinary CLI never manufactures one. Once attached, any currentness
    /// failure closes HNMF retrieval instead of falling back to an older view.
    /// Without an explicit mode selection, this retains the original Apply
    /// behavior. An explicit mode wins regardless of builder order.
    pub fn with_cognitive_retrieval_context(
        mut self,
        current: std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>,
    ) -> Result<Self, AgentdError> {
        if self.cognitive_retrieval_context.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive retrieval context already configured".to_string(),
            ));
        }
        let context = current
            .current(&self.identity.agent_id, self.identity.spawn_generation)
            .map_err(AgentdError::Invalid)?;
        context
            .validate()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        self.cognitive_retrieval_context = Some(current);
        Ok(self)
    }

    pub(crate) fn cognitive_retrieval_context(
        &self,
    ) -> Option<std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>> {
        self.cognitive_retrieval_context.clone()
    }

    /// Attach the actual durable learning-ledger sink for HNMF assignment
    /// evidence. The retrieval currentness provider must already be configured;
    /// Agentd never records generator-relative assignments on the compatibility
    /// path that lacks a frozen HNMF generation.
    pub fn with_cognitive_retrieval_learning(
        mut self,
        sink: std::sync::Arc<crate::CognitiveRetrievalLearningSink>,
    ) -> Result<Self, AgentdError> {
        if self.cognitive_retrieval_context.is_none() {
            return Err(AgentdError::Invalid(
                "retrieval learning requires a configured current retrieval context".to_string(),
            ));
        }
        if self.cognitive_retrieval_learning.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive retrieval learning sink already configured".to_string(),
            ));
        }
        self.cognitive_retrieval_learning = Some(sink);
        Ok(self)
    }

    pub(crate) fn cognitive_retrieval_learning(
        &self,
    ) -> Option<std::sync::Arc<crate::CognitiveRetrievalLearningSink>> {
        self.cognitive_retrieval_learning.clone()
    }

    /// Opt into graph/RecallPacket persistence on the same independently
    /// recovered writer. The attached context provider must authenticate the
    /// manifest/NDU state and durably retain exact checkpoint/recovery pins.
    pub fn with_memory_cell_persistence(mut self) -> Result<Self, AgentdError> {
        if self.memory_cell_persistence.is_some() {
            return Err(AgentdError::Invalid(
                "MemoryCell persistence already configured".into(),
            ));
        }
        let host = self.production_writer_host.as_ref().ok_or_else(|| {
            AgentdError::Invalid(
                "MemoryCell persistence requires the recovered production writer host".into(),
            )
        })?;
        let current = self.cognitive_retrieval_context.as_ref().ok_or_else(|| {
            AgentdError::Invalid(
                "MemoryCell persistence requires the authenticated retrieval context".into(),
            )
        })?;
        let persistence = crate::AgentdMemoryCellPersistenceHostV1::new(
            host.writer(),
            std::sync::Arc::clone(current),
            self.identity.spawn_generation,
        )
        .map_err(AgentdError::Invalid)?;
        self.memory_cell_persistence = Some(std::sync::Arc::new(persistence));
        Ok(self)
    }

    /// Retain this handle when the embedding needs to inspect or acknowledge a
    /// checkpoint committed before external witness retention failed.
    pub fn memory_cell_persistence(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdMemoryCellPersistenceHostV1>> {
        self.memory_cell_persistence.clone()
    }

    /// Attach one explicitly constructed governed plasticity bootstrap envelope.
    /// Agentd itself consumes the envelope, creates the bounded channel, retains
    /// the sole mutable owner and stores the producer handle in daemon state.
    /// There is no ambient/default plasticity writer.
    pub fn with_plasticity_runtime_bootstrap(
        mut self,
        bootstrap: crate::PlasticityRuntimeBootstrapV1,
    ) -> Result<Self, AgentdError> {
        if self.plasticity_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "plasticity runtime bootstrap already configured".to_string(),
            ));
        }
        self.plasticity_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_plasticity_runtime_bootstrap(
        &mut self,
    ) -> Option<crate::PlasticityRuntimeBootstrapV1> {
        self.plasticity_bootstrap.take()
    }

    /// Attach learning for this exact workspace and generation, sharing the
    /// configured product intuition sink's sole LedgerWriter instance.
    pub fn with_shared_terminal_runtime(
        mut self,
        bootstrap: crate::SharedTerminalRuntimeBootstrapV1,
    ) -> Result<Self, AgentdError> {
        if self.native_capture_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "capture-only owner already configured".into(),
            ));
        }
        bootstrap.require_identity(&self.identity)?;
        let host = self.intuition_policy_host.as_ref().ok_or_else(|| {
            AgentdError::Invalid(
                "configure the product intuition owner before shared terminal learning".into(),
            )
        })?;
        bootstrap.require_policy_host(host)?;
        if self.shared_terminal_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "shared terminal runtime already configured".into(),
            ));
        }
        self.shared_terminal_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_shared_terminal_runtime(
        &mut self,
    ) -> Option<crate::shared_terminal_runtime::SharedTerminalRuntimeOwnerV1> {
        self.shared_terminal_bootstrap
            .take()
            .map(crate::SharedTerminalRuntimeBootstrapV1::into_owner)
    }

    pub fn with_native_capture_process(
        mut self,
        bootstrap: crate::NativeCaptureProcessBootstrapV1,
    ) -> Result<Self, AgentdError> {
        bootstrap.require_identity(&self.identity)?;
        if self.native_capture_bootstrap.is_some()
            || self.shared_terminal_bootstrap.is_some()
            || self.intuition_policy_host.is_some()
        {
            return Err(AgentdError::Invalid(
                "learning owner already configured".into(),
            ));
        }
        self.native_capture_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_native_capture_process(
        &mut self,
    ) -> Option<crate::NativeCaptureProcessBootstrapV1> {
        self.native_capture_bootstrap.take()
    }

    /// Transfer an existing Cell journal to the real host's read-only task.
    pub fn with_cell_evidence_runtime(
        mut self,
        bootstrap: crate::AgentdCellEvidenceBootstrapV1,
    ) -> Result<Self, AgentdError> {
        bootstrap.require_identity(&self.identity)?;
        if self.cell_evidence_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "Cell evidence owner already configured".into(),
            ));
        }
        self.cell_evidence_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_cell_evidence_runtime(
        &mut self,
    ) -> Option<crate::AgentdCellEvidenceBootstrapV1> {
        self.cell_evidence_bootstrap.take()
    }

    /// Explicit control-owner opt-in. Work runs separately from foreground turns.
    /// The governed plasticity owner must also be attached before runtime start.
    pub fn with_learning_iteration_bootstrap(
        mut self,
        bootstrap: crate::LearningIterationRuntimeBootstrapV1,
    ) -> Result<Self, AgentdError> {
        #[cfg(target_os = "linux")]
        self.require_root_learning_assembled()?;
        bootstrap.require_identity(&self.identity)?;
        #[cfg(target_os = "linux")]
        if self.resident_learning_delivery.is_some() {
            return Err(AgentdError::Invalid(
                "resident learning already configured".into(),
            ));
        }
        if self.learning_iteration_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "learning iteration owner already configured".into(),
            ));
        }
        self.learning_iteration_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_learning_iteration_bootstrap(
        &mut self,
    ) -> Option<crate::LearningIterationRuntimeBootstrapV1> {
        self.learning_iteration_bootstrap.take()
    }

    /// Attach the narrow native terminal-value learner explicitly. It shares
    /// the existing ledger/Memory owners and runs outside foreground turns.
    pub fn with_terminal_learning_bootstrap(
        mut self,
        bootstrap: crate::TerminalLearningRuntimeBootstrapV1,
    ) -> Result<Self, AgentdError> {
        bootstrap.require_identity(&self.identity)?;
        self.require_terminal_learning_unconfigured()?;
        self.terminal_learning_bootstrap =
            Some(bootstrap.with_process_writer(std::sync::Arc::clone(&self._writer_lock))?);
        Ok(self)
    }

    pub(crate) fn require_terminal_learning_unconfigured(&self) -> Result<(), AgentdError> {
        if self.terminal_learning_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "terminal learning owner already configured".into(),
            ));
        }
        Ok(())
    }

    pub(crate) fn take_terminal_learning_bootstrap(
        &mut self,
    ) -> Result<Option<crate::TerminalLearningRuntimeBootstrapV1>, AgentdError> {
        self.terminal_learning_bootstrap
            .take()
            .map(|bootstrap| {
                bootstrap.with_process_writer(std::sync::Arc::clone(&self._writer_lock))
            })
            .transpose()
    }

    /// Attach an already admitted stateful control adapter and its exclusive
    /// journal. Ordinary process configuration leaves this service absent.
    pub fn with_neuron_generation_bootstrap(
        mut self,
        bootstrap: crate::NeuronGenerationRuntimeBootstrapV2,
    ) -> Result<Self, AgentdError> {
        bootstrap.require_identity(&self.identity)?;
        self.require_neuron_generation_profile()?;
        self.neuron_generation_bootstrap =
            Some(bootstrap.with_process_writer(std::sync::Arc::clone(&self._writer_lock))?);
        Ok(self)
    }

    /// Check the explicit generation profile before opening its durable owners.
    pub fn require_neuron_generation_profile(&self) -> Result<(), AgentdError> {
        if self.neuron_generation_bootstrap.is_some()
            || self.notes_objective.is_some()
            || self.desktop_objective.is_some()
            || self.episodic_snapshot_import.is_some()
        {
            return Err(AgentdError::Invalid(
                "generation service requires its own explicit non-finite profile".into(),
            ));
        }
        Ok(())
    }

    pub(crate) fn take_neuron_generation_bootstrap(
        &mut self,
    ) -> Option<crate::NeuronGenerationRuntimeBootstrapV2> {
        self.neuron_generation_bootstrap.take()
    }

    /// Attach the authenticated current intuition-policy product caller.
    /// The caller is pinned to this exact Agentd identity/generation and owns
    /// no model, scorer, RNG or learning facts itself.
    pub fn with_intuition_policy_host(
        mut self,
        host: std::sync::Arc<crate::AgentdIntuitionPolicyHostV1>,
    ) -> Result<Self, AgentdError> {
        if self.native_capture_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "capture-only owner already configured".into(),
            ));
        }
        host.require_identity(&self.identity.agent_id, self.identity.spawn_generation)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if self.intuition_policy_host.is_some() {
            return Err(AgentdError::Invalid(
                "intuition policy host already configured".to_string(),
            ));
        }
        self.intuition_policy_host = Some(host);
        Ok(self)
    }

    pub(crate) fn intuition_policy_host(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdIntuitionPolicyHostV1>> {
        self.intuition_policy_host.clone()
    }

    /// Compose the canonical intelligence product caller into this daemon.
    /// No authority file, signer identity, or verifying key is inferred.
    pub fn with_intelligence_product_runner(
        mut self,
        runner: std::sync::Arc<crate::AgentdIntelligenceProductRunnerV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        if self.intelligence_product_runner.is_some() {
            return Err(AgentdError::Invalid(
                "intelligence product runner already configured".to_string(),
            ));
        }
        self.intelligence_product_runner = Some(runner);
        Ok(self)
    }

    pub(crate) fn intelligence_product_runner(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdIntelligenceProductRunnerV1>> {
        self.intelligence_product_runner.clone()
    }

    /// Attach the host-owned provider that derives seven-owner inputs for the
    /// existing ObjectiveStart product ingress.  The provider is never
    /// constructed from request bytes.
    pub fn with_intelligence_invocation_provider(
        mut self,
        provider: std::sync::Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        if self.intelligence_invocation_provider.is_some() {
            return Err(AgentdError::Invalid(
                "intelligence invocation provider already configured".to_string(),
            ));
        }
        self.intelligence_invocation_provider = Some(provider);
        Ok(self)
    }

    pub(crate) fn intelligence_invocation_provider(
        &self,
    ) -> Option<std::sync::Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>> {
        self.intelligence_invocation_provider.clone()
    }

    /// Explicit host opt-in to the distinct registered pure-program effect.
    /// The ordinary default, Read action, and readiness evidence grant none.
    #[cfg(unix)]
    pub fn with_registered_software_execution(
        mut self,
        host: std::sync::Arc<crate::RegisteredSoftwareExecutionHostV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        if self.registered_software.is_some() {
            return Err(AgentdError::Invalid(
                "registered software host already configured".into(),
            ));
        }
        self.registered_software = Some(host);
        Ok(self)
    }

    #[cfg(unix)]
    pub(crate) fn registered_software_execution(
        &self,
    ) -> Option<std::sync::Arc<crate::RegisteredSoftwareExecutionHostV1>> {
        self.registered_software.clone()
    }

    /// Install an explicit physical continuation using the original canonical
    /// runner and policy recording owner. No request can select this profile.
    pub fn with_intelligence_physical_host(
        mut self,
        host: std::sync::Arc<dyn crate::AgentdIntelligencePhysicalHostV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        let runner = self
            .intelligence_product_runner
            .as_ref()
            .ok_or_else(|| AgentdError::Invalid("physical runner is not configured".into()))?;
        let policy = self.intuition_policy_host.as_ref().ok_or_else(|| {
            AgentdError::Invalid("physical policy owner is not configured".into())
        })?;
        let recording = policy
            .learning_recording_owner()
            .map_err(|e| AgentdError::Invalid(format!("physical recording owner: {e}")))?;
        if self.intelligence_physical_host.is_some()
            || self.intelligence_invocation_provider.is_none()
            || !std::sync::Arc::ptr_eq(runner, host.runner())
            || !std::sync::Arc::ptr_eq(&recording, host.learning())
        {
            return Err(AgentdError::Invalid(
                "physical composition differs from original owners".into(),
            ));
        }
        self.intelligence_physical_host = Some(host);
        Ok(self)
    }

    pub(crate) fn intelligence_physical_host(
        &self,
    ) -> Option<std::sync::Arc<dyn crate::AgentdIntelligencePhysicalHostV1>> {
        self.intelligence_physical_host.clone()
    }

    /// Check an explicitly selected canonical runner/provider pair before
    /// runtime owners, sockets or background tasks are composed. Policy hosts
    /// may also serve independent capabilities; product admission remains at use.
    pub(crate) fn require_intelligence_composition(&self) -> Result<(), AgentdError> {
        match (
            self.intelligence_product_runner.is_some(),
            self.intelligence_invocation_provider.is_some(),
        ) {
            (true, false) => Err(AgentdError::Invalid(
                "agentd.intelligence.startup.invocation_provider_required".to_string(),
            )),
            (false, true) => Err(AgentdError::Invalid(
                "agentd.intelligence.startup.product_runner_required".to_string(),
            )),
            (false, false) | (true, true) => Ok(()),
        }
    }

    /// Opt in to bounded observation of authenticated objective publications.
    /// This attaches no encoder, Replay grant or model use authority.
    pub fn with_objective_input_owner(
        mut self,
        owner: std::sync::Arc<crate::AgentdObjectiveInputOwnerV1>,
    ) -> Result<Self, AgentdError> {
        owner.require_identity(&self.identity)?;
        if self.objective_input_owner.is_some() {
            return Err(AgentdError::Invalid(
                "objective input owner already configured".to_string(),
            ));
        }
        self.objective_input_owner = Some(owner);
        Ok(self)
    }

    pub(crate) fn objective_input_owner(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdObjectiveInputOwnerV1>> {
        self.objective_input_owner.clone()
    }

    /// Capture the actual structured invocation through its original durable
    /// owner. The independently configured Objective owner is mandatory.
    /// This does not restore a legacy provider or grant decision/use authority.
    pub fn with_predecision_input_owner(
        mut self,
        owner: std::sync::Arc<crate::AgentdPredecisionInputOwnerV1>,
    ) -> Result<Self, AgentdError> {
        owner
            .require_identity(&self.identity)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        if self.predecision_input_owner.is_some() {
            return Err(AgentdError::Invalid(
                "predecision input owner already configured".to_string(),
            ));
        }
        if self.objective_input_owner.is_none() {
            return Err(AgentdError::Invalid(
                "predecision requires original objective capture".to_string(),
            ));
        }
        self.predecision_input_owner = Some(owner);
        Ok(self)
    }

    pub(crate) fn predecision_input_owner(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdPredecisionInputOwnerV1>> {
        self.predecision_input_owner.clone()
    }

    /// Attach a bounded descriptive handoff only to the original captured input
    /// and authenticated canonical product path. No task wire can enable it.
    pub fn with_cell_learning_observation_owner(
        mut self,
        owner: std::sync::Arc<crate::AgentdCellLearningObservationOwnerV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        owner.require_identity(&self.identity)?;
        if self.cell_learning_observation_owner.is_some() {
            return Err(AgentdError::Invalid(
                "cell learning observation owner already configured".into(),
            ));
        }
        if self.predecision_input_owner.is_none()
            || self
                .intuition_policy_host
                .as_ref()
                .is_none_or(|host| !host.is_product_ready())
            || self.intelligence_product_runner.is_none()
            || self.intelligence_invocation_provider.is_none()
        {
            return Err(AgentdError::Invalid(
                "cell learning observation requires original capture and canonical product owners"
                    .into(),
            ));
        }
        self.cell_learning_observation_owner = Some(owner);
        Ok(self)
    }

    pub(crate) fn cell_learning_observation_owner(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdCellLearningObservationOwnerV1>> {
        self.cell_learning_observation_owner.clone()
    }

    /// Select the validated host limits before the daemon composes federation.
    /// Request payloads cannot replace this process-owned profile.
    pub fn with_memory_federation_host_profile(
        mut self,
        profile: MemoryFederationHostProfile,
    ) -> Self {
        self.memory_federation_host_profile = profile;
        self
    }

    pub const fn memory_federation_host_profile(&self) -> MemoryFederationHostProfile {
        self.memory_federation_host_profile
    }

    pub fn identity(&self) -> &AgentdIdentity {
        &self.identity
    }

    pub(crate) fn into_parts(self) -> (AgentdIdentity, FleetRegistry, std::sync::Arc<File>) {
        (self.identity, self.registry, self._writer_lock)
    }
}

fn required_utf8(name: &str) -> Result<String, AgentdError> {
    let value = std::env::var_os(name)
        .filter(|value| !value.is_empty())
        .ok_or_else(|| AgentdError::Invalid(format!("{name} is required")))?;
    value
        .into_string()
        .map_err(|_| AgentdError::Invalid(format!("{name} must be UTF-8")))
}

fn required_path(name: &str) -> Result<PathBuf, AgentdError> {
    let value: OsString = std::env::var_os(name)
        .filter(|value| !value.is_empty())
        .ok_or_else(|| AgentdError::Invalid(format!("{name} is required")))?;
    Ok(PathBuf::from(value))
}

fn require_canonical(path: &Path, label: &str) -> Result<(), AgentdError> {
    let canonical = path.canonicalize()?;
    if canonical != path {
        return Err(AgentdError::Invalid(format!(
            "{label} must be canonical and symlink-free: {}",
            path.display()
        )));
    }
    Ok(())
}

fn require_exact_path(actual: &Path, expected: &Path, label: &str) -> Result<(), AgentdError> {
    require_canonical(actual, label)?;
    if actual != expected {
        return Err(AgentdError::Invalid(format!(
            "{label} {} does not match registered path {}",
            actual.display(),
            expected.display()
        )));
    }
    Ok(())
}

#[cfg(test)]
#[path = "config_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "compaction_recovery_runtime_fixture_tests.rs"]
mod compaction_recovery_test_support;

#[cfg(test)]
#[path = "compaction_recovery_runtime_tests.rs"]
mod compaction_recovery_tests;

#[cfg(test)]
#[path = "compaction_mutation_clock_tests.rs"]
mod compaction_mutation_clock_tests;

#[path = "owner_writer_custody.rs"]
mod writer_custody;

#[cfg(target_os = "linux")]
#[path = "config_root_late_writer.rs"]
mod root_writer_handoff;

#[cfg(target_os = "linux")]
#[path = "config_previous_recovery.rs"]
mod previous_recovery;

impl AgentdConfig {
    /// Add a read-only paired verifier to the same required original owner.
    /// This does not modify its sealed catalog, enable legacy intake, or grant
    /// authority to train, dispatch a consumer, or settle a payment.
    #[cfg(target_os = "linux")]
    pub fn with_original_paired_turn_verifier(
        mut self,
    ) -> Result<(Self, crate::AgentdPairedTurnVerifier), AgentdError> {
        let verifier = self
            .notes_thread_tools
            .as_mut()
            .ok_or_else(|| {
                AgentdError::Invalid("original protected owner is not installed".into())
            })?
            .install_paired_verifier()?;
        Ok((self, verifier))
    }

    /// Explicit trusted composition of the already pinned one-use Root channel
    /// and the original required turn/journal owner. No listener or grant route
    /// is installed, and the legacy Python intake remains unavailable.
    #[cfg(target_os = "linux")]
    pub fn with_original_paired_training(
        mut self,
        client: crate::AgentdPairedMaterialClient,
    ) -> Result<(Self, crate::AgentdPairedTraining), AgentdError> {
        let host = self
            .production_writer_host()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
        if host.has_registered_destination(crate::paired_preparation::DESTINATION) {
            return Err(AgentdError::Invalid(
                "fixed paired read cannot attach to an effect dispatcher".into(),
            ));
        }
        let handle = self
            .notes_thread_tools
            .as_mut()
            .ok_or_else(|| {
                AgentdError::Invalid("original protected owner is not installed".into())
            })?
            .install_paired_training(client)?;
        Ok((self, handle))
    }

    /// Compose one fixed purpose on the original Notes owner and move the
    /// resulting material ownership to the explicitly retained native caller.
    #[cfg(target_os = "linux")]
    pub(crate) fn with_original_paired_training_consumer(
        self,
        plan: crate::PairedTrainingPlanV1,
        client: crate::AgentdPairedMaterialClient,
    ) -> Result<
        (
            Self,
            tokio::sync::oneshot::Receiver<
                crate::paired_preparation::training::consumer::OriginalPairedTrainingDelivery,
            >,
        ),
        AgentdError,
    > {
        if self.paired_training_consumer.is_some() {
            return Err(AgentdError::Invalid(
                "original paired consumer already installed".into(),
            ));
        }
        plan.validate()?;
        let (configured, preparation) =
            self.with_original_paired_preparation(plan.preparation.clone())?;
        let (mut configured, training) = configured.with_original_paired_training(client)?;
        let (consumer, delivery) = configured
            .notes_thread_tools
            .as_mut()
            .ok_or_else(|| AgentdError::Invalid("original paired Notes owner absent".into()))?
            .install_paired_training_consumer(plan, training)?;
        // Training already retained the same original journal. Closing the
        // unused public preparation handle creates no preparation request.
        drop(preparation);
        configured.paired_training_consumer = Some(consumer);
        Ok((configured, delivery))
    }

    /// Install preparation on the already attached original turn/writer owner.
    /// Frozen metadata is not material custody or a Root permission. This stage
    /// must have no material dispatcher, and never enables the Python intake.
    #[cfg(target_os = "linux")]
    pub fn with_original_paired_preparation(
        mut self,
        registration: crate::PairedPreparationRegistration,
    ) -> Result<(Self, crate::AgentdPairedPreparation), AgentdError> {
        let host = self
            .production_writer_host()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
        if host.has_registered_destination(crate::paired_preparation::DESTINATION) {
            return Err(AgentdError::Invalid(
                "paired preparation cannot attach to an effect destination".into(),
            ));
        }
        let preparation = self
            .notes_thread_tools
            .as_mut()
            .ok_or_else(|| {
                AgentdError::Invalid("original protected owner is not installed".into())
            })?
            .install_paired_preparation(registration)?;
        Ok((self, preparation))
    }
}

#[cfg(test)]
#[path = "intelligence_startup_tests.rs"]
mod intelligence_startup_tests;
