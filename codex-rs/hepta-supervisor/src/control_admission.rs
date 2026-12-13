//! Ordinary controls cannot supersede an owned, observed exit awaiting cleanup.

use codex_hepta_contracts::AgentId;

use crate::SupervisorError;
use crate::runtime::AgentSlot;

pub(crate) fn ensure_main_exit_unobserved<P>(
    agent_id: &AgentId,
    slot: &AgentSlot<P>,
) -> Result<(), SupervisorError> {
    if let Some(reason) = &slot.recovery_blocker {
        return Err(SupervisorError::Invalid(format!(
            "agent {agent_id} requires fresh durable recovery before mutation: {reason}"
        )));
    }
    if slot.observed_exit.is_some() || slot.exit_pending_logs.is_some() {
        return Err(SupervisorError::Invalid(format!(
            "agent {agent_id} has an observed main exit awaiting durable cleanup"
        )));
    }
    Ok(())
}
