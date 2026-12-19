//! Additive cooperative control for the existing owner-derived terminal fit.
//!
//! This consumes the private frozen plan; no caller-supplied samples or artifact
//! can replace it. Work units are completed sample and output-cell iterations,
//! not CPU instructions. Sorting, ledger checks and hashing are checked at their
//! surrounding boundaries; this is not preemptive execution or a memory meter.

use codex_hepta_learning_ledger::LedgerWriter;

use super::FrozenTerminalCellV1;
use super::TerminalCellError;
use crate::LearnedOperatorError;
use crate::StrictLearnedOperatorError;
use crate::TabularOperatorArtifactV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::fit_tabular_operator_strict_controlled_v3;

impl FrozenTerminalCellV1 {
    /// Fit the actual frozen owner plan under a live, nonrenewed work control.
    ///
    /// Successful work is N sample iterations plus S*A output-cell iterations.
    /// A known insufficient operation budget rejects before owner traversal or
    /// fitting. The final check includes artifact construction and revalidation.
    /// The caller's signed-evidence time is distinct from the control's Instant.
    /// Neither this method nor its artifact reports an unmeasured memory value.
    pub fn fit_controlled_v2(
        self,
        owner: &LedgerWriter,
        now: u64,
        control: &WorkControlV1,
    ) -> Result<TabularOperatorArtifactV1, TerminalCellError> {
        let work_error = |error| {
            TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                LearnedOperatorError::WorkControl(error),
            ))
        };
        control.checkpoint(0).map_err(work_error)?;
        if now < self.frozen_at {
            return Err(TerminalCellError::Unsupported("fit predates dataset freeze"));
        }
        let required_operations = self
            .plan
            .sensor_ids
            .len()
            .checked_mul(self.plan.action_ids.len())
            .and_then(|cells| self.plan.samples.len().checked_add(cells))
            .and_then(|work| u64::try_from(work).ok())
            .ok_or(TerminalCellError::Unsupported("fit work overflow"))?;
        if required_operations > control.max_operations() {
            return Err(work_error(WorkControlError::OperationBudgetExceeded));
        }
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        control.checkpoint(0).map_err(work_error)?;
        let artifact = fit_tabular_operator_strict_controlled_v3(self.plan, control)
            .map_err(TerminalCellError::Fit)?;
        owner.revalidate_dataset_snapshot(&self.dataset, now)?;
        control.checkpoint(required_operations).map_err(work_error)?;
        Ok(artifact)
    }
}
