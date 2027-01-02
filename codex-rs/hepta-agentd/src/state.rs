use std::sync::Arc;
use std::sync::Mutex;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_app_server::AppServerDrainHandle;
use codex_hepta_agent_protocol::DrainSnapshot;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_automation::AutomationStore;
use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::FleetRegistryError;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AgentRunCoordinator;
use crate::AgentRunError;
use crate::AgentdError;
use crate::AgentdEventKind;
use crate::AgentdIdentity;
use crate::EventBuffer;
use crate::RunReceipt;
use crate::RuntimeComposition;

#[path = "state_cognitive_owner.rs"]
mod cognitive_owner;

#[path = "notes_objective_state.rs"]
mod notes_objective;
pub use notes_objective::AgentdNotesObjectiveConfig;

#[path = "desktop_objective_state.rs"]
mod desktop_objective;
pub use desktop_objective::AgentdDesktopObjectiveConfig;

#[path = "notes_organ_state.rs"]
mod notes_organ;

#[path = "state_circuit_task.rs"]
mod circuit_task;
#[path = "state_control.rs"]
mod control;
#[path = "state_current_objective.rs"]
mod current_objective;
#[path = "state_generation_read.rs"]
mod generation_read;
#[path = "state_intelligence_observability.rs"]
mod intelligence_observability;
pub(crate) use current_objective::CurrentObjectiveReadV1;

#[path = "state_provider_output_facts.rs"]
mod provider_output_facts;
pub use provider_output_facts::CanonicalProviderOutputFactsV1;
#[path = "state_provider_output.rs"]
mod provider_output;
pub(crate) use provider_output::CurrentCanonicalProviderOutputV1;
pub(crate) use provider_output::RecoveredCanonicalProviderOutputV1;

#[path = "objective_initial_memory.rs"]
mod initial_memory;
#[path = "state_memory_request.rs"]
mod memory_request;
#[path = "state_objective_candidates.rs"]
mod objective_candidates;
pub use initial_memory::AgentdCanonicalMemoryPolicyConfigurationV1;
pub use initial_memory::AgentdCanonicalMemoryPolicyObservationV1;
pub use initial_memory::AgentdCanonicalMemoryPolicyV1;
pub use initial_memory::AgentdCompiledMemoryContextV1;
pub use initial_memory::AgentdInitialMemorySourceV1;
pub use initial_memory::AgentdMemoryClassificationBindingV1;
pub use initial_memory::AgentdMemoryClassificationObservationV1;
pub use initial_memory::AgentdMemoryClassificationOwnerV1;
pub use initial_memory::AgentdMemoryClassificationRecordV1;
pub use initial_memory::AgentdMemoryClassificationV1;
pub use initial_memory::AgentdMemoryContextAdmissionV1;
pub use initial_memory::AgentdMemoryContextRevalidationV1;
pub use initial_memory::AgentdMemoryContextValuesV1;
pub use initial_memory::AgentdMemoryPhysicalAdaptersV1;
pub use initial_memory::AgentdMemoryPhysicalEvidenceV1;
pub use initial_memory::AgentdMemoryPhysicalInputV1;
pub use initial_memory::AgentdMemoryPhysicalMaterialsV1;
pub use initial_memory::AgentdMemoryPhysicalReadV1;
pub use initial_memory::AgentdMemoryPhysicalScopeV1;
pub use initial_memory::AgentdMemoryRankPredictionsV1;
pub use initial_memory::AgentdOwnedMemoryCandidatesV1;
pub use initial_memory::AgentdSerializedMemoryContextV1;
pub use initial_memory::issue_memory_classification_record_v1;
#[path = "objective_memory_dispatch.rs"]
mod memory_dispatch;
#[path = "state_objective_recovery.rs"]
mod objective_recovery;
#[path = "state_objective_submit.rs"]
mod objective_submit;
pub use memory_dispatch::AgentdCanonicalGenerationMemoryTurnConfigurationV1;
pub use memory_dispatch::AgentdObjectiveMemoryTurnInputV1;
pub use memory_dispatch::AgentdObjectiveMemoryTurnRouteV1;
pub(crate) use memory_dispatch::MemoryTurnAdmission;

use cognitive_owner::AttachedCognitive;

/// Borrow either existing authenticated publication view without inventing owner sources.
/// Both variants enter the same bounded preparation and current-authority admission.
#[derive(Clone, Copy)]
pub(crate) enum CanonicalPublishedInputV1<'view, 'facts> {
    Objective(&'view crate::AgentdPublishedObjectiveInputV1<'facts>),
    RunStart(&'view crate::AgentdPublishedRunStartV1<'facts>),
}

impl<'view, 'facts> From<&'view crate::AgentdPublishedObjectiveInputV1<'facts>>
    for CanonicalPublishedInputV1<'view, 'facts>
{
    fn from(value: &'view crate::AgentdPublishedObjectiveInputV1<'facts>) -> Self {
        Self::Objective(value)
    }
}

impl<'view, 'facts> From<&'view crate::AgentdPublishedRunStartV1<'facts>>
    for CanonicalPublishedInputV1<'view, 'facts>
{
    fn from(value: &'view crate::AgentdPublishedRunStartV1<'facts>) -> Self {
        Self::RunStart(value)
    }
}

