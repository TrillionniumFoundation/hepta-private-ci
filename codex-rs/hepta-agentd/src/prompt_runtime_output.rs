//! Revalidate output from one already recorded physical provider dispatch.
use super::AgentdPromptRuntimeOwner;
use super::PromptRuntimeAttachmentV1;
use super::PromptRuntimeDispatchRecordV1;
use super::PromptRuntimeHostError;
use super::dispatch_key;
use super::host_error;

impl AgentdPromptRuntimeOwner {
    pub(super) fn prepare_output(
        &self,
        record: PromptRuntimeDispatchRecordV1,
    ) -> Result<Option<PromptRuntimeAttachmentV1>, PromptRuntimeHostError> {
        self.ensure_available().map_err(host_error)?;
        record.validate().map_err(|error| {
            PromptRuntimeHostError::new("agentd_prompt_runtime_output_invalid", error.to_string())
        })?;
        let state = self.state.lock().map_err(|_| {
            PromptRuntimeHostError::new(
                "agentd_prompt_runtime_state_poisoned",
                "Agentd prompt runtime state lock is poisoned",
            )
        })?;
        // Recheck under the same lock as persist/poison publication. The
        // pre-lock check alone cannot protect a waiter from uncertain sync.
        self.ensure_available().map_err(host_error)?;
        if state.dispatch_records.get(&record.attempt_id) != Some(&record) {
            return Err(PromptRuntimeHostError::new(
                "agentd_prompt_runtime_output_binding_mismatch",
                "output has no matching exact owner dispatch",
            ));
        }
        if state.terminal_records.contains_key(&record.attempt_id) {
            return Err(PromptRuntimeHostError::pending_owner_recheck(
                "agentd_prompt_runtime_output_terminal",
                "output cannot resume an attempt with a terminal observation",
            ));
        }
        Ok(state.staged.get(&dispatch_key(&record)).cloned())
    }
}
