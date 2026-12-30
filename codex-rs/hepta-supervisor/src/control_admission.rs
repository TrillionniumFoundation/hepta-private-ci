//! Ordinary controls cannot supersede an owned, observed exit awaiting cleanup.

use codex_hepta_contracts::AgentId;

use crate::SupervisorError;
use crate::runtime::AgentSlot;

pub(crate) fn ensure_main_exit_unobserved<P>(
    agent_id: &AgentId,
    slot: &AgentSlot<P>,
) -> Result<(), SupervisorError> {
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
