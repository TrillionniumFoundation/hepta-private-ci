//! Notification recovery for an already authenticated historical execution.

use codex_hepta_infer_core::recovery_contracts::RecoveryExecutionPlan;

use super::journal::ActorJournal;
use super::*;
use crate::control_port::NativeControlPort;

impl AppServerModelDriver {
    /// Drain only the durable Agentd terminal outbox for the original signed
    /// execution. The historical plan has no live dispatch capability. This
    /// method neither reads provider output nor starts a physical operation.
    /// A returned journal record is an observation, not a success certificate;
    /// callers must retain its pending and qualification-loss states.
    pub async fn reconcile_terminal_publication(
        &self,
        writer: &mut dyn NativeControlPort,
        plan: &RecoveryExecutionPlan,
    ) -> Result<NativeRunRecord> {
        let mut journal = ActorJournal(writer);
        let record = read_record(&journal, plan.request_id()).await?;
        require_recovery_identity(self, &record, plan)?;
        let owner = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )?;
        drive_publication(&mut journal, plan.request_id(), &owner).await
    }
}

pub(super) fn require_recovery_identity(
    driver: &AppServerModelDriver,
    record: &NativeRunRecord,
    plan: &RecoveryExecutionPlan,
) -> Result<()> {
    let binding = record
        .execution_binding
        .as_ref()
        .ok_or("terminal actor recovery requires the original signed execution")?;
    if record.terminal_owner.is_none()
        || record.dispatch.is_none()
        || record.owner_abort.is_some()
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
        || record.retirement.is_some()
        || record.request.request_id != plan.request_id()
        || record.request.principal_id != plan.principal_id()
        || record.request.principal_id != driver.config.agent_id.to_string()
        || record.request.worker_generation != driver.config.generation
        || record.request.worker_generation != plan.worker_generation()
        || record.request.model != driver.config.model
        || record.request.model != plan.model_id()
        || binding.authority_epoch != plan.execution_authority_epoch()
        || binding.bundle_digest != plan.bundle_digest()
        || binding.manifest_digest != plan.manifest_digest()
        || binding.quota_lease_digest != plan.quota_lease_digest()
        || binding.resource_lease_digest != plan.resource_lease_digest()
        || binding.output_policy_digest != plan.output_policy_digest()
        || binding.execution_binding_digest != plan.execution_binding_digest()
        || binding.provider_id != plan.provider_id()
        || binding.model_id != plan.model_id()
        || binding.model_digest != plan.model_digest()
        || binding.worker_id != plan.worker_id()
        || binding.worker_generation != plan.worker_generation()
    {
        return Err(
            "terminal actor recovery does not match the original execution identity".into(),
        );
    }
    Ok(())
}
