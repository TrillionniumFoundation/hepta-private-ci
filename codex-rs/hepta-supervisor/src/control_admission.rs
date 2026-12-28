//! Ordinary controls cannot supersede an owned, observed exit awaiting cleanup.

use codex_hepta_contracts::AgentId;

use crate::SupervisorError;
use crate::runtime::AgentSlot;

pub(crate) fn require_exit_recovery_settled<P>(
    agent_id: &AgentId,
    slot: &AgentSlot<P>,
) -> Result<(), SupervisorError> {
    if slot.exit_recovery_quarantined {
        return Err(SupervisorError::CorruptLease(format!(
            "agent {agent_id} has a quarantined exit recovery awaiting exact settlement"
        )));
    }
    Ok(())
}

pub(crate) fn ensure_main_exit_unobserved<P>(
    agent_id: &AgentId,
    slot: &AgentSlot<P>,
) -> Result<(), SupervisorError> {
    #[cfg(not(unix))]
    require_exit_recovery_settled(agent_id, slot)?;
    #[cfg(unix)]
    crate::process_exit_settlement::require_no_pending_exit(agent_id, slot)?;
    #[cfg(not(unix))]
    if slot.observed_exit.is_some() {
        return Err(SupervisorError::Invalid(format!(
            "agent {agent_id} has an observed main exit awaiting durable cleanup"
        )));
    }
    Ok(())
}
