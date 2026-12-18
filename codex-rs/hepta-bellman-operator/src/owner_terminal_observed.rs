//! Observations from one real owner-fit attempt, including ordinary failures.
//! The interval ends when the underlying Result is captured. It excludes receipt
//! publication and any earlier freeze/source acquisition. Memory is unobserved.

use std::error::Error;
use std::fmt;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::FrozenTerminalCellV1;
use super::TerminalCellError;
use crate::LearnedOperatorError;
use crate::StrictLearnedOperatorError;
use crate::TabularOperatorArtifactV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use crate::learned::progress::TabularFitProgressV1;
use crate::learned_strict::fit_tabular_operator_strict_tracked_v1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TerminalCellFitWorkV1 {
    artifact_id: StableId,
    dataset_digest: Digest32,
    generation: Generation,
    required_units: Option<u64>,
    completed_sample_units: u64,
    completed_cell_units: u64,
    elapsed: Duration,
    peak_working_bytes: Option<u64>,
}

#[derive(Debug)]
pub struct TerminalCellFitAttemptV1 {
    outcome: Result<TabularOperatorArtifactV1, TerminalCellError>,
    work: TerminalCellFitWorkV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TerminalCellFitCostErrorV1 {
    MemoryUnobserved,
    ElapsedOverflow,
}

impl fmt::Display for TerminalCellFitCostErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl Error for TerminalCellFitCostErrorV1 {}

impl TerminalCellFitAttemptV1 {
    /// Retain both the original error/artifact and this attempt's observation.
    pub fn into_parts(
        self,
    ) -> (
        Result<TabularOperatorArtifactV1, TerminalCellError>,
        TerminalCellFitWorkV1,
    ) {
        (self.outcome, self.work)
    }
}

impl TerminalCellFitWorkV1 {
    pub fn artifact_id(&self) -> &StableId {
        &self.artifact_id
    }
    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset_digest
    }
    pub fn generation(&self) -> Generation {
        self.generation
    }
    /// Full successful loop units; None denotes checked arithmetic overflow.
    pub fn required_units(&self) -> Option<u64> {
        self.required_units
    }
    pub fn completed_sample_units(&self) -> u64 {
        self.completed_sample_units
    }
    pub fn completed_cell_units(&self) -> u64 {
        self.completed_cell_units
    }
    pub fn elapsed(&self) -> Duration {
        self.elapsed
    }
    /// Round upward when comparing the measured interval with a microsecond cap.
    pub fn elapsed_micros_ceil(&self) -> Result<u64, TerminalCellFitCostErrorV1> {
        let nanos = self.elapsed.as_nanos();
        u64::try_from(nanos.div_ceil(1_000))
            .map_err(|_| TerminalCellFitCostErrorV1::ElapsedOverflow)
    }
    /// No CellUpdate cost admission may reinterpret an absent observation as zero.
    /// A future observer needs a separately reviewed working-set definition.
    pub fn require_cell_update_memory(&self) -> Result<u64, TerminalCellFitCostErrorV1> {
        self.peak_working_bytes
            .ok_or(TerminalCellFitCostErrorV1::MemoryUnobserved)
    }
}

impl FrozenTerminalCellV1 {
    /// Observe one controlled fit. Panics, process death and allocator aborts are
    /// not ordinary Result failures and require the external owner's evidence.
    pub fn fit_observed_v3(
        self,
        owner: &LedgerWriter,
        now: u64,
        control: &WorkControlV1,
    ) -> TerminalCellFitAttemptV1 {
        let started = Instant::now();
        let artifact_id = self.plan.artifact_id.clone();
        let dataset_digest = self.dataset.snapshot.dataset_digest;
        let generation = self.plan.generation;
        let required_units = self
            .plan
            .sensor_ids
            .len()
            .checked_mul(self.plan.action_ids.len())
            .and_then(|cells| self.plan.samples.len().checked_add(cells))
            .and_then(|work| u64::try_from(work).ok());
        let mut progress = TabularFitProgressV1::default();
        let outcome = (|| {
            let work_error = |error| {
                TerminalCellError::Fit(StrictLearnedOperatorError::Learned(
                    LearnedOperatorError::WorkControl(error),
                ))
            };
            control.checkpoint(0).map_err(work_error)?;
            if now < self.frozen_at {
                return Err(TerminalCellError::Unsupported("fit predates dataset freeze"));
            }
            let required = required_units
                .ok_or(TerminalCellError::Unsupported("fit work overflow"))?;
            if required > control.max_operations() {
                return Err(work_error(WorkControlError::OperationBudgetExceeded));
            }
            owner.revalidate_dataset_snapshot(&self.dataset, now)?;
            control.checkpoint(0).map_err(work_error)?;
            let artifact =
                fit_tabular_operator_strict_tracked_v1(self.plan, control, &mut progress)
                    .map_err(TerminalCellError::Fit)?;
            owner.revalidate_dataset_snapshot(&self.dataset, now)?;
            control.checkpoint(required).map_err(work_error)?;
            Ok(artifact)
        })();
        let elapsed = started.elapsed();
        TerminalCellFitAttemptV1 {
            outcome,
            work: TerminalCellFitWorkV1 {
                artifact_id,
                dataset_digest,
                generation,
                required_units,
                completed_sample_units: progress.completed_sample_units,
                completed_cell_units: progress.completed_cell_units,
                elapsed,
                peak_working_bytes: None,
            },
        }
    }
}