pub(crate) struct AgentdState {
    #[cfg(target_os = "linux")]
    original_q24_outcome_control:
        std::sync::OnceLock<Arc<crate::OriginalCellQ24TaskLedgerProducerV1>>,
    #[cfg(target_os = "linux")]
    original_q24_completed_history: std::sync::OnceLock<
        Arc<crate::root_completed_learning_history::OriginalCompletedLearningHistoryV1>,
    >,
    #[cfg(target_os = "linux")]
    original_q24_terminal_acceptance: std::sync::OnceLock<
        crate::root_completed_learning_history::OriginalCompletedLearningAcknowledgementV1,
    >,
    circuit_learning_source:
        std::sync::OnceLock<crate::circuit_task_learning::RegisteredCircuitLearningSourcesV1>,
    pub(crate) episodic_snapshot_import:
        std::sync::OnceLock<Arc<crate::episodic_import::EpisodicImportIngress>>,
    episodic_imports: Arc<std::sync::atomic::AtomicUsize>,
    episodic_import_unresolved: Arc<std::sync::atomic::AtomicBool>,
    neuron_generation: Mutex<Option<Arc<neuron_generation::NeuronGenerationProjection>>>,
    #[cfg(target_os = "linux")]
    pub(crate) notes_organ_root: std::sync::OnceLock<Arc<crate::AgentdRootAuthoritySession>>,
    pub(crate) notes_objective: std::sync::OnceLock<AgentdNotesObjectiveConfig>,
    pub(crate) desktop_objective: std::sync::OnceLock<AgentdDesktopObjectiveConfig>,
    pub(crate) native_memory_factory: std::sync::OnceLock<
        Arc<crate::native_memory_factory_lifecycle::NativeMemoryFactoryLifecycle>,
    >,
    pub(crate) native_memory_cell: std::sync::OnceLock<Arc<crate::AgentdNativeMemoryCell>>,
    #[cfg(unix)]
    pub(crate) dev_native_record_host:
        std::sync::OnceLock<Arc<crate::dev_native_record_host::DevNativeRecordHostV1>>,
    pub(crate) context_plans: crate::cognitive_context::ContextPlanningHostV1,
    pub(crate) circuit_task: std::sync::OnceLock<crate::CircuitTaskHandleV1>,
    pub(crate) circuit_task_invocation:
        std::sync::OnceLock<Arc<dyn crate::AgentdCircuitTaskInvocationProviderV1>>,
    circuit_task_admissions: Arc<std::sync::atomic::AtomicUsize>,
    pub(crate) intelligence_product:
        std::sync::OnceLock<Arc<crate::AgentdIntelligenceProductRunnerV1>>,
    pub(crate) intelligence_invocation:
        std::sync::OnceLock<Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>>,
    pub(crate) cognitive_ranker: std::sync::OnceLock<Arc<crate::PinnedCognitiveRanker>>,
    pub(crate) cognitive_retrieval_mode: std::sync::OnceLock<crate::CognitiveRetrievalMode>,
    pub(crate) cognitive_retrieval_context:
        std::sync::OnceLock<Arc<dyn crate::CurrentMemoryRetrievalContext>>,
    pub(crate) cognitive_retrieval_learning:
        std::sync::OnceLock<Arc<crate::CognitiveRetrievalLearningSink>>,
    pub(crate) intuition_policy: std::sync::OnceLock<Arc<crate::AgentdIntuitionPolicyHostV1>>,
    pub(crate) intuition_serving_profile: crate::intuition_policy_serving::ServingProfile,
    pub(crate) authbus: std::sync::OnceLock<Arc<crate::authbus_ingress::TextIngress>>,
    pub(crate) production_writer: std::sync::OnceLock<Arc<crate::AgentdProductionWriterHost>>,
    pub(crate) production_operations: std::sync::OnceLock<Arc<crate::AgentdProductionWriterHost>>,
    pub(crate) evidence: std::sync::OnceLock<Arc<crate::evidence_host::EvidenceHost>>,
    pub(crate) automation_effect:
        std::sync::OnceLock<Arc<crate::automation_effect_host::AgentdAutomationEffectHost>>,
    pub(crate) objective_input_owner: std::sync::OnceLock<Arc<crate::AgentdObjectiveInputOwnerV1>>,
    pub(crate) objective_memory_input_host:
        std::sync::OnceLock<codex_extension_api::ObjectiveMemoryInputHostV1>,
    pub(crate) objective_turn_owner:
        std::sync::OnceLock<Arc<codex_app_server::AppServerObjectiveTurnOwnerV1>>,
    pub(crate) objective_memory_turn_route:
        std::sync::OnceLock<Arc<AgentdObjectiveMemoryTurnRouteV1>>,
    pub(crate) objective_candidate_state: std::sync::OnceLock<std::sync::Weak<Self>>,
    #[cfg(test)]
    pub(crate) objective_candidates_after_observation: Mutex<Option<Box<dyn FnOnce() + Send>>>,
    #[cfg(test)]
    pub(crate) objective_candidates_after_delivery: Mutex<Option<Box<dyn FnOnce() + Send>>>,
    pub(crate) objective_runtime:
        std::sync::OnceLock<Arc<crate::objective_runtime::ObjectiveRuntimeHost>>,
    plasticity_runtime: std::sync::OnceLock<
        crate::plasticity_learning_producer::AgentdLearningPlasticityProducerV1,
    >,
    identity: AgentdIdentity,
    registry: FleetRegistry,
    generation_reads: Arc<tokio::sync::Semaphore>,
    runtime: Mutex<RuntimeState>,
    events: Mutex<EventBuffer>,
    automation: Mutex<Option<AutomationStore>>,
    cognitive: Mutex<Option<AttachedCognitive>>,
    runs: Mutex<AgentRunCoordinator>,
    app_server_drain: AppServerDrainHandle,
    #[cfg(target_os = "linux")]
    app_server_ready_notify: tokio::sync::Notify,
    pub(crate) prompt_pipeline: Arc<crate::AgentdPromptPipelineOwner>,
}

#[derive(Debug, Eq, PartialEq)]
enum GenerationObservationOutcome {
    Applied,
    Superseded,
}

struct RuntimeState {
    current_generation: u64,
    lifecycle: AgentLifecycle,
    app_server_ready: bool,
    notes_organ_ready: bool,
    critical_stores_ready: bool,
    revocation_ready: bool,
    required_ports_ready: bool,
    admission_open: bool,
    drain_requested: bool,
    fenced: bool,
}

impl AgentdState {
    /// Read the actual lifecycle owner; a caller-supplied receipt is insufficient.
    pub(crate) fn native_terminal_capture_run(
        &self,
        observation: &crate::NativeTerminalObservationV1,
    ) -> Result<crate::NativeTerminalRunBindingV1, AgentdError> {
        use crate::NativeTerminalPhysicalStatusV1;
        let invalid = || AgentdError::Invalid("native capture run binding".to_string());
        if observation.agent_id != self.identity.agent_id
            || observation.spawn_generation != self.identity.spawn_generation
        {
            return Err(invalid());
        }
        let generation = self
            .runtime
            .lock()
            .map_err(poisoned_state)?
            .current_generation;
        let receipt = self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .run(observation.run_id.as_str())
            .ok_or_else(invalid)?;
        let phase = match observation.physical_status {
            NativeTerminalPhysicalStatusV1::Completed => crate::RunPhase::Succeeded,
            NativeTerminalPhysicalStatusV1::Failed => crate::RunPhase::Failed,
            NativeTerminalPhysicalStatusV1::Interrupted => crate::RunPhase::Cancelled,
        };
        if !receipt.terminal_observed
            || receipt.phase != phase
            || receipt.generation != generation
            || receipt.revision <= observation.handoff_revision
            || receipt.context_digest.as_deref()
                != Some(observation.context_digest.to_string().as_str())
            || receipt.compilation_receipt_digest.as_deref()
                != Some(observation.envelope_digest.to_string().as_str())
        {
            return Err(invalid());
        }
        Ok(crate::NativeTerminalRunBindingV1 {
            terminal_revision: receipt.revision,
            generation: receipt.generation,
            authority_epoch: receipt.authority_epoch,
            fence_digest: receipt.fence_digest.parse().map_err(|_| invalid())?,
            deadline_ms: receipt.deadline_ms,
        })
    }

    pub(crate) fn new(
        identity: AgentdIdentity,
        registry: FleetRegistry,
        event_capacity: usize,
    ) -> Result<Self, AgentdError> {
        let profile = crate::intuition_policy_serving::ServingProfile::from_environment()?;
        Self::new_with_intuition_profile(identity, registry, event_capacity, profile)
    }

