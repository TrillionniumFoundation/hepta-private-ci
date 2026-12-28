//! A read-only admission path for newly registered, never-started owners.

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::FleetRegistry;

use crate::SupervisorError;

/// Every successful check reads current files; absence is never cached.
/// A changed or nonempty owner must use the complete recovery sequence.
pub(crate) fn is_new_empty_owner(
    registry: &FleetRegistry,
    agent_id: &AgentId,
    admitted: &AgentRecord,
) -> Result<bool, SupervisorError> {
    let current = registry.load_agent(agent_id)?;
    if current != *admitted
        || current.lifecycle.lifecycle != AgentLifecycle::Stopped
        || current.lifecycle.generation != 0
        || current.release_state.generation != 0
        || current.release_state.current.is_some()
        || current.release_state.previous.is_some()
    {
        return Ok(false);
    }
    let run_root = current.layout.run_root();
    if !matches!(crate::legacy_process_exit_witness::read(run_root), Ok(None)) {
        return Ok(false);
    }
    #[cfg(unix)]
    if !matches!(crate::process_exit_witness::read(run_root), Ok(None)) {
        return Ok(false);
    }
    #[cfg(unix)]
    if !matches!(crate::process_launch_witness::read(run_root), Ok(None)) {
        return Ok(false);
    }
    #[cfg(unix)]
    if !matches!(crate::process_absence_witness::read(run_root), Ok(None)) {
        return Ok(false);
    }
    // Lease errors belong to the original process-fault path, which must still
    // hydrate durable fences. They never qualify as an empty owner.
    if !matches!(crate::lease::read_lease(run_root), Ok(None))
        || !matches!(
            crate::lease::read_matrix_lease(current.layout.matrixd_process_lease()),
            Ok(None)
        )
    {
        return Ok(false);
    }
    if crate::control_intent::is_present(run_root)
        .map_err(|error| SupervisorError::Invalid(error.to_string()))?
        || crate::restart_journal::restart_record_is_present(run_root)?
        || crate::release_transaction::read_release_transaction(run_root)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
            .is_some()
        || crate::signed_intent::read_intent(run_root)
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
            .is_some()
    {
        return Ok(false);
    }
    // Without an intent the original path does not inspect a directive. Keep
    // that error classification by using the original path on any non-absence.
    Ok(matches!(
        crate::signed_intent::read_recovery_directive(run_root),
        Ok(None)
    ))
}
