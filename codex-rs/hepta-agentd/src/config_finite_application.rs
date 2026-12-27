//! Explicit finite application configuration on the current protected owners.
use super::*;

impl AgentdConfig {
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

    pub(crate) fn notes_objective(&self) -> Option<crate::AgentdNotesObjectiveConfig> {
        self.notes_objective.clone()
    }

    pub(crate) fn desktop_objective(&self) -> Option<crate::AgentdDesktopObjectiveConfig> {
        self.desktop_objective.clone()
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn with_desktop_objective(
        mut self,
        config: crate::AgentdDesktopObjectiveConfig,
    ) -> Result<Self, AgentdError> {
        self.require_no_circuit_task_profile()?;
        config.validate()?;
        if self.notes_objective.is_some()
            || self.desktop_objective.is_some()
            || self.neuron_generation_bootstrap.is_some()
        {
            return Err(AgentdError::Invalid(
                "finite Objective profile already configured".into(),
            ));
        }
        self.desktop_objective = Some(config);
        Ok(self)
    }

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
        self.require_finite_application_profile()?;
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
        self.require_finite_application_profile()?;
        runtime.validate_for(&self)?;
        self.notes_thread_tools = Some(runtime);
        Ok(self)
    }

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

    #[cfg(target_os = "linux")]
    pub(crate) fn install_original_desktop_thread_tools(
        mut self,
        runtime: crate::AgentdDesktopThreadToolRuntime,
    ) -> Result<Self, AgentdError> {
        if self.notes_ui.is_some()
            || self.notes_thread_tools.is_some()
            || self.desktop_thread_tools.is_some()
        {
            return Err(AgentdError::Invalid(
                "original application interaction profile already selected".into(),
            ));
        }
        self.require_finite_application_profile()?;
        runtime.validate_for(&self)?;
        self.desktop_thread_tools = Some(runtime);
        Ok(self)
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn take_original_desktop_thread_tools(
        &mut self,
    ) -> Option<crate::AgentdDesktopThreadToolRuntime> {
        self.desktop_thread_tools.take()
    }

    #[cfg(target_os = "linux")]
    pub(crate) async fn with_original_desktop_previous_recovery_requests(
        self,
        notes: crate::AgentdNotesPreviousRecoveryRequest,
        calculator: crate::AgentdCalculatorPreviousRecoveryRequest,
        deadline: crate::calculator_deadline::Deadline,
    ) -> Result<Self, AgentdError> {
        let selected = self
            .desktop_thread_tools
            .as_ref()
            .ok_or_else(|| {
                AgentdError::Invalid("joint recovery requires original Desktop thread mode".into())
            })?
            .resolve_previous_recovery(notes, calculator, deadline)
            .await?;
        let mut configured = self;
        if let Some(notes) = selected.notes {
            configured = configured.with_original_notes_previous_recovery(notes)?;
        }
        if let Some(calculator) = selected.calculator {
            configured = configured.with_original_calculator_previous_recovery(
                &selected.current_calculator,
                calculator,
            )?;
        }
        deadline.remaining()?;
        Ok(configured)
    }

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

    /// Selected only by the trusted original host configuration, never IPC.
    /// Current Root composition installs both the same writer and its operation
    /// runtime; validate that binding instead of restoring the old prohibition.
    pub(crate) fn require_finite_application_profile(&self) -> Result<(), AgentdError> {
        self.require_no_circuit_task_profile()?;
        if self.notes_objective.is_some() == self.desktop_objective.is_some()
            || self.authbus_trust_file.is_none()
            || self.authbus_checkpoint_file.is_none()
            || self.objective_profile_file.is_none()
            || self.evidence_trust_file.is_some()
            || self.evidence_recovery_frontier_file.is_some()
                != self.evidence_recovery_frontier_trust_file.is_some()
            || self.automation_effect_host_file.is_some()
            || self.cognitive_ranker.is_some()
            || self.cognitive_retrieval_mode != CognitiveRetrievalMode::Compatibility
            || self.cognitive_retrieval_context.is_some()
            || self.cognitive_retrieval_learning.is_some()
            || self.plasticity_bootstrap.is_some()
            || self.learning_iteration_bootstrap.is_some()
            || self.terminal_learning_bootstrap.is_some()
            || self.native_capture_bootstrap.is_some()
            || self.episodic_snapshot_import.is_some()
            || self.neuron_generation_bootstrap.is_some()
            || self.intuition_policy_host.is_some()
            || self.intelligence_product_runner.is_some()
            || self.intelligence_invocation_provider.is_some()
        {
            return Err(AgentdError::Invalid(
                "finite application requires its original writer, fixed profile and AuthBus owners without a canonical execution plane".into(),
            ));
        }
        #[cfg(target_os = "linux")]
        if self.root_learning_inputs.is_some() || self.resident_learning_delivery.is_some() {
            return Err(AgentdError::Invalid(
                "finite application cannot share an original learning owner".into(),
            ));
        }
        let host = self
            .production_writer_host
            .as_ref()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
        if host.writer().owner_agent_id() != &self.identity.agent_id
            || host.spawn_generation() != self.identity.spawn_generation
            || host.writer().checkpoint_fenced()
        {
            return Err(AgentdError::GenerationFenced(
                "finite application writer does not match the live original host".into(),
            ));
        }
        if let Some(notes) = &self.notes_objective {
            notes.validate_host(host)?;
        }
        if let Some(desktop) = &self.desktop_objective {
            desktop.validate_host(host)?;
        }
        if let Some(operations) = &self.production_operations {
            operations.validate_for(self)?;
            let writer = host.writer();
            if writer.authority() != &operations.authority
                || writer.lease_id() != operations.lease_id
                || writer.generation() != operations.lease_generation
            {
                return Err(AgentdError::GenerationFenced(
                    "finite application operation runtime differs from the original writer".into(),
                ));
            }
        }
        Ok(())
    }
    /// The dedicated Notes process uses the current finite-application guards.
    /// Refuse configured services this entry would otherwise silently discard.
    #[cfg(target_os = "linux")]
    pub(crate) fn require_notes_organ_profile(&self) -> Result<(), AgentdError> {
        self.require_finite_application_profile()?;
        if self.notes_objective.is_none()
            || self.desktop_objective.is_some()
            || self.original_notes_seed_only
            || self.dev_memory_owner_file.is_some()
            || self.memory_federation_host_profile != MemoryFederationHostProfile::default()
            || self.notes_ui.is_some()
            || self.notes_thread_tools.is_some()
            || self.desktop_thread_tools.is_some()
            || self.compaction_recovery_runtime.is_some()
            || self.shared_terminal_bootstrap.is_some()
            || self.cell_evidence_bootstrap.is_some()
            || self.native_memory_cell.is_some()
            || self.native_memory_registration.is_some()
            || self.native_memory_process_host.is_some()
            || self.intelligence_physical_host.is_some()
            || self.original_q24_outcome_control.is_some()
            || self.original_q24_completed_history.is_some()
            || self.original_source_close.is_some()
            || self.original_source_capture.is_some()
        {
            return Err(AgentdError::Invalid(
                "Notes Organ requires its dedicated original Notes owners without an App Server or another execution service".into(),
            ));
        }
        Ok(())
    }
}