    /// Inject the immutable profile at startup. Tests and embedded development
    /// hosts select compatibility explicitly, without mutating process globals.
    pub(crate) fn new_with_intuition_profile(
        identity: AgentdIdentity,
        registry: FleetRegistry,
        event_capacity: usize,
        intuition_serving_profile: crate::intuition_policy_serving::ServingProfile,
    ) -> Result<Self, AgentdError> {
        let mut events = EventBuffer::new(event_capacity)?;
        events.push(AgentdEventKind::Bootstrapped);
        events.push(AgentdEventKind::Lifecycle {
            lifecycle: AgentLifecycle::Starting,
            generation: identity.spawn_generation,
        });
        let configuration_material = format!(
            "{}|{}|{}|{}|{}|{}",
            identity.agent_id,
            identity.spawn_generation,
            identity.workspace.display(),
            identity.home_root.display(),
            identity.run_root.display(),
            intuition_serving_profile.as_str()
        );
        let ports_material = format!(
            "{}|{}|{}",
            identity.control_socket.display(),
            identity.app_server_socket.display(),
            crate::AGENTD_CONTROL_SCHEMA_VERSION
        );
        let run_coordinator = AgentRunCoordinator::compose_runtime(RuntimeComposition {
            agent_id: identity.agent_id.as_str().to_string(),
            supervisor_generation: identity.spawn_generation,
            agentd_generation: identity.spawn_generation,
            configuration_digest: Sha256Digest::for_bytes(configuration_material.as_bytes())
                .as_str()
                .to_string(),
            ports_digest: Sha256Digest::for_bytes(ports_material.as_bytes())
                .as_str()
                .to_string(),
            max_active_runs: usize::from(identity.resources.max_concurrent_turns),
        })
        .map_err(run_error)?;

        let prompt_registry_root = identity.home_root.join("prompt-registry");
        let prompt_runtime_root = identity.run_root.join("prompt-runtime");
        let prompt_pipeline = crate::AgentdPromptPipelineOwner::open_state_dirs(
            &prompt_registry_root,
            &prompt_runtime_root,
            crate::prompt_runtime::AGENTD_PROMPT_REGISTRY_MAX_RECORDS,
        )
        .map_err(|error| {
            AgentdError::Protocol(format!(
                "prompt pipeline durable owners failed to open: {error}"
            ))
        })?;
        let prompt_pipeline = Arc::new(prompt_pipeline);
        Ok(Self {
            #[cfg(target_os = "linux")]
            notes_organ_root: std::sync::OnceLock::new(),
            notes_objective: std::sync::OnceLock::new(),
            #[cfg(target_os = "linux")]
            original_q24_outcome_control: std::sync::OnceLock::new(),
            #[cfg(target_os = "linux")]
            original_q24_completed_history: std::sync::OnceLock::new(),
            #[cfg(target_os = "linux")]
            original_q24_terminal_acceptance: std::sync::OnceLock::new(),
            circuit_learning_source: std::sync::OnceLock::new(),
            episodic_snapshot_import: std::sync::OnceLock::new(),
            episodic_imports: Arc::new(std::sync::atomic::AtomicUsize::new(/*v*/ 0)),
            episodic_import_unresolved: Arc::new(std::sync::atomic::AtomicBool::new(
                /*v*/ false,
            )),
            neuron_generation: Mutex::new(None),

            desktop_objective: std::sync::OnceLock::new(),
            native_memory_factory: std::sync::OnceLock::new(),
            native_memory_cell: std::sync::OnceLock::new(),
            #[cfg(unix)]
            dev_native_record_host: std::sync::OnceLock::new(),
            context_plans: crate::cognitive_context::ContextPlanningHostV1::default(),
            authbus: std::sync::OnceLock::new(),
            circuit_task: std::sync::OnceLock::new(),
            circuit_task_invocation: std::sync::OnceLock::new(),
            circuit_task_admissions: Arc::new(std::sync::atomic::AtomicUsize::new(/*v*/ 0)),
            intelligence_product: std::sync::OnceLock::new(),
            intelligence_invocation: std::sync::OnceLock::new(),
            evidence: std::sync::OnceLock::new(),
            automation_effect: std::sync::OnceLock::new(),
            objective_runtime: std::sync::OnceLock::new(),
            objective_input_owner: std::sync::OnceLock::new(),
            objective_memory_input_host: std::sync::OnceLock::new(),
            objective_turn_owner: std::sync::OnceLock::new(),
            objective_memory_turn_route: std::sync::OnceLock::new(),
            objective_candidate_state: std::sync::OnceLock::new(),
            #[cfg(test)]
            objective_candidates_after_observation: Mutex::new(None),
            #[cfg(test)]
            objective_candidates_after_delivery: Mutex::new(None),
            cognitive_ranker: std::sync::OnceLock::new(),
            production_writer: std::sync::OnceLock::new(),
            production_operations: std::sync::OnceLock::new(),
            cognitive_retrieval_mode: std::sync::OnceLock::new(),
            cognitive_retrieval_context: std::sync::OnceLock::new(),
            cognitive_retrieval_learning: std::sync::OnceLock::new(),
            plasticity_runtime: std::sync::OnceLock::new(),
            intuition_policy: std::sync::OnceLock::new(),
            intuition_serving_profile,
            runtime: Mutex::new(RuntimeState {
                current_generation: identity.spawn_generation,
                lifecycle: AgentLifecycle::Starting,
                app_server_ready: false,
                notes_organ_ready: false,
                critical_stores_ready: false,
                revocation_ready: false,
                required_ports_ready: false,
                admission_open: false,
                drain_requested: false,
                fenced: false,
            }),
            identity,
            registry,
            generation_reads: Arc::new(tokio::sync::Semaphore::new(generation_read::CAPACITY)),
            events: Mutex::new(events),
            automation: Mutex::new(None),
            cognitive: Mutex::new(None),
            runs: Mutex::new(run_coordinator),
            app_server_drain: AppServerDrainHandle::new(),
            #[cfg(target_os = "linux")]
            app_server_ready_notify: tokio::sync::Notify::new(),
            prompt_pipeline,
        })
    }

    pub(crate) fn attach_plasticity_runtime(
        &self,
        handle: crate::PlasticityRuntimeHandleV1,
    ) -> Result<(), AgentdError> {
        self.plasticity_runtime
            .set(
                crate::plasticity_learning_producer::AgentdLearningPlasticityProducerV1::new(
                    handle,
                ),
            )
            .map_err(|_| AgentdError::Protocol("plasticity runtime already attached".to_string()))
    }

    pub(crate) fn attach_shared_parameter_plasticity(
        &self,
        handle: crate::SharedTerminalRuntimeHandleV1,
    ) -> Result<(), AgentdError> {
        self.plasticity_runtime
            .set(crate::plasticity_learning_producer::AgentdLearningPlasticityProducerV1::shared_parameter(handle))
            .map_err(|_| AgentdError::Protocol("plasticity runtime already attached".to_string()))
    }

