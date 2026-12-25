use super::AgentdState;
use super::poisoned_state;
use crate::AgentdError;

/// Read-only lifecycle facts observed under one lock for rejection assertions.
pub(crate) struct RunStateSnapshot {
    pub(crate) active_run_count: usize,
    pub(crate) contains_run: bool,
}

impl AgentdState {
    pub(crate) fn run_state_snapshot(&self, run_id: &str) -> Result<RunStateSnapshot, AgentdError> {
        let runs = self.runs.lock().map_err(poisoned_state)?;
        Ok(RunStateSnapshot {
            active_run_count: runs.active_run_count(),
            contains_run: runs.run(run_id).is_some(),
        })
    }
}
