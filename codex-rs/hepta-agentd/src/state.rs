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
use codex_hepta_fleet::FleetRegistry;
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
#[path = "state_control.rs"]
mod control;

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

pub(crate) struct AgentdState {
    pub(crate) context_plans: crate::cognitive_context::ContextPlanningHostV1,
    pub(crate) intelligence_product:
        std::sync::OnceLock<Arc<crate::AgentdIntelligenceProductRunnerV1>>,
    pub(crate) intelligence_invocation:
        std::sync::OnceLock<Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>>,
    pub(crate) cognitive_ranker: std::sync::OnceLock<Arc<crate::PinnedCognitiveRanker>>,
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
    runtime: Mutex<RuntimeState>,
    events: Mutex<EventBuffer>,
    automation: Mutex<Option<AutomationStore>>,
    cognitive: Mutex<Option<AttachedCognitive>>,
    runs: Mutex<AgentRunCoordinator>,
    app_server_drain: AppServerDrainHandle,
    pub(crate) prompt_pipeline: Arc<crate::AgentdPromptPipelineOwner>,
}

struct RuntimeState {
    current_generation: u64,
    lifecycle: AgentLifecycle,
    app_server_ready: bool,
    critical_stores_ready: bool,
    revocation_ready: bool,
    required_ports_ready: bool,
    admission_open: bool,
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
            context_plans: crate::cognitive_context::ContextPlanningHostV1::default(),
            authbus: std::sync::OnceLock::new(),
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
            cognitive_retrieval_context: std::sync::OnceLock::new(),
            cognitive_retrieval_learning: std::sync::OnceLock::new(),
            plasticity_runtime: std::sync::OnceLock::new(),
            intuition_policy: std::sync::OnceLock::new(),
            intuition_serving_profile,
            runtime: Mutex::new(RuntimeState {
                current_generation: identity.spawn_generation,
                lifecycle: AgentLifecycle::Starting,
                app_server_ready: false,
                critical_stores_ready: false,
                revocation_ready: false,
                required_ports_ready: false,
                admission_open: false,
                fenced: false,
            }),
            identity,
            registry,
            events: Mutex::new(events),
            automation: Mutex::new(None),
            cognitive: Mutex::new(None),
            runs: Mutex::new(run_coordinator),
            app_server_drain: AppServerDrainHandle::new(),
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
        // Registration/startup retains fleet-wide validation. Serving an
        // already admitted generation must not scan or depend on peer stores.
        let record = self
            .registry
            .load_agent(&self.identity.agent_id)
            .map_err(|_| {
                self.mark_fenced();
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
                runtime.required_ports_ready = false;
            }
            if runtime.lifecycle == AgentLifecycle::Running
                && runtime.app_server_ready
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
                self.runs
                    .lock()
                    .map_err(poisoned_state)?
                    .begin_drain(unix_now_ms()?, "supervisor_draining")
                    .map_err(run_error)?;
            }
        }
        Ok(())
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
        if !runtime.app_server_ready {
            runtime.app_server_ready = true;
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

    pub(crate) fn mark_draining(&self) -> Result<(), AgentdError> {
        let mut runtime = self.runtime.lock().map_err(poisoned_state)?;
        runtime.app_server_ready = false;
        runtime.required_ports_ready = false;
        runtime.admission_open = false;
        self.app_server_drain.request_drain();
        self.events
            .lock()
            .map_err(poisoned_state)?
            .push(AgentdEventKind::Draining);
        drop(runtime);
        self.runs
            .lock()
            .map_err(poisoned_state)?
            .begin_drain(unix_now_ms()?, "agentd_shutdown")
            .map_err(run_error)?;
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
        self.drain_snapshot(automation_blockers)
    }

    pub(crate) fn drain_snapshot(
        &self,
        automation_blockers: u32,
    ) -> Result<DrainSnapshot, AgentdError> {
        self.refresh_generation()?;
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
                && automation_blockers == 0,
            lifecycle: runtime.lifecycle,
            fenced: runtime.fenced,
        })
    }

    pub(crate) fn mark_fenced(&self) {
        if let Ok(mut runtime) = self.runtime.lock() {
            runtime.app_server_ready = false;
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
        self.intelligence_product.get().is_some() && self.intelligence_invocation.get().is_some()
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
    pub(crate) async fn start_canonical_intelligence(
        &self,
        objective: &crate::AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError>
    {
        // This check precedes every early return, including an entirely absent
        // canonical composition. The inner serving gate alone cannot guard it.
        self.require_intuition_host_configuration()?;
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

        // The caller authenticates ObjectiveStart; repeat the current trust and Fleet
        // checks at the host-owned provider boundary before any owner work.
        let record = objective.record();
        self.require_current_run_start(record)?;
        let (invocation, memory_cells, budget) = runner
            .build_invocation_with_cells_from_published(
                &self.identity,
                objective,
                Arc::clone(provider),
            )
            .await?;
        self.require_current_run_start(record)?;
        invocation.validate(&self.identity, record)?;
        if self.objective_memory_turn_route.get().is_some() {
            invocation.require_memory_turn_plan(objective)?;
        }
        let (request, inputs, intuition_product) = invocation.into_parts();
        let episode_id = request.run_id.clone();
        let run_snapshot_digest = request.snapshot.digest();

        // Carry the current, authenticated durable generation and fence into both
        // the prepared run snapshot and its context attachment.
        let crate::intelligence_product::AgentdCanonicalOwnerResultV1 {
            outcome,
            intuition_request,
        } = runner
            .prepare_published_for_run_start(record, request, inputs, budget, memory_cells)
            .await
            .map_err(|error| {
                AgentdError::Protocol(format!(
                    "canonical intelligence preparation failed: {error}"
                ))
            })?;

        let policy_now = self.require_current_run_start(record)?;
        let authenticated_intuition =
            crate::intuition_policy_serving::authenticate_canonical_intuition(
                self,
                intuition_product,
                intuition_request,
                episode_id,
                run_snapshot_digest,
                &outcome,
                policy_now,
            )?;

        // All fallible operations after policy commit stay inside this result.
        // The final conversion retains the receipt on every failure, including
        // either freshness check, run-lock acquisition and context attachment.
        let admission = (|| match outcome {
            crate::AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                let first_now = self.require_current_run_start(record)?;
                let second_now = self.require_current_run_start(record)?;
                let now_ms = first_now.max(second_now);
                let snapshot = prepared.run_snapshot();
                let attachment = prepared.context_attachment();
                let observed_input = self.observed_prepared_memory_input(record)?;
                let mut runs = self.runs.lock().map_err(poisoned_state)?;
                let admitted = runs
                    .start_run(
                        now_ms,
                        crate::RunSnapshot {
                            run_id: snapshot.run_id,
                            request_digest: snapshot.request_digest,
                            objective_digest: snapshot.objective_digest,
                            body_digest: snapshot.body_digest,
                            artifact_set_digest: snapshot.artifact_set_digest,
                            authority_epoch: snapshot.authority_epoch,
                            generation: snapshot.generation,
                            fence_digest: snapshot.fence_digest,
                            deadline_ms: snapshot.deadline_ms,
                        },
                    )
                    .map_err(run_error)?;
                let run_receipt = runs
                    .attach_context(
                        now_ms,
                        admitted.revision,
                        crate::ContextAttachment {
                            run_id: attachment.run_id,
                            request_digest: attachment.request_digest,
                            objective_digest: attachment.objective_digest,
                            body_digest: attachment.body_digest,
                            artifact_set_digest: attachment.artifact_set_digest,
                            authority_epoch: attachment.authority_epoch,
                            generation: attachment.generation,
                            fence_digest: attachment.fence_digest,
                            deadline_ms: attachment.deadline_ms,
                            context_digest: attachment.context_digest,
                            compilation_receipt_digest: attachment.compilation_receipt_digest,
                        },
                    )
                    .map_err(run_error)?;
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
        match self
            .submit_canonical_memory_turn(objective, &admission)
            .await
        {
            Ok(turn) => admission.retain_memory_turn_admission(turn),
            Err(error) => return Err(admission.retain_post_policy_failure(error)),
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
        self.runs
            .lock()
            .map_err(poisoned_state)?
            .start_revalidated_run_start(now_ms, record)
            .map_err(run_error)
    }

    fn require_current_run_start(&self, record: &RunStartRecordV1) -> Result<u64, AgentdError> {
        crate::authbus_ingress::require_ready(self)?;
        let now_ms = crate::authbus_ingress::now_ms()?;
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
            signature: authentication.signature,
        };
        message
            .authenticate(
                &trust.issuer()?,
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
        self.runs
            .lock()
            .map_err(poisoned_state)?
            .expire_deadlines(unix_now_ms()?)
            .map_err(run_error)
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
        self.runs
            .lock()
            .map_err(poisoned_state)?
            .mark_unresolved_indeterminate(reason)
            .map_err(run_error)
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
mod isolation_tests;

#[cfg(test)]
#[path = "state_plasticity_admission_test_support.rs"]
pub(crate) mod plasticity_admission_test_support;