    /// Qualification-only Agentd-owned self-iteration entry. The owner revalidates
    /// current authority and withholds success until the terminal journal sync.
    /// A missing journal rejects before product invocation; this does not enable
    /// an automatic learning scheduler or supply a journal through a descriptor.
    #[cfg(test)]
    pub(crate) async fn submit_self_iteration_parameter_v1(
        &self,
        submission: crate::SelfIterationParameterSubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationParameterReceiptV1, crate::PlasticityRuntimeCallErrorV1> {
        let producer = self
            .plasticity_runtime
            .get()
            .ok_or(crate::PlasticityRuntimeCallErrorV1::Closed)?;
        producer
            .submit_self_iteration_parameter(submission, now, cancellation)
            .await
    }

    /// Qualification-only topology entry on the same bounded runtime owner.
    /// Product-attempt and response-loss errors retain their uncertain outcome.
    #[cfg(test)]
    pub(crate) async fn submit_self_iteration_topology_v1(
        &self,
        submission: crate::SelfIterationTopologySubmissionV1,
        now: u64,
        cancellation: tokio_util::sync::CancellationToken,
    ) -> Result<crate::SelfIterationTopologyReceiptV1, crate::PlasticityRuntimeCallErrorV1> {
        let producer = self
            .plasticity_runtime
            .get()
            .ok_or(crate::PlasticityRuntimeCallErrorV1::Closed)?;
        producer
            .submit_self_iteration_topology(submission, now, cancellation)
            .await
    }

    /// Named Agentd-owned producer boundary for governed parameter plasticity.
    /// Callers never receive the mutable writer or a second owner handle.
    pub(crate) async fn submit_parameter_plasticity_v1(
        &self,
        request: codex_hepta_intelligence::ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<
        codex_hepta_intelligence::ParameterPlasticityProductReceiptV1,
        crate::PlasticityRuntimeCallErrorV1,
    > {
        let producer = self
            .plasticity_runtime
            .get()
            .ok_or(crate::PlasticityRuntimeCallErrorV1::Closed)?;
        producer.submit_parameter(request, now).await
    }

    /// Named Agentd-owned producer boundary for governed topology plasticity.
    /// The long-lived owner performs final artifact/ledger/trust/anchor checks.
    pub(crate) async fn submit_topology_plasticity_v1(
        &self,
        request: codex_hepta_intelligence::TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<
        codex_hepta_intelligence::TopologyPlasticityProductReceiptV1,
        crate::PlasticityRuntimeCallErrorV1,
    > {
        let producer = self
            .plasticity_runtime
            .get()
            .ok_or(crate::PlasticityRuntimeCallErrorV1::Closed)?;
        producer.submit_topology(request, now).await
    }

    pub(crate) fn attach_cognitive_store(
        &self,
        store: Arc<CognitiveStore>,
    ) -> Result<(), AgentdError> {
        if store.owner_agent_id() != &self.identity.agent_id {
            return Err(AgentdError::GenerationFenced(
                "cognitive store owner does not match agentd identity".to_string(),
            ));
        }
        let mut cognitive = self.cognitive.lock().map_err(poisoned_state)?;
        if cognitive.is_some() {
            return Err(AgentdError::Protocol(
                "cognitive store was attached more than once".to_string(),
            ));
        }
        *cognitive = Some(AttachedCognitive::from(store));
        Ok(())
    }

    pub(crate) fn attach_production_operations(
        &self,
        host: Arc<crate::AgentdProductionWriterHost>,
    ) -> Result<(), AgentdError> {
        if host.writer().authority().agent_id != self.identity.agent_id {
            return Err(AgentdError::GenerationFenced(
                "production operation host authority does not match agentd identity".to_string(),
            ));
        }
        self.production_operations.set(host).map_err(|_| {
            AgentdError::Protocol(
                "production operation host was attached more than once".to_string(),
            )
        })
    }

    pub(crate) fn attach_automation_store(
        &self,
        store: AutomationStore,
    ) -> Result<(), AgentdError> {
        if store.owner_agent_id() != &self.identity.agent_id {
            return Err(AgentdError::GenerationFenced(
                "automation store owner does not match agentd identity".to_string(),
            ));
        }
        let mut automation = self.automation.lock().map_err(poisoned_state)?;
        if automation.is_some() {
            return Err(AgentdError::Protocol(
                "automation store was attached more than once".to_string(),
            ));
        }
        *automation = Some(store);
        Ok(())
    }

    pub(crate) fn attach_automation_effect_host(
        &self,
        host: Arc<crate::automation_effect_host::AgentdAutomationEffectHost>,
    ) -> Result<(), AgentdError> {
        self.automation_effect.set(host).map_err(|_| {
            AgentdError::Protocol("automation effect host was attached more than once".to_string())
        })
    }

    pub(crate) fn automation_effect_host(
        &self,
    ) -> Option<Arc<crate::automation_effect_host::AgentdAutomationEffectHost>> {
        self.automation_effect.get().cloned()
    }

    pub(crate) fn mark_automation_unavailable(&self) -> Result<(), AgentdError> {
        self.automation.lock().map_err(poisoned_state)?.take();
        Ok(())
    }

    pub(crate) fn automation_is_available(&self) -> Result<bool, AgentdError> {
        Ok(self.automation.lock().map_err(poisoned_state)?.is_some())
    }

    pub(crate) fn identity(&self) -> &AgentdIdentity {
        &self.identity
    }

    pub(crate) fn current_generation(&self) -> Result<u64, AgentdError> {
        self.refresh_generation()?;
        Ok(self
            .runtime
            .lock()
            .map_err(poisoned_state)?
            .current_generation)
    }

    pub(crate) fn prompt_pipeline_owner(&self) -> Arc<crate::AgentdPromptPipelineOwner> {
        Arc::clone(&self.prompt_pipeline)
    }

    pub(crate) fn authbus(
        &self,
    ) -> Result<Option<Arc<crate::authbus_ingress::TextIngress>>, AgentdError> {
        Ok(self.authbus.get().cloned())
    }

    pub(crate) fn refresh_generation(&self) -> Result<(), AgentdError> {
        // Retained imports may outlive the response future. Publish their
        // unresolved owner state through the ordinary readiness/read fence,
        // even when no caller remains to observe the task's JoinError.
        if self
            .episodic_import_unresolved
            .load(std::sync::atomic::Ordering::Acquire)
        {
            self.mark_fenced();
        }
        // Registration/startup retains fleet-wide validation. Serving an
        // already admitted generation must not scan or depend on peer stores.
        loop {
            let generation_before_read = self
                .runtime
                .lock()
                .map_err(poisoned_state)?
                .current_generation;
            match self.apply_generation_observation(
                generation_before_read,
                self.registry.load_agent(&self.identity.agent_id),
            )? {
                GenerationObservationOutcome::Applied => return Ok(()),
                GenerationObservationOutcome::Superseded => {}
            }
        }
    }

    pub(crate) async fn refresh_generation_async(&self) -> Result<(), AgentdError> {
        loop {
            let generation_before_read = self
                .runtime
                .lock()
                .map_err(poisoned_state)?
                .current_generation;
            let registry = self.registry.clone();
            let agent_id = self.identity.agent_id.clone();
            // The worker owns only a read-only registry observation and its capacity
            // permit. It cannot mutate State after this awaiting request is dropped.
            let record = generation_read::observe(Arc::clone(&self.generation_reads), move || {
                registry.load_agent(&agent_id)
            })
            .await
            .map_err(|_error| {
                self.mark_fenced();
                AgentdError::GenerationFenced(
                    "agent control observation worker is unavailable".to_string(),
                )
            })?;
            match self.apply_generation_observation(generation_before_read, record)? {
                GenerationObservationOutcome::Applied => return Ok(()),
                GenerationObservationOutcome::Superseded => {}
            }
        }
    }

    fn apply_generation_observation(
        &self,
        generation_before_read: u64,
        record: Result<AgentRecord, FleetRegistryError>,
    ) -> Result<GenerationObservationOutcome, AgentdError> {
        let record = record.map_err(|error| {
            self.mark_fenced();
            let _ = std::io::Write::write_fmt(
                &mut std::io::stderr().lock(),
                format_args!(
                    "ORIGINAL_A_DIAGNOSTIC phase=state.refresh_generation.load_agent_error agent={} agent_root={} error={error:?}\n",
                    self.identity.agent_id,
                    self.identity.layout.agent_root().display(),
                ),
            );
            AgentdError::GenerationFenced(format!(
                "agent {} control record is unavailable or invalid",
                self.identity.agent_id
            ))
        })?;
        if record.layout.home_root() != self.identity.home_root
            || record.layout.run_root() != self.identity.run_root
            || record.layout.cognitive_root() != self.identity.layout.cognitive_root()
            || record.layout.automation_root() != self.identity.layout.automation_root()
            || record.manifest.workspace.as_path() != self.identity.workspace
            || record.manifest.resources != self.identity.resources
        {
            return Err(AgentdError::GenerationFenced(
                "registered agent roots or resource budget changed while agentd was running"
                    .to_string(),
            ));
        }
        let distance = record
            .lifecycle
            .generation
            .checked_sub(self.identity.spawn_generation);
        let accepted = matches!(
            (record.lifecycle.lifecycle, distance),
            (AgentLifecycle::Starting, Some(0))
                | (AgentLifecycle::Running, Some(1))
                | (AgentLifecycle::Draining, Some(2))
        );
        if !accepted {
            return Err(AgentdError::GenerationFenced(format!(
                "agent {} spawn generation {} cannot serve {:?} generation {}",
                self.identity.agent_id,
                self.identity.spawn_generation,
                record.lifecycle.lifecycle,
                record.lifecycle.generation
            )));
        }

        let mut runtime = self.runtime.lock().map_err(poisoned_state)?;
        // An older record may belong to an overlapping refresh, or to a real
        // durable regression after this read began. Require a fresh owner read
        // before returning success; neither case may overwrite the newer state.
        // Each supersession advances the read's starting generation. This spawn
        // accepts only Starting, Running, and Draining, so at most two such
        // advances (three reads) are possible. No deadline or capacity is reset.
        if record.lifecycle.generation < runtime.current_generation {
            if generation_before_read < runtime.current_generation
                && record.lifecycle.generation >= generation_before_read
            {
                return Ok(GenerationObservationOutcome::Superseded);
            }
            return Err(AgentdError::GenerationFenced(
                "agent lifecycle observation predates the applied generation".to_string(),
            ));
        }
        if runtime.current_generation != record.lifecycle.generation
            || runtime.lifecycle != record.lifecycle.lifecycle
        {
            runtime.current_generation = record.lifecycle.generation;
            runtime.lifecycle = record.lifecycle.lifecycle;
            if runtime.lifecycle != AgentLifecycle::Running {
                runtime.admission_open = false;
            }
            if matches!(
                runtime.lifecycle,
                AgentLifecycle::Draining | AgentLifecycle::Stopped | AgentLifecycle::Failed
            ) {
                runtime.app_server_ready = false;
                runtime.notes_organ_ready = false;
                runtime.required_ports_ready = false;
                runtime.drain_requested = true;
            }
            if runtime.lifecycle == AgentLifecycle::Running
                && (runtime.app_server_ready || runtime.notes_organ_ready)
                && !runtime.drain_requested
                && runtime.critical_stores_ready
                && runtime.revocation_ready
                && runtime.required_ports_ready
                && !runtime.fenced
            {
                runtime.admission_open = true;
            }
            self.events
                .lock()
                .map_err(poisoned_state)?
                .push(AgentdEventKind::Lifecycle {
                    lifecycle: record.lifecycle.lifecycle,
                    generation: record.lifecycle.generation,
                });
            if runtime.lifecycle == AgentLifecycle::Draining {
                if let Some(factory) = self.native_memory_factory.get() {
                    factory.begin_drain();
                }
                if let Some(cell) = self.native_memory_cell.get() {
                    cell.lifecycle.begin_drain();
                }
                let mut runs = self.runs.lock().map_err(poisoned_state)?;
                let drained = runs.begin_drain(unix_now_ms()?, "supervisor_draining");
                self.observe_intelligence_runs(&runs);
                drained.map_err(run_error)?;
            }
        }
        let draining = runtime.lifecycle == AgentLifecycle::Draining;
        drop(runtime);
        if draining {
            self.close_neuron_generation_admission()?;
        }
        Ok(GenerationObservationOutcome::Applied)
    }

    /// Return the current fleet lifecycle generation after refreshing the
    /// process fence. This is distinct from `identity.spawn_generation`: the
    /// latter identifies the process launch, while this value is the current
    /// supervisor lifecycle generation used as a host-bound epoch witness.
    #[cfg(feature = "qualification-cognitive-write")]
    pub(crate) fn qualification_turn_authority(&self) -> Result<u64, AgentdError> {
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        if runtime.lifecycle != AgentLifecycle::Running
            || !runtime.app_server_ready
            || !runtime.critical_stores_ready
            || !runtime.revocation_ready
            || !runtime.required_ports_ready
            || !runtime.admission_open
            || runtime.fenced
        {
            return Err(AgentdError::GenerationFenced(
                "agentd qualification writer is unavailable until the running App Server is ready"
                    .to_string(),
            ));
        }
        Ok(runtime.current_generation)
    }

    /// Freeze owner-local startup prerequisites under this generation. The
    /// default Agentd composition has zero production effect authority, so a
    /// current zero-authority revocation baseline is sufficient here; any
    /// effect-authorized composition must replace it before opening admission.
    pub(crate) fn mark_runtime_prerequisites_ready(&self) -> Result<(), AgentdError> {
        let critical_stores_ready = self.cognitive.lock().map_err(poisoned_state)?.is_some();
        let mut runtime = self.runtime.lock().map_err(poisoned_state)?;
        runtime.critical_stores_ready = critical_stores_ready;
        runtime.revocation_ready = true;
        Ok(())
    }

    pub(crate) fn mark_app_server_ready(&self) -> Result<(), AgentdError> {
        let mut runtime = self.runtime.lock().map_err(poisoned_state)?;
        if runtime.drain_requested {
            return Ok(());
        }
        if !runtime.app_server_ready {
            runtime.app_server_ready = true;
            #[cfg(target_os = "linux")]
            self.app_server_ready_notify.notify_waiters();
            runtime.required_ports_ready = true;
            if runtime.lifecycle == AgentLifecycle::Running
                && runtime.critical_stores_ready
                && runtime.revocation_ready
                && !runtime.fenced
            {
                runtime.admission_open = true;
            }
            self.events
                .lock()
                .map_err(poisoned_state)?
                .push(AgentdEventKind::AppServerReady);
        }
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub(crate) async fn wait_original_app_server_ready(&self) -> Result<(), AgentdError> {
        loop {
            let notified = self.app_server_ready_notify.notified();
            tokio::pin!(notified);
            notified.as_mut().enable();
            {
                let runtime = self.runtime.lock().map_err(poisoned_state)?;
                if runtime.fenced {
                    return Err(AgentdError::GenerationFenced(
                        "original App Server was fenced".into(),
                    ));
                }
                if runtime.app_server_ready {
                    return Ok(());
                }
            }
            notified.await;
        }
    }

    pub(crate) fn mark_draining(&self) -> Result<(), AgentdError> {
        if let Some(factory) = self.native_memory_factory.get() {
            factory.begin_drain();
        }
        if let Some(cell) = self.native_memory_cell.get() {
            cell.lifecycle.begin_drain();
        }
        let mut runtime = self.runtime.lock().map_err(poisoned_state)?;
        runtime.drain_requested = true;
        runtime.app_server_ready = false;
        runtime.notes_organ_ready = false;
        runtime.required_ports_ready = false;
        runtime.admission_open = false;
        self.app_server_drain.request_drain();
        self.events
            .lock()
            .map_err(poisoned_state)?
            .push(AgentdEventKind::Draining);
        drop(runtime);
        self.close_neuron_generation_admission()?;
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let drained = runs.begin_drain(unix_now_ms()?, "agentd_shutdown");
        self.observe_intelligence_runs(&runs);
        drained.map_err(run_error)?;
        Ok(())
    }

    pub(crate) fn app_server_drain_handle(&self) -> AppServerDrainHandle {
        self.app_server_drain.clone()
    }

    pub(crate) async fn request_drain(
        &self,
        automation: Option<&AutomationStore>,
    ) -> Result<DrainSnapshot, AgentdError> {
        self.refresh_generation()?;
        {
            let runtime = self.runtime.lock().map_err(poisoned_state)?;
            if runtime.lifecycle != AgentLifecycle::Draining || runtime.fenced {
                return Err(AgentdError::GenerationFenced(
                    "Agentd drain requires the current supervisor generation to be Draining"
                        .to_string(),
                ));
            }
        }
        self.mark_draining()?;
        let automation_blockers = match automation {
            Some(store) => store.drain_blockers().await?,
            None => 1,
        };
        let automation_blockers = automation_blockers
            .checked_add(self.circuit_task_drain_blockers().await?)
            .ok_or_else(|| AgentdError::Protocol("drain blocker count overflow".into()))?;
        self.drain_snapshot(automation_blockers)
    }

    pub(crate) fn drain_snapshot(
        &self,
        automation_blockers: u32,
    ) -> Result<DrainSnapshot, AgentdError> {
        self.refresh_generation()?;
        let generation_blockers = self.neuron_generation_drain_blockers()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        let running_turns = u32::try_from(self.app_server_drain.running_turns()).map_err(|_| {
            AgentdError::Protocol("running assistant turn count exceeds u32".to_string())
        })?;
        Ok(DrainSnapshot {
            admission_closed: runtime.lifecycle == AgentLifecycle::Draining
                && !runtime.app_server_ready
                && !runtime.fenced,
            running_turns,
            drained: runtime.lifecycle == AgentLifecycle::Draining
                && !runtime.fenced
                && self.app_server_drain.drained()
                && running_turns == 0
                && automation_blockers == 0
                && self.circuit_task_pending_count() == 0
                && self.episodic_import_drain_clear()
                && generation_blockers == 0
                && self
                    .native_memory_factory
                    .get()
                    .is_none_or(|factory| factory.is_drained())
                && self
                    .native_memory_cell
                    .get()
                    .is_none_or(|cell| cell.lifecycle.is_drained()),
            lifecycle: runtime.lifecycle,
            fenced: runtime.fenced,
        })
    }

    #[track_caller]
    pub(crate) fn mark_fenced(&self) {
        eprintln!(
            "ORIGINAL_A_DIAGNOSTIC phase=state.mark_fenced caller={}",
            std::panic::Location::caller()
        );
        if let Some(factory) = self.native_memory_factory.get() {
            factory.begin_shutdown();
        }
        if let Some(cell) = self.native_memory_cell.get() {
            cell.cancellation.cancel();
        }
        if let Ok(mut runtime) = self.runtime.lock() {
            runtime.app_server_ready = false;
            runtime.notes_organ_ready = false;
            runtime.required_ports_ready = false;
            runtime.admission_open = false;
            runtime.fenced = true;
        }
        if let Ok(mut events) = self.events.lock() {
            events.push(AgentdEventKind::GenerationFenced);
        }
        if let Ok(mut runs) = self.runs.lock() {
            runs.close_admissions();
            if let Ok(now_ms) = unix_now_ms() {
                let _ = runs.begin_drain(now_ms, "generation_fenced");
            }
            let _ = runs.mark_unresolved_indeterminate("generation_fenced");
            self.observe_intelligence_runs(&runs);
        }
    }

    pub(crate) fn is_fenced(&self) -> Result<bool, AgentdError> {
        Ok(self.runtime.lock().map_err(poisoned_state)?.fenced)
    }

    pub(crate) fn automation_admission_ready(&self) -> Result<bool, AgentdError> {
        self.refresh_generation()?;
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        Ok(runtime.lifecycle == AgentLifecycle::Running
            && runtime.app_server_ready
            && runtime.critical_stores_ready
            && runtime.revocation_ready
            && runtime.required_ports_ready
            && runtime.admission_open
            && !runtime.fenced)
    }

    /// Plasticity shares the complete runtime admission boundary with other
    /// Agentd work, including critical stores, revocation, required ports and
    /// the global admission flag. App Server readiness alone is insufficient.
    pub(crate) fn plasticity_admission_ready(&self) -> Result<bool, AgentdError> {
        self.automation_admission_ready()
    }

    pub(crate) fn canonical_intelligence_enabled(&self) -> bool {
        self.intelligence_product.get().is_some()
            && self.intelligence_invocation.get().is_some()
            && self.require_intuition_host_configuration().is_ok()
    }

    pub(crate) fn require_intuition_host_configuration(&self) -> Result<(), AgentdError> {
        self.intuition_serving_profile
            .require_host(
                self.intuition_policy
                    .get()
                    .is_some_and(|host| host.is_product_ready()),
            )
            .map_err(|code| AgentdError::Invalid(code.to_string()))
    }

    /// Prepare through the existing seven-owner composition, then retain the
    /// authenticated policy receipt through run/context admission. No-host
    /// compatibility is possible only under an explicit development profile.
    pub(crate) async fn start_canonical_intelligence<'view, 'facts: 'view>(
        &self,
        published: impl Into<CanonicalPublishedInputV1<'view, 'facts>>,
    ) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError>
    {
        let published = published.into();
        let record = match published {
            CanonicalPublishedInputV1::Objective(objective) => objective.record(),
            CanonicalPublishedInputV1::RunStart(published) => published.record(),
        };
        // This check precedes every early return, including an entirely absent
        // canonical composition. The inner serving gate alone cannot guard it.
        self.require_intuition_host_configuration()?;
        match published {
            CanonicalPublishedInputV1::Objective(objective) => {
                objective.run_start_view(self.identity())?;
            }
            CanonicalPublishedInputV1::RunStart(published) => {
                if published.identity() != self.identity() {
                    return Err(AgentdError::Invalid(
                        "published RunStart belongs to another Agentd host".to_string(),
                    ));
                }
            }
        }
        let (Some(runner), Some(provider)) = (
            self.intelligence_product.get(),
            self.intelligence_invocation.get(),
        ) else {
            if self.intuition_policy.get().is_some()
                || self.intelligence_product.get().is_some()
                || self.intelligence_invocation.get().is_some()
                || self.objective_memory_turn_route.get().is_some()
            {
                return Err(AgentdError::Protocol(
                    "agentd.intuition.service.canonical_composition_required".to_string(),
                ));
            }
            return Ok(None);
        };

        if self.objective_memory_turn_route.get().is_some()
            && matches!(published, CanonicalPublishedInputV1::RunStart(_))
        {
            return Err(AgentdError::Protocol(
                "published Objective owner sources required for Memory route".to_string(),
            ));
        }
        runner
            .telemetry()
            .set_provider_configured(/*configured*/ true);
        // The caller authenticates ObjectiveStart; repeat the current trust and Fleet
        // checks at the host-owned provider boundary before any owner work.
        self.require_current_run_start(record)
            .inspect_err(|_| runner.telemetry().record_run_identity_rejection())?;
        let (invocation, budget) = match published {
            CanonicalPublishedInputV1::Objective(objective) => {
                runner
                    .build_invocation_from_published(
                        &self.identity,
                        objective,
                        Arc::clone(provider),
                    )
                    .await?
            }
            CanonicalPublishedInputV1::RunStart(published) => {
                let (invocation, budget) = runner
                    .build_host_invocation_with_budget(
                        Arc::clone(provider),
                        published.owned_for_worker(),
                    )
                    .await?;
                (
                    crate::AgentdIntelligenceInvocationV2::from(invocation),
                    budget,
                )
            }
        };
        self.require_current_run_start(record)
            .inspect_err(|_| runner.telemetry().record_run_identity_rejection())?;
        invocation.validate(&self.identity, record)?;
        if self.objective_memory_turn_route.get().is_some() {
            let CanonicalPublishedInputV1::Objective(objective) = published else {
                return Err(AgentdError::Protocol(
                    "published Objective owner sources required for Memory route".to_string(),
                ));
            };
            invocation.require_memory_turn_plan(objective)?;
        }
        let (request, inputs, intuition_product) = invocation.into_parts();
        let episode_id = request.run_id.clone();
        let run_snapshot_digest = crate::agentd_intelligence_decision_snapshot_digest_v1(
            record,
            request.snapshot.digest(),
        )
        .map_err(|error| {
            AgentdError::Protocol(format!("canonical original RunStart binding: {error}"))
        })?;
        let intuition_request = inputs.intuition_request().clone();

        // Carry the current, authenticated durable generation and fence into both
        // the prepared run snapshot and its context attachment.
        let outcome = runner
            .prepare_published_for_run_start(record, request, inputs, budget)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "canonical intelligence preparation failed: {error}"
                ))
            })?;

