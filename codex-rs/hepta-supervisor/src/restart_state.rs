use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentRecord;
use codex_hepta_fleet::ReleaseId;

use crate::ProcessDriver;
use crate::Supervisor;
use crate::SupervisorError;
use crate::restart_journal::DurableRestartWindow;
use crate::restart_journal::RestartBudgetJournal;
use crate::restart_journal::read_restart_journal;
use crate::restart_journal::restore_window;
use crate::restart_journal::unix_millis_now;
use crate::restart_journal::write_restart_journal;
use crate::restart_policy::clear_restart_budget;
use crate::runtime::AgentSlot;

impl<D: ProcessDriver> Supervisor<D> {
    pub(crate) fn persist_restart_budget(
        &self,
        agent_id: &AgentId,
        slot: &AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        let release_id = slot
            .active_release
            .as_ref()
            .map(|release| release.release_id().clone())
            .ok_or_else(|| {
                SupervisorError::Invalid(format!(
                    "agent {agent_id} has restart state without an active release"
                ))
            })?;
        self.persist_restart_budget_for_release(agent_id, slot, release_id)
    }

    pub(crate) fn restore_matrix_restart_budget(
        &self,
        agent_id: &AgentId,
        slot: &mut AgentSlot<D::Process>,
        record: &AgentRecord,
        now: Instant,
    ) -> Result<(), SupervisorError> {
        let Some(journal) = read_restart_journal(record.layout.run_root())? else {
            return Ok(());
        };
        if journal.agent_id != *agent_id {
            return Err(SupervisorError::CorruptLease(format!(
                "restart budget journal belongs to {} instead of {agent_id}",
                journal.agent_id
            )));
        }
        let Some(release_id) = slot
            .active_release
            .as_ref()
            .map(|release| release.release_id().clone())
        else {
            reset_matrix_restart_budget(slot);
            return Ok(());
        };
        if journal.release_id != release_id {
            reset_matrix_restart_budget(slot);
            return self.persist_restart_budget_for_release(agent_id, slot, release_id);
        }

        let now_unix_millis = unix_millis_now()?;
        let (matrix_attempts, matrix_started, matrix_wall, matrix_exhausted) =
            restore_window(&journal.matrix, now, now_unix_millis);
        // The companion journal has no retry deadline. Reuse the same fallible
        // calculator and cap as the live restart policy. Calculate before
        // changing the slot so a native boundary failure cannot partially restore it.
        let matrix_retry_at = if matrix_attempts > 0 && !matrix_exhausted {
            let delay = crate::restart_budget::backoff_for(
                matrix_attempts,
                crate::restart_policy::RESTART_BACKOFF_MIN,
            )
            .map_err(|error| SupervisorError::Invalid(error.to_string()))?
            .min(crate::restart_policy::RESTART_BACKOFF_MAX);
            Some(crate::runtime::deadline(now, delay)?)
        } else {
            None
        };
        // The main process is restored separately by its canonical budget owner.
        slot.matrix.restart_attempt = matrix_attempts;
        slot.matrix.restart_window_started_at = matrix_started;
        slot.matrix.restart_window_started_unix_millis = matrix_wall;
        slot.matrix.retry_at = matrix_retry_at;
        slot.matrix.restart_after_exit = false;
        slot.matrix.restart_exhausted = matrix_exhausted;
        slot.matrix.configured = slot
            .active_release
            .as_ref()
            .is_some_and(|release| release.matrixd_command().is_some());
        slot.matrix.degraded = slot.matrix.configured && matrix_exhausted;
        slot.matrix.last_error = slot
            .matrix
            .degraded
            .then(|| "Matrix restart budget exhausted during recovery".to_string());

        let normalized_matrix = DurableRestartWindow {
            attempts: matrix_attempts,
            window_started_unix_millis: matrix_wall,
        };
        if normalized_matrix != journal.matrix {
            self.persist_restart_budget_for_release(agent_id, slot, release_id)?;
        }
        Ok(())
    }

    fn persist_restart_budget_for_release(
        &self,
        agent_id: &AgentId,
        slot: &AgentSlot<D::Process>,
        release_id: ReleaseId,
    ) -> Result<(), SupervisorError> {
        let record = self.record(agent_id)?;
        let journal = RestartBudgetJournal::new(
            agent_id.clone(),
            release_id,
            // Main-process attempts and pending intent are owned by the
            // canonical restart-budget port, not this Matrix projection.
            DurableRestartWindow::empty(),
            DurableRestartWindow {
                attempts: slot.matrix.restart_attempt,
                window_started_unix_millis: slot.matrix.restart_window_started_unix_millis,
            },
        )?;
        write_restart_journal(record.layout.run_root(), &journal)
    }
}

fn reset_matrix_restart_budget<P>(slot: &mut AgentSlot<P>) {
    clear_restart_budget(
        &mut slot.matrix.restart_attempt,
        &mut slot.matrix.restart_window_started_at,
    );
    slot.matrix.restart_window_started_unix_millis = None;
    slot.matrix.retry_at = None;
    slot.matrix.restart_after_exit = false;
    slot.matrix.restart_exhausted = false;
}
