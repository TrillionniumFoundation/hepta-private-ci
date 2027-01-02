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

#[path = "config_circuit_task.rs"]
mod circuit_task;
#[path = "config_desktop.rs"]
mod desktop;

#[path = "config_episodic.rs"]
mod episodic;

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

#[cfg(target_os = "linux")]
#[path = "config_q24_circuit_task.rs"]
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

#[cfg(target_os = "linux")]
#[path = "config_root_late_writer.rs"]
mod root_late_writer;

#[cfg(target_os = "linux")]
#[path = "config_root_handoff.rs"]
mod root_handoff;
#[cfg(target_os = "linux")]
pub use root_handoff::PreparedRootAgentdConfig;
#[cfg(target_os = "linux")]
pub use root_handoff::drop_root_native_owner_credentials;

#[path = "config_selected_dataset.rs"]
mod selected_dataset;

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

fn cognitive_retrieval_mode_from_process_environment() -> Result<CognitiveRetrievalMode, AgentdError>
{
    parse_cognitive_retrieval_mode(std::env::var_os(HEPTA_COGNITIVE_RETRIEVAL_MODE_ENV))
}

enum WriterSource {
    OrdinaryPath,
    #[cfg(target_os = "linux")]
    RootDescriptor(File),
}

#[path = "config_sockets.rs"]
mod sockets;
pub(crate) use sockets::AgentdSocketInputs;