        if let crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &outcome {
            prepared.require_run_start(record).map_err(|error| {
                AgentdError::Protocol(format!("canonical original RunStart provenance: {error}"))
            })?;
        }

        let authenticated_intuition =
            crate::intuition_policy_serving::authenticate_canonical_intuition(
                self,
                intuition_product,
                intuition_request,
                episode_id,
                run_snapshot_digest,
                &outcome,
                || {
                    let now = self.require_current_policy_run_start(record)?;
                    if let crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) = &outcome {
                        prepared.require_run_start_budget().map_err(|error| {
                            AgentdError::Protocol(format!("canonical remaining budget: {error}"))
                        })?;
                    }
                    Ok(now)
                },
            )?;

        // All fallible operations after policy commit stay inside this result.
        // The final conversion retains the receipt on every failure, including
        // either freshness check, run-lock acquisition and context attachment.
        let admission = (|| match outcome {
            crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                // Authentication may have consumed the narrower canonical budget.
                prepared.require_run_start_budget().map_err(|error| {
                    AgentdError::Protocol(format!("canonical remaining budget: {error}"))
                })?;
                let first_now = self.require_current_policy_run_start(record)?;
                let second_now = self.require_current_policy_run_start(record)?;
                let now_ms = first_now.max(second_now);
                let observed_input = self.observed_prepared_memory_input(record)?;
                let mut runs = self.runs.lock().map_err(poisoned_state)?;
                // Do not acquire State/Fleet/AuthBus locks while holding runs.
                // Recheck both retained time boundaries after this final lock wait.
                let run_receipt = prepared
                    .admit_revalidated_run_start(&mut runs, record, now_ms)
                    .map_err(|error| match error {
                        crate::AgentdIntelligenceProductError::TimedOut => {
                            run_error(AgentRunError::InvalidDeadline)
                        }
                        crate::AgentdIntelligenceProductError::Run(source) => run_error(source),
                        source => {
                            AgentdError::Protocol(format!("original RunStart admission: {source}"))
                        }
                    })?;
                self.track_intelligence_receipt(&run_receipt);
                // This compiler output is approved input only to a later
                // request. Raw RunAttachContext cannot set this provenance.
                if let Some(observed) = &observed_input {
                    runs.retain_prepared_memory_input(&prepared, observed)
                        .map_err(run_error)?;
                }
                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Ready {
                    prepared,
                    run_receipt,
                })
            }
            crate::AgentdIntelligenceProductOutcomeV1::Abstained => {
                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::Abstained)
            }
            crate::AgentdIntelligenceProductOutcomeV1::SlowPath => {
                Ok(crate::AgentdIntelligenceAdmittedOutcomeV1::SlowPath)
            }
        })();
        let mut admission = crate::intuition_policy_service::finish_canonical_admission(
            admission,
            authenticated_intuition,
        )?;
        match published {
            CanonicalPublishedInputV1::Objective(objective) => {
                match self
                    .submit_canonical_memory_turn(objective, &admission)
                    .await
                {
                    Ok(turn) => admission.retain_memory_turn_admission(turn),
                    Err(error) => return Err(admission.retain_post_policy_failure(error)),
                }
            }
            CanonicalPublishedInputV1::RunStart(_) => {
                if self.objective_memory_turn_route.get().is_some() {
                    return Err(admission.retain_post_policy_failure(AgentdError::Protocol(
                        "published Objective owner sources required for Memory route".to_string(),
                    )));
                }
            }
        }
        Ok(Some(admission))
    }

    /// Revalidate a durable run-start record against the current owner trust,
    /// current Fleet generation and exact Agentd fence, then project it into
    /// the sole daemon-owned run coordinator.
    pub(crate) fn start_current_run_start(
        &self,
        journal: &DurableRunStartJournal,
        run_id: &StableId,
    ) -> Result<RunReceipt, AgentdError> {
        let record = journal
            .get(run_id)
            .map_err(|error| {
                AgentdError::Protocol(format!("durable run-start journal rejected read: {error}"))
            })?
            .ok_or_else(|| {
                AgentdError::Protocol(format!("durable run-start {run_id} is not published"))
            })?;
        self.start_current_run_start_record(record)
    }

    pub(crate) fn start_current_run_start_record(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<RunReceipt, AgentdError> {
        let now_ms = self.require_current_run_start(record)?;
        // Re-read both mutable authority domains immediately before mutation.
        // This is intentionally redundant: a trust/fleet change during the
        // first validation must not survive into runtime admission.
        let final_now_ms = self.require_current_run_start(record)?;
        let now_ms = now_ms.max(final_now_ms);
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let receipt = runs
            .start_revalidated_run_start(now_ms, record)
            .map_err(run_error)?;
        self.track_intelligence_receipt(&receipt);
        Ok(receipt)
    }

    fn require_current_policy_run_start(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<u64, AgentdError> {
        let now_ms = self.require_current_run_start(record)?;
        // The runtime representation still rounds to milliseconds, but current
        // policy admission must never gain validity from that representation.
        let now_micros = crate::intelligence_run_start::require_original_run_start_time(record)
            .map_err(|error| match error {
                crate::AgentdIntelligenceProductError::TimedOut => {
                    run_error(AgentRunError::InvalidDeadline)
                }
                source => AgentdError::Protocol(format!("original RunStart deadline: {source}")),
            })?;
        if now_micros / 1_000 < now_ms {
            return Err(AgentdError::Protocol(
                "original RunStart clock moved backwards".to_string(),
            ));
        }
        Ok(now_micros / 1_000)
    }

    pub(crate) fn require_current_run_start(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<u64, AgentdError> {
        crate::authbus_ingress::require_objective_ready(self)?;
        let current_generation = self
            .runtime
            .lock()
            .map_err(poisoned_state)?
            .current_generation;
        if record.snapshot.generation != current_generation
            || record.snapshot.fence_digest.to_string()
                != objective_run_fence(&self.identity, current_generation)
        {
            return Err(AgentdError::GenerationFenced(
                "durable run-start generation or fence is not current".to_string(),
            ));
        }

        let host = crate::authbus_ingress::attached(self)?;
        let trust = host.trust(self)?;
        let authentication = &record.authentication;
        let message = SignedMessage {
            claims: SignedMessageClaims {
                issuer_id: authentication.issuer_id.clone(),
                key_epoch: Generation::new(authentication.key_epoch).map_err(|error| {
                    AgentdError::Invalid(format!("durable run-start key epoch: {error}"))
                })?,
                message_id: authentication.message_id.clone(),
                subject_id: StableId::new(self.identity.agent_id.as_str()).map_err(|error| {
                    AgentdError::Invalid(format!("durable run-start subject: {error}"))
                })?,
                scope_digest: authentication.scope_digest,
                payload_digest: authentication.signed_body_digest,
                sequence: authentication.sequence,
                expires_at_ms: authentication.expires_at_ms,
            },
            signature: authentication.signature.into(),
        };
        let issuer = trust.issuer()?;
        let now_ms = crate::authbus_ingress::now_ms()?;
        message
            .authenticate(
                &issuer,
                objective_run_scope(&self.identity),
                authentication.signed_body_digest,
                now_ms,
            )
            .map_err(|error| {
                AgentdError::Invalid(format!(
                    "durable run-start authentication is not current: {error}"
                ))
            })?;
        Ok(now_ms)
    }

    pub(crate) fn expire_run_deadlines(&self) -> Result<usize, AgentdError> {
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let expired = runs.expire_deadlines(unix_now_ms()?);
        self.observe_intelligence_runs(&runs);
        expired.map_err(run_error)
    }

    // Tests inspect the actual coordinator record without opening a
    // production protocol or exposing the sealed admission envelope.
    #[cfg(all(test, unix))]
    pub(crate) fn run_observation_for_tests(
        &self,
        run_id: &str,
    ) -> Result<Option<(crate::RunSnapshot, u64, crate::RunReceipt)>, AgentdError> {
        Ok(self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .run_observation(run_id))
    }

    pub(crate) fn active_run_count(&self) -> Result<usize, AgentdError> {
        Ok(self.runs.lock().map_err(poisoned_state)?.active_run_count())
    }

    pub(crate) fn unresolved_run_count(&self) -> Result<usize, AgentdError> {
        Ok(self
            .runs
            .lock()
            .map_err(poisoned_state)?
            .unresolved_run_count())
    }

    pub(crate) fn mark_unresolved_runs_indeterminate(
        &self,
        reason: &str,
    ) -> Result<usize, AgentdError> {
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let changed = runs.mark_unresolved_indeterminate(reason);
        self.observe_intelligence_runs(&runs);
        changed.map_err(run_error)
    }
}

pub(super) fn run_error(error: AgentRunError) -> AgentdError {
    AgentdError::Protocol(format!("agent run lifecycle rejected: {error:?}"))
}

fn objective_run_scope(identity: &AgentdIdentity) -> Digest32 {
    let mut bytes = b"hepta:agentd:signed-objective:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    Digest32::of_bytes(&bytes)
}

pub(crate) fn objective_run_fence(identity: &AgentdIdentity, current_generation: u64) -> String {
    let mut bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    bytes.extend_from_slice(&identity.spawn_generation.to_be_bytes());
    bytes.extend_from_slice(&current_generation.to_be_bytes());
    Sha256Digest::for_bytes(&bytes).as_str().to_string()
}

fn unix_now_ms() -> Result<u64, AgentdError> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| AgentdError::Protocol("system clock precedes Unix epoch".to_string()))?
        .as_millis();
    u64::try_from(millis)
        .map_err(|_| AgentdError::Protocol("system clock exceeds u64 milliseconds".to_string()))
}

