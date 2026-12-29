//! Close only this attempt's new run when context admission fails.

use super::AgentRunCoordinator;
use super::AgentRunError;
use super::CancellationDisposition;
use super::RunPhase;
use super::RunReceipt;

const CONTEXT_ADMISSION_FAILED: &str = "canonical_context_admission_failed";

/// Both failures remain visible if the new run cannot be closed as expected.
#[derive(Debug)]
pub(crate) struct RunAdmissionFailure<E> {
    pub(crate) source: E,
    pub(crate) cleanup: Option<AgentRunError>,
}

impl AgentRunCoordinator {
    /// Complete a context-admission attempt under the same exclusive borrow as
    /// `start_run`. Only a freshly inserted Admitted record belongs to this
    /// attempt; an idempotently returned record must remain untouched on error.
    /// The supplied time is the successful start's owner-clock sample, so a
    /// subsequent clock failure cannot prevent pre-dispatch cancellation.
    pub(crate) fn complete_context_admission<E>(
        &mut self,
        start_now_ms: u64,
        admitted: &RunReceipt,
        result: Result<RunReceipt, E>,
    ) -> Result<RunReceipt, RunAdmissionFailure<E>> {
        let source = match result {
            Ok(receipt) => return Ok(receipt),
            Err(source) => source,
        };
        let cleanup = (|| {
            if admitted.idempotent {
                return Ok(());
            }
            if admitted.phase != RunPhase::Admitted || admitted.revision != 1 {
                return Err(AgentRunError::InvalidTransition);
            }
            let current = self
                .run(&admitted.run_id)
                .ok_or(AgentRunError::RunNotFound)?;
            // run() reads idempotent=false, exactly as a newly inserted start
            // receipt. Compare the complete record before changing any phase.
            if current != *admitted {
                return Err(AgentRunError::Conflict);
            }
            let (disposition, closed) = self.cancel_run(
                start_now_ms,
                &admitted.run_id,
                admitted.revision,
                CONTEXT_ADMISSION_FAILED,
            )?;
            if !matches!(
                disposition,
                CancellationDisposition::CancelledBeforeDispatch
                    | CancellationDisposition::AlreadyTerminal
            ) || closed.phase != RunPhase::Cancelled
            {
                return Err(AgentRunError::InvalidTransition);
            }
            Ok(())
        })()
        .err();
        Err(RunAdmissionFailure { source, cleanup })
    }
}

#[cfg(test)]
#[path = "lane_b_admission_cleanup_tests.rs"]
mod tests;
