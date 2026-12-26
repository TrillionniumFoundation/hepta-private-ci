//! Final admission for the explicitly installed checkpointed composition.

use super::*;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1 as CheckpointedRunStartRecordV1;

/// This installation is an in-process owner operation, never a wire request.
impl AgentdState {
    /// Install the distinct checkpointed composition before its first admission
    /// or ready-state reconciliation. Existing default owner configuration stays separate.
    #[cfg(test)]
    pub fn install_checkpointed_canonical_intelligence(
        &self,
        runner: Arc<crate::AgentdIntelligenceProductRunnerV1>,
        provider: Arc<dyn crate::AgentdCheckpointedIntelligenceInvocationProviderV1>,
    ) -> Result<(), AgentdError> {
        self.require_checkpointed_intelligence_configuration()?;
        let host = self.checkpointed_objective_runtime.get().ok_or_else(|| {
            AgentdError::Invalid("checkpointed objective owner is not configured".to_string())
        })?;
        host.install_canonical_intelligence(self, runner, provider)
    }

    pub(crate) fn require_checkpointed_intelligence_configuration(
        &self,
    ) -> Result<(), AgentdError> {
        self.require_intuition_host_configuration()?;
        if self.objective_runtime.get().is_some()
            || self.intelligence_product.get().is_some()
            || self.intelligence_invocation.get().is_some()
            || self.intuition_policy.get().is_some()
            || self.physical_runtime.get().is_some()
            || self.objective_input_owner.get().is_some()
            || self.predecision_input_owner.get().is_some()
            || self.cell_learning_observation_owner.get().is_some()
            || self.circuit_task.get().is_some()
            || self.circuit_task_invocation.get().is_some()
        {
            return Err(AgentdError::Invalid(
                "checkpointed canonical composition cannot replace configured default product owners"
                    .to_string(),
            ));
        }
        Ok(())
    }

    pub(crate) fn admit_checkpointed_canonical_prepared(
        &self,
        record: &CheckpointedRunStartRecordV1,
        prepared: &crate::PreparedAgentdIntelligenceRunV1,
        context: &crate::AgentdCheckpointedIntelligenceInvocationContextV1,
    ) -> Result<RunReceipt, AgentdError> {
        self.require_checkpointed_intelligence_configuration()?;
        context.require_record(record)?;
        context.require_host(self.identity())?;
        let authentication_projection =
            crate::checkpointed_objective_host::runtime_projection(record)?;
        let now_ms = self.require_current_run_start(&authentication_projection)?;
        prepared
            .require_checkpointed_run_start(record)
            .map_err(preparation_error)?;
        let final_now_ms = self.require_current_run_start(&authentication_projection)?;
        self.require_checkpointed_intelligence_configuration()?;
        // Lifecycle refresh already orders these locks runtime -> runs. Hold
        // the same order, then read owners without refresh or State reentry.
        let runtime = self.runtime.lock().map_err(poisoned_state)?;
        let mut runs = self.runs.lock().map_err(poisoned_state)?;
        let current_now_ms =
            self.require_checkpointed_current_after_wait(&authentication_projection, &runtime)?;
        // The original deadline, proof and retained root are rechecked after
        // the coordinator wait. The typed checkpointed record is the admission input.
        context.require_record(record)?;
        context.require_host(self.identity())?;
        let receipt = prepared
            .admit_revalidated_checkpointed_run_start(
                &mut runs,
                record,
                now_ms.max(final_now_ms).max(current_now_ms),
            )
            .map_err(preparation_error)?;
        drop(runtime);
        self.track_intelligence_receipt(&receipt);
        Ok(receipt)
    }

    /// Recheck the checked record's current owners after the coordinator wait.
    /// The caller holds runtime then runs. This path performs no State refresh,
    /// fencing mutation, or recursive acquisition of either mutex.
    fn require_checkpointed_current_after_wait(
        &self,
        record: &RunStartRecordV1,
        runtime: &RuntimeState,
    ) -> Result<u64, AgentdError> {
        let current = self
            .registry
            .load_agent(&self.identity.agent_id)
            .map_err(|_| {
                AgentdError::GenerationFenced(
                    "checkpointed final Fleet record is unavailable or invalid".to_string(),
                )
            })?;
        if current.layout.home_root() != self.identity.home_root
            || current.layout.run_root() != self.identity.run_root
            || current.layout.cognitive_root() != self.identity.layout.cognitive_root()
            || current.layout.automation_root() != self.identity.layout.automation_root()
            || current.manifest.workspace.as_path() != self.identity.workspace
            || current.manifest.resources != self.identity.resources
        {
            return Err(AgentdError::GenerationFenced(
                "checkpointed final Fleet roots or resources changed".to_string(),
            ));
        }
        if current.lifecycle.lifecycle != AgentLifecycle::Running
            || self.identity.spawn_generation.checked_add(/*rhs*/ 1)
                != Some(current.lifecycle.generation)
            || current.lifecycle.generation != record.snapshot.generation
            || current.lifecycle.generation != runtime.current_generation
            || record.snapshot.fence_digest.to_string()
                != objective_run_fence(&self.identity, current.lifecycle.generation)
        {
            return Err(AgentdError::GenerationFenced(
                "checkpointed final Fleet generation or fence is not current".to_string(),
            ));
        }
        // Checkpointed host submit already requires ordinary automation readiness,
        // including App Server. Do not weaken it to a cached generation alone.
        if runtime.lifecycle != AgentLifecycle::Running
            || !runtime.app_server_ready
            || !runtime.critical_stores_ready
            || !runtime.revocation_ready
            || !runtime.required_ports_ready
            || !runtime.admission_open
            || runtime.fenced
            || self.episodic_import_unresolved.load(Ordering::Acquire)
        {
            return Err(AgentdError::GenerationFenced(
                "checkpointed final runtime admission is unavailable".to_string(),
            ));
        }

        // These existing owner readers take no Agentd State mutex. In
        // particular, do not call require_current_run_start/refresh_generation:
        // a draining refresh needs the runs lock held by this caller.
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
        let now_micros = crate::intelligence_run_start::require_original_run_start_time(record)
            .map_err(preparation_error)?;
        let now_ms = now_micros / 1_000;
        message
            .authenticate(
                &issuer,
                objective_run_scope(&self.identity),
                authentication.signed_body_digest,
                now_ms,
            )
            .map_err(|error| {
                AgentdError::Invalid(format!(
                    "checkpointed final authentication is not current: {error}"
                ))
            })?;
        Ok(now_ms)
    }
}

fn preparation_error(error: crate::AgentdIntelligenceProductError) -> AgentdError {
    AgentdError::Protocol(format!("checkpointed canonical admission failed: {error}"))
}

#[cfg(test)]
#[path = "state_checkpointed_intelligence_tests.rs"]
mod tests;