fn poisoned_state<T>(_error: std::sync::PoisonError<T>) -> AgentdError {
    AgentdError::Protocol("agentd control state mutex is poisoned".to_string())
}

#[cfg(test)]
#[path = "state_isolation_tests.rs"]
pub(crate) mod isolation_tests;

#[cfg(test)]
#[path = "state_native_memory_drain_tests.rs"]
mod native_memory_drain_tests;

#[cfg(all(test, unix))]
#[path = "objective_runtime_current_tests.rs"]
pub(crate) mod objective_current_tests;

#[cfg(all(test, unix))]
pub(crate) use objective_current_tests::ClockCase as TestObjectiveClockCase;
#[cfg(all(test, unix))]
pub(crate) use objective_current_tests::CurrentFixture as TestCurrentObjectiveFixture;
#[cfg(all(test, unix))]
pub(crate) use objective_current_tests::fixture as test_current_objective_fixture;

#[path = "state_episodic.rs"]
mod episodic;
#[path = "state_neuron_generation.rs"]
pub(crate) mod neuron_generation;
#[cfg(target_os = "linux")]
#[path = "state_q24_completed_history.rs"]
mod q24_completed_history;
#[cfg(target_os = "linux")]
#[path = "state_q24_outcome.rs"]
mod q24_outcome;
#[cfg(target_os = "linux")]
#[path = "state_retained_learning_source.rs"]
mod retained_learning_source;

#[cfg(test)]
#[path = "state_plasticity_admission_test_support.rs"]
pub(crate) mod plasticity_admission_test_support;
