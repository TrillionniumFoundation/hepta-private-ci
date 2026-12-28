//! Trusted finite application profiles retain the current RunStart owners.
use super::*;

impl AgentdState {
    pub(crate) fn finite_application_enabled(&self) -> bool {
        self.notes_objective.get().is_some() || self.desktop_objective.get().is_some()
    }

    pub(crate) fn require_finite_application_configuration(&self) -> Result<(), AgentdError> {
        if self.notes_objective.get().is_some() == self.desktop_objective.get().is_some()
            || self.intuition_policy.get().is_some()
            || self.intelligence_product.get().is_some()
            || self.intelligence_invocation.get().is_some()
        {
            return Err(AgentdError::Invalid(
                "finite application requires exactly its dedicated execution profile".into(),
            ));
        }
        let host = self
            .production_operations
            .get()
            .ok_or(AgentdError::CognitiveWriteRuntimeUnavailable)?;
        if host.writer().owner_agent_id() != &self.identity.agent_id
            || host.spawn_generation() != self.identity.spawn_generation
            || host.writer().checkpoint_fenced()
        {
            return Err(AgentdError::GenerationFenced(
                "finite application writer is not the original live owner".into(),
            ));
        }
        if let Some(notes) = self.notes_objective.get() {
            notes.validate_host(host)?;
        }
        if let Some(desktop) = self.desktop_objective.get() {
            desktop.validate_host(host)?;
        }
        Ok(())
    }

    pub(crate) fn start_finite_application_run_start(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<RunReceipt, AgentdError> {
        self.require_finite_application_configuration()?;
        let profile = self
            .notes_objective
            .get()
            .map(|value| value.profile_digest)
            .or_else(|| {
                self.desktop_objective
                    .get()
                    .map(|value| value.profile_digest)
            });
        if profile != Some(record.admission.profile_digest) {
            return Err(AgentdError::Invalid(
                "finite application RunStart has a different frozen profile".into(),
            ));
        }
        // Retain the same current Fleet/AuthBus admission and original microsecond
        // deadline. No external owner lock is acquired while holding runs.
        let first_now = self.require_current_policy_run_start(record)?;
        let second_now = self.require_current_policy_run_start(record)?;
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let now_ms = Self::finite_time_after_run_lock(record, first_now.max(second_now))?;
        let receipt = runs
            .start_revalidated_run_start(now_ms, record)
            .map_err(run_error)?;
        self.track_intelligence_receipt(&receipt);
        Ok(receipt)
    }

    pub(super) fn finite_time_after_run_lock(
        record: &RunStartRecordV1,
        previous_ms: u64,
    ) -> Result<u64, AgentdError> {
        let micros = crate::intelligence_run_start::require_original_run_start_time(record)
            .map_err(|error| match error {
                crate::AgentdIntelligenceProductError::TimedOut => {
                    run_error(AgentRunError::InvalidDeadline)
                }
                source => AgentdError::Protocol(format!("original RunStart deadline: {source}")),
            })?;
        if micros / 1_000 < previous_ms {
            return Err(AgentdError::Protocol(
                "original RunStart clock moved backwards".into(),
            ));
        }
        Ok(micros / 1_000)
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
}