pub struct AgentdConfig {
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
    notes_objective: Option<crate::AgentdNotesObjectiveConfig>,
    desktop_objective: Option<crate::AgentdDesktopObjectiveConfig>,
    objective_input_owner: Option<std::sync::Arc<crate::AgentdObjectiveInputOwnerV1>>,
    objective_memory_input_host: Option<codex_extension_api::ObjectiveMemoryInputHostV1>,
    objective_turn_owner: Option<std::sync::Arc<codex_app_server::AppServerObjectiveTurnOwnerV1>>,
    objective_memory_turn_route: Option<std::sync::Arc<crate::AgentdObjectiveMemoryTurnRouteV1>>,
    authbus_checkpoint_file: Option<PathBuf>,
    cognitive_ranker: Option<std::sync::Arc<crate::PinnedCognitiveRanker>>,
    production_operations: Option<crate::AgentdProductionOperationRuntimeConfig>,
    compaction_recovery_runtime: Option<crate::AgentdCompactionRecoveryRuntimeConfigV1>,
    #[cfg(target_os = "linux")]
    notes_ui: Option<crate::AgentdNotesUiRuntime>,
    #[cfg(target_os = "linux")]
    notes_thread_tools: Option<crate::AgentdNotesThreadToolRuntime>,
    #[cfg(target_os = "linux")]
    desktop_thread_tools: Option<crate::AgentdDesktopThreadToolRuntime>,
    production_writer_host: Option<std::sync::Arc<crate::AgentdProductionWriterHost>>,
    native_memory_cell: Option<std::sync::Arc<crate::AgentdNativeMemoryCell>>,
    native_memory_registration: Option<std::sync::Arc<crate::AgentdNativeMemoryRegistrationV1>>,
    #[cfg(target_os = "linux")]
    native_memory_process_host:
        Option<std::sync::Arc<crate::native_memory_host_bootstrap::NativeMemoryProcessHost>>,
    cognitive_retrieval_mode: CognitiveRetrievalMode,
    memory_federation_host_profile: MemoryFederationHostProfile,
    cognitive_retrieval_context: Option<std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
    cognitive_retrieval_learning: Option<std::sync::Arc<crate::CognitiveRetrievalLearningSink>>,
    plasticity_bootstrap: Option<crate::PlasticityRuntimeBootstrapV1>,
    shared_terminal_bootstrap: Option<crate::SharedTerminalRuntimeBootstrapV1>,
    shared_terminal_process_bootstrap: Option<crate::SharedTerminalProcessBootstrapV1>,
    cell_evidence_bootstrap: Option<crate::AgentdCellEvidenceBootstrapV1>,
    circuit_task_bootstrap: Option<crate::CircuitTaskRuntimeBootstrapV1>,
    circuit_task_invocation:
        Option<std::sync::Arc<dyn crate::AgentdCircuitTaskInvocationProviderV1>>,
    intuition_policy_host: Option<std::sync::Arc<crate::AgentdIntuitionPolicyHostV1>>,
    intelligence_product_runner: Option<std::sync::Arc<crate::AgentdIntelligenceProductRunnerV1>>,
    intelligence_invocation_provider:
        Option<std::sync::Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>>,
    episodic_snapshot_import: Option<std::sync::Arc<crate::episodic_import::EpisodicImportIngress>>,
    learning_iteration_bootstrap: Option<crate::LearningIterationRuntimeBootstrapV1>,
    #[cfg(target_os = "linux")]
    root_learning_inputs: Option<crate::AgentdRootLearningInputsV1>,
    #[cfg(target_os = "linux")]
    resident_learning_delivery: Option<crate::AgentdRootResidentDeliveryV3>,
    terminal_learning_bootstrap: Option<crate::TerminalLearningRuntimeBootstrapV1>,
    neuron_generation_bootstrap: Option<crate::NeuronGenerationRuntimeBootstrapV2>,
    #[cfg(target_os = "linux")]
    original_q24_outcome_control:
        Option<std::sync::Arc<crate::OriginalCellQ24TaskLedgerProducerV1>>,
    #[cfg(target_os = "linux")]
    original_q24_completed_history: Option<
        std::sync::Arc<crate::root_completed_learning_history::OriginalCompletedLearningHistoryV1>,
    >,
    #[cfg(target_os = "linux")]
    original_source_close: Option<crate::circuit_task::OriginalCircuitSourceCloseV1>,
    #[cfg(target_os = "linux")]
    original_source_capture:
        Option<crate::production_launcher::source_capture::OriginalSourceCaptureRequestV1>,
    #[cfg(target_os = "linux")]
    original_run_start_retention:
        Option<crate::production_launcher::run_start_retention::OriginalInitialRunStartRetainerV1>,
    // Retire the configured facades before this reference to the original lock file.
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
        .map(|config| config.with_cognitive_retrieval_mode(cognitive_retrieval_mode))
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
            WriterSource::OrdinaryPath => OpenOptions::new()
                .create(true)
                .truncate(false)
                .read(true)
                .write(true)
                .open(record.layout.writer_lock())?,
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
            _writer_lock: std::sync::Arc::new(writer_lock),
            sockets: AgentdSocketInputs::Bind,
            authbus_trust_file: None,
            dev_memory_owner_file: None,
            evidence_trust_file: None,
            automation_effect_host_file: None,
            evidence_recovery_frontier_file: None,
            evidence_recovery_frontier_trust_file: None,
            objective_profile_file: None,
            notes_objective: None,
            desktop_objective: None,
            objective_input_owner: None,
            objective_memory_input_host: None,
            objective_turn_owner: None,
            objective_memory_turn_route: None,
            authbus_checkpoint_file: None,
            cognitive_ranker: None,
            production_operations: None,
            compaction_recovery_runtime: None,
            #[cfg(target_os = "linux")]
            notes_ui: None,
            #[cfg(target_os = "linux")]
            notes_thread_tools: None,
            #[cfg(target_os = "linux")]
            desktop_thread_tools: None,
            production_writer_host: None,
            native_memory_cell: None,
            native_memory_registration: None,
            #[cfg(target_os = "linux")]
            native_memory_process_host: None,
            cognitive_retrieval_mode: CognitiveRetrievalMode::Compatibility,
            memory_federation_host_profile: MemoryFederationHostProfile::default(),
            cognitive_retrieval_context: None,
            cognitive_retrieval_learning: None,
            plasticity_bootstrap: None,
            shared_terminal_bootstrap: None,
            shared_terminal_process_bootstrap: None,
            cell_evidence_bootstrap: None,
            circuit_task_bootstrap: None,
            circuit_task_invocation: None,
            episodic_snapshot_import: None,
            learning_iteration_bootstrap: None,
            #[cfg(target_os = "linux")]
            root_learning_inputs: None,
            #[cfg(target_os = "linux")]
            resident_learning_delivery: None,
            terminal_learning_bootstrap: None,
            neuron_generation_bootstrap: None,
            #[cfg(target_os = "linux")]
            original_q24_outcome_control: None,
            #[cfg(target_os = "linux")]
            original_q24_completed_history: None,
            #[cfg(target_os = "linux")]
            original_source_close: None,
            #[cfg(target_os = "linux")]
            original_source_capture: None,
            #[cfg(target_os = "linux")]
            original_run_start_retention: None,
            intuition_policy_host: None,
            intelligence_product_runner: None,
            intelligence_invocation_provider: None,
        })
    }

    /// Explicit development operator descriptor. This never grants ordinary
    /// AppServer mutation authority or derives authority from a turn-start grant.
    pub fn with_dev_memory_owner_file(mut self, path: PathBuf) -> Self {
        self.dev_memory_owner_file = Some(path);
        self
    }

    pub(crate) fn dev_memory_owner_file(&self) -> Option<&Path> {
        self.dev_memory_owner_file.as_deref()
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

    /// Required ordinary startup authority: a signed V4 recovery frontier and
    /// signer trust retained outside the Agent home/run/workspace/fleet rollback
    /// domains. Both files must independently approve the existing store image.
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

    /// Load an independently selected model for this already-admitted Fleet
    /// incarnation. The original owner lock remains held by this configuration;
    /// neither the caller nor the model supplies a host identity or generation.
    /// Model generation remains bound to the signed selection and payload.
    ///
    /// This does not advance Fleet, select a model, grant a writer, or attach the
    /// result. Call `with_cognitive_ranker` on this configuration to attach it.
    /// Selection expiry and registry currentness are checked again on each use.
    #[allow(clippy::too_many_arguments)]
    pub fn load_evaluated_cognitive_ranker(
        &self,
        snapshot: File,
        payload: File,
        selected: codex_hepta_learning_artifacts::PinnedCandidateSpec,
        model_pin: codex_hepta_bellman_operator::TabularPayloadPinV1,
        current: std::sync::Arc<dyn crate::CurrentCognitiveRegistry>,
        selection: codex_hepta_intelligence_eval::VerifiedSelfEvolutionSelectionV1,
        selection_trust: std::sync::Arc<dyn crate::CurrentCognitiveSelectionTrust>,
    ) -> Result<std::sync::Arc<crate::PinnedCognitiveRanker>, AgentdError> {
        if self.cognitive_ranker.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive ranker already configured".to_string(),
            ));
        }
        self.require_current_ranker_host()?;
        let ranker = crate::PinnedCognitiveRanker::load_evaluated_for_config(
            self,
            snapshot,
            payload,
            selected,
            model_pin,
            current,
            selection,
            selection_trust,
        )
        .map_err(AgentdError::Invalid)?;
        // Holding the writer lock prevents a second Agentd owner, but does not
        // freeze the Fleet lifecycle. Re-read after the actual artifact load.
        self.require_current_ranker_host()?;
        Ok(std::sync::Arc::new(ranker))
    }

    fn require_current_ranker_host(&self) -> Result<(), AgentdError> {
        let record = self.registry.load_agent(&self.identity.agent_id)?;
        if record.lifecycle.lifecycle != AgentLifecycle::Starting
            || record.lifecycle.generation != self.identity.spawn_generation
            || record.manifest.agent_id != self.identity.agent_id
            || record.layout != self.identity.layout
            || record.manifest.workspace.as_path() != self.identity.workspace.as_path()
            || record.manifest.resources != self.identity.resources
        {
            return Err(AgentdError::GenerationFenced(
                "evaluated ranker host no longer matches its admitted Starting incarnation"
                    .to_string(),
            ));
        }
        Ok(())
    }

    /// Install the exact independently evaluated tabular candidate for this launch.
    pub fn with_evaluated_cognitive_bootstrap(
        self,
        input: crate::EvaluatedCognitiveBootstrapV1,
    ) -> Result<Self, AgentdError> {
        self.require_current_ranker_host()?;
        let ranker = crate::cognitive_bootstrap::load_evaluated_cognitive_bootstrap_v1(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            input,
        )
        .map_err(AgentdError::Invalid)?;
        self.require_current_ranker_host()?;
        self.with_cognitive_ranker(ranker)
    }

    /// Install the exact independently evaluated neural candidate and original inference port.
    pub fn with_evaluated_neural_cognitive_bootstrap(
        self,
        input: crate::EvaluatedNeuralCognitiveBootstrapV1,
    ) -> Result<Self, AgentdError> {
        self.require_current_ranker_host()?;
        let ranker = crate::cognitive_bootstrap::load_evaluated_neural_cognitive_bootstrap_v1(
            self.identity.agent_id.clone(),
            self.identity.spawn_generation,
            input,
        )
        .map_err(AgentdError::Invalid)?;
        self.require_current_ranker_host()?;
        self.with_cognitive_ranker(ranker)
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

    pub(crate) fn cognitive_ranker(&self) -> Option<std::sync::Arc<crate::PinnedCognitiveRanker>> {
        self.cognitive_ranker.clone()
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
            .verify(&operations.authority, &self.identity.agent_id)
            .map_err(AgentdError::GenerationFenced)?;
        // No fallible operation follows either assignment. The caller has
        // revalidated this same original owner before this exclusive commit.
        operations.verifier = self.retain_production_verifier(operations.verifier);
        self.production_writer_host = Some(host);
        self.production_operations = Some(operations);
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub fn with_original_notes_previous_recovery(
        mut self,
        launch: crate::AgentdNotesPreviousRecoveryLaunch,
    ) -> Result<Self, AgentdError> {
        self.production_operations
            .as_mut()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?
            .select_previous_notes_process(launch)?;
        Ok(self)
    }

    #[cfg(target_os = "linux")]
    pub fn with_original_calculator_previous_recovery(
        mut self,
        current: &codex_hepta_memory::CalculatorTargetIdentity,
        launch: crate::AgentdCalculatorPreviousRecoveryLaunch,
    ) -> Result<Self, AgentdError> {
        self.production_operations
            .as_mut()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?
            .select_previous_calculator_process(current, launch)?;
        Ok(self)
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
                "production cognitive host spawn generation {} does not match Agentd spawn generation {}",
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
        self
    }

    pub(crate) fn cognitive_retrieval_mode(&self) -> CognitiveRetrievalMode {
        self.cognitive_retrieval_mode
    }

    /// Attach an authenticated external-generation/engram currentness source.
    /// The ordinary CLI never manufactures one. Once attached, any currentness
    /// failure closes HNMF retrieval instead of falling back to an older view.
    pub fn with_cognitive_retrieval_context(
        mut self,
        current: std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>,
    ) -> Result<Self, AgentdError> {
        if self.cognitive_retrieval_context.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive retrieval context already configured".to_string(),
            ));
        }
        if let Some(authority) = current.production_authority()
            && !self
                .production_writer_host
                .as_ref()
                .is_some_and(|attached| std::sync::Arc::ptr_eq(attached, &authority))
        {
            return Err(AgentdError::Invalid(
                "retrieval authority must reuse the attached production owner".to_string(),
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

    /// Attach an explicit async composition of the supplied authenticated
    /// external provider and an already-open Compact host. The old synchronous
    /// configuration method and the ordinary CLI remain unchanged.
    pub async fn with_compact_cognitive_retrieval_context(
        mut self,
        external: std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>,
        compact: std::sync::Arc<
            crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1,
        >,
    ) -> Result<Self, AgentdError> {
        if self.cognitive_retrieval_context.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive retrieval context already configured".to_string(),
            ));
        }
        if let Some(authority) = external.production_authority()
            && !self
                .production_writer_host
                .as_ref()
                .is_some_and(|attached| std::sync::Arc::ptr_eq(attached, &authority))
        {
            return Err(AgentdError::Invalid(
                "retrieval authority must reuse the attached production owner".to_string(),
            ));
        }
        let current = crate::OwnerCompactRetrievalContext::new(
            external,
            compact,
            &self.identity.agent_id,
            self.identity.spawn_generation,
        )
        .await?;
        self.cognitive_retrieval_context = Some(std::sync::Arc::new(current));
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
        if self.cognitive_retrieval_learning.is_some()
            || self.shared_terminal_process_bootstrap.is_some()
        {
            return Err(AgentdError::Invalid(
                "cognitive retrieval learning conflicts with an existing learning composition"
                    .into(),
            ));
        }
        self.cognitive_retrieval_learning = Some(sink);
        Ok(self)
    }

    /// Opt in to retrieval assignments on the already configured process
    /// owner's sole learning writer. Configure the current retrieval context
    /// and process bootstrap first; this never accepts an independent sink.
    pub fn with_shared_terminal_retrieval_learning(mut self) -> Result<Self, AgentdError> {
        if self.cognitive_retrieval_context.is_none() {
            return Err(AgentdError::Invalid(
                "retrieval learning requires a configured current retrieval context".into(),
            ));
        }
        if self.cognitive_retrieval_learning.is_some() {
            return Err(AgentdError::Invalid(
                "cognitive retrieval learning already configured".into(),
            ));
        }
        let bootstrap = self
            .shared_terminal_process_bootstrap
            .as_ref()
            .ok_or_else(|| {
                AgentdError::Invalid(
                    "configure the shared process owner before retrieval learning".into(),
                )
            })?;
        self.cognitive_retrieval_learning = Some(bootstrap.retrieval_learning_for(&self.identity)?);
        Ok(self)
    }

    pub(crate) fn cognitive_retrieval_learning(
        &self,
    ) -> Option<std::sync::Arc<crate::CognitiveRetrievalLearningSink>> {
        self.cognitive_retrieval_learning.clone()
    }

    /// Attach one explicitly constructed governed plasticity bootstrap envelope.
    /// Agentd itself consumes the envelope, creates the bounded channel, retains
    /// the sole mutable owner and stores the producer handle in daemon state.
    /// There is no ambient/default plasticity writer.
    pub fn with_plasticity_runtime_bootstrap(
        mut self,
        bootstrap: crate::PlasticityRuntimeBootstrapV1,
    ) -> Result<Self, AgentdError> {
        if self.shared_terminal_process_bootstrap.is_some()
            || self
                .shared_terminal_bootstrap
                .as_ref()
                .is_some_and(crate::SharedTerminalRuntimeBootstrapV1::has_parameter_plasticity)
        {
            return Err(AgentdError::Invalid(
                "shared parameter owner and legacy plasticity owner are mutually exclusive".into(),
            ));
        }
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
        bootstrap.require_identity(&self.identity)?;
        let host = self.intuition_policy_host.as_ref().ok_or_else(|| {
            AgentdError::Invalid(
                "configure the product intuition owner before shared terminal learning".into(),
            )
        })?;
        bootstrap.require_policy_host(host)?;
        if bootstrap.has_parameter_plasticity() && self.plasticity_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "shared parameter owner and legacy plasticity owner are mutually exclusive".into(),
            ));
        }
        if self.shared_terminal_bootstrap.is_some()
            || self.shared_terminal_process_bootstrap.is_some()
        {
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

    /// Select one recovered process owner. Runtime supplies its already opened
    /// local Memory; standalone plasticity/retrieval learning remain separate profiles.
    pub fn with_shared_terminal_process_bootstrap(
        mut self,
        bootstrap: crate::SharedTerminalProcessBootstrapV1,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        bootstrap.require_identity(&self.identity)?;
        if self.shared_terminal_process_bootstrap.is_some()
            || self.shared_terminal_bootstrap.is_some()
            || self.intuition_policy_host.is_some()
            || self.plasticity_bootstrap.is_some()
            || self.cognitive_retrieval_learning.is_some()
        {
            return Err(AgentdError::Invalid(
                "shared process owner conflicts with an existing learning composition".into(),
            ));
        }
        self.intuition_policy_host = Some(std::sync::Arc::clone(&bootstrap.host));
        self.shared_terminal_process_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_shared_terminal_process_bootstrap(
        &mut self,
    ) -> Option<crate::SharedTerminalProcessBootstrapV1> {
        self.shared_terminal_process_bootstrap.take()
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

    /// Attach the authenticated current intuition-policy product caller.
    /// The caller is pinned to this exact Agentd identity/generation and owns
    /// no model, scorer, RNG or learning facts itself.
    pub fn with_intuition_policy_host(
        mut self,
        host: std::sync::Arc<crate::AgentdIntuitionPolicyHostV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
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

    /// One frozen literal Notes profile; no general AI executor.
    pub fn with_notes_objective(
        mut self,
        config: crate::AgentdNotesObjectiveConfig,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        config.validate()?;
        if self.notes_objective.is_some()
            || self.desktop_objective.is_some()
            || self.neuron_generation_bootstrap.is_some()
        {
            return Err(AgentdError::Invalid(
                "Notes Objective adapter already configured".into(),
            ));
        }
        self.notes_objective = Some(config);
        Ok(self)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn require_finite_notes_profile(&self) -> Result<(), AgentdError> {
        self.require_no_circuit_task_profile()?;
        if self.production_writer_host.is_none()
            || self.notes_objective.is_none()
            || self.desktop_objective.is_some()
            || self.authbus_trust_file.is_none()
            || self.authbus_checkpoint_file.is_none()
            || self.objective_profile_file.is_none()
            || self.production_operations.is_some()
            || self.dev_memory_owner_file.is_some()
            || self.evidence_trust_file.is_some()
            || self.evidence_recovery_frontier_file.is_none()
            || self.evidence_recovery_frontier_trust_file.is_none()
            || self.automation_effect_host_file.is_some()
            || self.objective_input_owner.is_some()
            || self.objective_memory_input_host.is_some()
            || self.objective_turn_owner.is_some()
            || self.objective_memory_turn_route.is_some()
            || self.cognitive_ranker.is_some()
            || self.native_memory_cell.is_some()
            || self.native_memory_registration.is_some()
            || self.native_memory_process_host.is_some()
            || self.compaction_recovery_runtime.is_some()
            || self.cognitive_retrieval_mode != CognitiveRetrievalMode::Compatibility
            || self.cognitive_retrieval_context.is_some()
            || self.cognitive_retrieval_learning.is_some()
            || self.plasticity_bootstrap.is_some()
            || self.shared_terminal_bootstrap.is_some()
            || self.shared_terminal_process_bootstrap.is_some()
            || self.cell_evidence_bootstrap.is_some()
            || self.episodic_snapshot_import.is_some()
            || self.learning_iteration_bootstrap.is_some()
            || self.resident_learning_delivery.is_some()
            || self.terminal_learning_bootstrap.is_some()
            || self.neuron_generation_bootstrap.is_some()
            || self.intuition_policy_host.is_some()
            || self.intelligence_product_runner.is_some()
            || self.intelligence_invocation_provider.is_some()
        {
            return Err(AgentdError::Invalid(
                "finite Notes profile requires its original writer, Notes, AuthBus and admission owners without another execution plane".into(),
            ));
        }
        Ok(())
    }

    pub(crate) fn notes_objective(&self) -> Option<crate::AgentdNotesObjectiveConfig> {
        self.notes_objective.clone()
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

    /// Attach the original runtime's weak Objective Memory route. The owning
    /// front end must stage an actual thread/turn scope before Core starts it;
    /// no source, tokenizer, admission or provider permission is inferred.
    pub fn with_objective_memory_input_host(
        mut self,
        host: codex_extension_api::ObjectiveMemoryInputHostV1,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        host.require_available().map_err(|error| {
            AgentdError::Invalid(format!("{}: {}", error.reason_code(), error.detail(),))
        })?;
        if self.objective_memory_input_host.is_some() {
            return Err(AgentdError::Invalid(
                "Objective Memory input host already configured".to_string(),
            ));
        }
        self.objective_memory_input_host = Some(host);
        Ok(self)
    }

    pub(crate) fn objective_memory_input_host(
        &self,
    ) -> Option<codex_extension_api::ObjectiveMemoryInputHostV1> {
        self.objective_memory_input_host.clone()
    }

    /// Attach an embedding-owned route to this Agent's actual App Server.
    /// Resolving a target still requires an explicit existing thread and the
    /// original canonical Objective admission; no target or permission is made.
    pub fn with_objective_turn_owner(
        mut self,
        owner: std::sync::Arc<codex_app_server::AppServerObjectiveTurnOwnerV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        let memory = owner.memory_input_host();
        memory.require_available().map_err(|error| {
            AgentdError::Invalid(format!("{}: {}", error.reason_code(), error.detail(),))
        })?;
        if self.objective_memory_input_host.as_ref() != Some(&memory) {
            return Err(AgentdError::Invalid(
                "Objective turn route requires the same original Memory input host".to_string(),
            ));
        }
        if self.objective_turn_owner.is_some() {
            return Err(AgentdError::Invalid(
                "Objective turn route already configured".to_string(),
            ));
        }
        self.objective_turn_owner = Some(owner);
        Ok(self)
    }

    pub(crate) fn objective_turn_owner(
        &self,
    ) -> Option<std::sync::Arc<codex_app_server::AppServerObjectiveTurnOwnerV1>> {
        self.objective_turn_owner.clone()
    }

    /// Opt in to the first-publication canonical Memory caller with explicit
    /// shared tokenizer, content-admission and value owners. This selects no
    /// target thread or user text and creates no provider permission.
    pub fn with_objective_memory_turn_route(
        mut self,
        route: std::sync::Arc<crate::AgentdObjectiveMemoryTurnRouteV1>,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        let owner = self.objective_turn_owner.as_ref().ok_or_else(|| {
            AgentdError::Invalid(
                "canonical Memory turn requires its actual App Server route".to_owned(),
            )
        })?;
        route.require_host(owner)?;
        if self.objective_memory_turn_route.is_some() {
            return Err(AgentdError::Invalid(
                "canonical Memory turn route already configured".to_owned(),
            ));
        }
        self.objective_memory_turn_route = Some(route);
        Ok(self)
    }

    pub(crate) fn objective_memory_turn_route(
        &self,
    ) -> Option<std::sync::Arc<crate::AgentdObjectiveMemoryTurnRouteV1>> {
        self.objective_memory_turn_route.clone()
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
#[path = "shared_terminal_process_bootstrap_tests.rs"]
mod shared_terminal_process_tests;

#[path = "owner_writer_custody.rs"]
mod writer_custody;

impl AgentdConfig {
    /// Install the actual Session UI beside the same original protected writer.
    /// `run` supervises it as a required task; a Session exit drains this host.
    #[cfg(target_os = "linux")]
    pub fn with_original_notes_ui(
        mut self,
        runtime: crate::AgentdNotesUiRuntime,
    ) -> Result<Self, AgentdError> {
        if self.notes_ui.is_some()
            || self.notes_thread_tools.is_some()
            || self.desktop_thread_tools.is_some()
        {
            return Err(AgentdError::Invalid(
                "original Notes UI already configured".into(),
            ));
        }
        runtime.validate_for(&self)?;
        self.notes_ui = Some(runtime);
        Ok(self)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn take_original_notes_ui(&mut self) -> Option<crate::AgentdNotesUiRuntime> {
        self.notes_ui.take()
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn install_original_notes_thread_tools(
        mut self,
        runtime: crate::AgentdNotesThreadToolRuntime,
    ) -> Result<Self, AgentdError> {
        if self.notes_ui.is_some()
            || self.notes_thread_tools.is_some()
            || self.desktop_thread_tools.is_some()
        {
            return Err(AgentdError::Invalid(
                "original Notes operation mode already selected".into(),
            ));
        }
        runtime.validate_for(&self)?;
        self.notes_thread_tools = Some(runtime);
        Ok(self)
    }

    /// Hold the actual Session for the required original-thread worker. The
    /// original inherited pidfd and birth validation must precede installation.
    #[cfg(target_os = "linux")]
    pub fn with_original_notes_thread_session(
        mut self,
        session: crate::AgentdNotesSessionLifetime,
    ) -> Result<Self, AgentdError> {
        let runtime = self.notes_thread_tools.as_mut().ok_or_else(|| {
            AgentdError::Invalid("original Notes thread mode is not installed".into())
        })?;
        runtime.install_session(session)?;
        Ok(self)
    }

    /// Retain only the mandatory original Start receipt bound to the installed
    /// model tool profile. It is reverified on the final actual connection.
    #[cfg(target_os = "linux")]
    pub fn with_original_notes_thread_seed(
        mut self,
        seed: crate::NotesThreadSeedReceipt,
    ) -> Result<Self, AgentdError> {
        self.notes_thread_tools
            .as_mut()
            .ok_or_else(|| {
                AgentdError::Invalid("original Notes tool runtime is not installed".into())
            })?
            .install_seed(seed)?;
        Ok(self)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn take_original_notes_thread_tools(
        &mut self,
    ) -> Option<crate::AgentdNotesThreadToolRuntime> {
        self.notes_thread_tools.take()
    }

    /// Resolve only on the already recovered original writer. Latest requires
    /// the installed original-thread seed/session and complete protected cut;
    /// the existing helper still receives one exact old operation only.
    #[cfg(target_os = "linux")]
    pub async fn with_original_notes_previous_recovery_request(
        self,
        request: crate::AgentdNotesPreviousRecoveryRequest,
    ) -> Result<Self, AgentdError> {
        let operation_id = match &request.selector {
            crate::AgentdNotesRecoverySelector::ExactOperation { operation_id } => {
                operation_id.clone()
            }
            crate::AgentdNotesRecoverySelector::LatestRecordedOriginalNotes => {
                self.notes_thread_tools
                    .as_ref()
                    .ok_or_else(|| {
                        AgentdError::Invalid(
                            "latest recorded recovery requires original thread mode".into(),
                        )
                    })?
                    .latest_recovery_operation(&request.previous_target)
                    .await?
            }
        };
        self.with_original_notes_previous_recovery(request.resolved(operation_id))
    }
}

#[cfg(test)]
#[path = "compaction_recovery_runtime_fixture_tests.rs"]
mod compaction_recovery_test_support;

#[cfg(test)]
#[path = "compaction_recovery_runtime_tests.rs"]
mod compaction_recovery_tests;

#[cfg(test)]
#[path = "compaction_mutation_clock_tests.rs"]
mod compaction_mutation_clock_tests;

impl AgentdConfig {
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

    pub fn with_terminal_learning_bootstrap(
        mut self,
        bootstrap: crate::TerminalLearningRuntimeBootstrapV1,
    ) -> Result<Self, AgentdError> {
        bootstrap.require_identity(&self.identity)?;
        if self.terminal_learning_bootstrap.is_some() {
            return Err(AgentdError::Invalid(
                "terminal learning owner already configured".into(),
            ));
        }
        self.terminal_learning_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub(crate) fn take_terminal_learning_bootstrap(
        &mut self,
    ) -> Option<crate::TerminalLearningRuntimeBootstrapV1> {
        self.terminal_learning_bootstrap.take()
    }

    pub fn with_neuron_generation_bootstrap(
        mut self,
        bootstrap: crate::NeuronGenerationRuntimeBootstrapV2,
    ) -> Result<Self, AgentdError> {
        bootstrap.require_identity(&self.identity)?;
        self.require_neuron_generation_profile()?;
        self.neuron_generation_bootstrap = Some(bootstrap);
        Ok(self)
    }

    pub fn require_neuron_generation_profile(&self) -> Result<(), AgentdError> {
        if self.neuron_generation_bootstrap.is_some()
            || self.notes_objective.is_some()
            || self.desktop_objective.is_some()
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
}
