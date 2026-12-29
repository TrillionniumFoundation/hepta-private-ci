//! Reverse only the owning completed unit-weight cohort, with its original meter.
//! This is a smooth coordinate diagnostic; no law/model/quantized-actor gradient.

use super::COHORT_MAX_PUBLIC_GROUPS_V2;
use super::COHORT_MAX_RETAINED_REFERENCES_V2;
use super::COHORT_MAX_SAMPLES_V2;
use super::CohortErrorV2;
use super::CohortFrozenSourceV2;
use super::CohortPartitionAttemptV2;
use super::CohortValuationProgressV2;
use crate::episode_work_meter::WorkMeter;

#[path = "cohort_coordinate_credit_types_v1.rs"]
mod types;
pub use types::CohortCoordinateCreditReceiptV1;
pub use types::CohortCoordinateScopeV1;
pub use types::CohortCotangentQ32V1;
pub use types::CohortCreditBindingV1;
pub use types::CohortCreditStageV1;
pub use types::CohortDoneFeeCreditV1;
pub use types::CohortEdgeCreditAttemptV1;
pub use types::CohortLocalCreditAttemptV1;
pub use types::CohortTerminalCreditAttemptV1;

// Lexical adapters for the EXACT 492e pure helper file and its original tests.
// These names do not create or import any graph progress/receipt/counter.
type RiccatiCotangentQ32V1 = CohortCotangentQ32V1;
type RiccatiGraphCreditErrorV1 = NumericError;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum NumericError {
    Arithmetic,
    Binding,
}
#[path = "riccati_credit_bounds.rs"]
mod bounds;
#[path = "cohort_coordinate_credit_run_v1.rs"]
mod run;
#[path = "cohort_coordinate_credit_terminal_v1.rs"]
mod terminal;
#[path = "cohort_coordinate_credit_walk_v1.rs"]
mod walk;
pub(super) use run::solve;

const ZERO: CohortCotangentQ32V1 = CohortCotangentQ32V1 {
    lower_raw: 0,
    upper_raw: 0,
};
const ONE: CohortCotangentQ32V1 = CohortCotangentQ32V1 {
    lower_raw: 1_i64 << 32,
    upper_raw: 1_i64 << 32,
};
const BINDING_WORK: u64 = 1_024;
const VALIDATE_WORK: u64 = 4_096;
const ALLOCATION_WORK: u64 = 1_024;
const LOCAL_WORK: u64 = 2_048;
const EDGE_WORK: u64 = 512;
const TERMINAL_WORK: u64 = 512;
const FINISH_WORK: u64 = 256;

/// One attempt stays in the same EpisodeCohortV2. Only receipt() denotes success.
#[derive(Debug, Default)]
pub struct CohortCoordinateCreditProgressV1 {
    started: bool,
    in_flight: bool,
    first_error: Option<CohortErrorV2>,
    binding: Option<CohortCreditBindingV1>,
    locals: Vec<CohortLocalCreditAttemptV1>,
    edges: Vec<CohortEdgeCreditAttemptV1>,
    terminals: Vec<CohortTerminalCreditAttemptV1>,
    done_fees: Vec<CohortDoneFeeCreditV1>,
    age_incoming: Vec<CohortCotangentQ32V1>,
    done_incoming: Vec<CohortCotangentQ32V1>,
    post_mean: Vec<Option<CohortCotangentQ32V1>>,
    initial_credit: CohortCotangentQ32V1,
    start_work: u64,
    reported_work: u64,
    derivative_calls: u32,
    edge_scale_calls: u32,
    terminal_scale_calls: u32,
    receipt: Option<CohortCoordinateCreditReceiptV1>,
}
impl CohortCoordinateCreditProgressV1 {
    pub fn started(&self) -> bool {
        self.started
    }
    pub fn first_error(&self) -> Option<CohortErrorV2> {
        self.first_error.or(if self.in_flight {
            Some(CohortErrorV2::Unwound)
        } else {
            None
        })
    }
    pub fn binding(&self) -> Option<CohortCreditBindingV1> {
        self.binding
    }
    pub fn local_attempts(&self) -> &[CohortLocalCreditAttemptV1] {
        &self.locals
    }
    pub fn edge_attempts(&self) -> &[CohortEdgeCreditAttemptV1] {
        &self.edges
    }
    pub fn terminal_attempts(&self) -> &[CohortTerminalCreditAttemptV1] {
        &self.terminals
    }
    pub fn done_fee_credits(&self) -> &[CohortDoneFeeCreditV1] {
        &self.done_fees
    }
    pub fn retained_initial_cost_credit(&self) -> CohortCotangentQ32V1 {
        self.initial_credit
    }
    pub fn logical_numeric_calls(&self) -> (u32, u32, u32) {
        (
            self.derivative_calls,
            self.edge_scale_calls,
            self.terminal_scale_calls,
        )
    }
    /// The episode counter is authoritative if an unwind interrupted this mirror.
    pub fn observed_work_range(&self) -> (u64, u64) {
        (self.start_work, self.reported_work)
    }
    pub fn receipt(&self) -> Option<&CohortCoordinateCreditReceiptV1> {
        self.receipt.as_ref()
    }
}

fn numeric<T>(value: Result<T, NumericError>) -> Result<T, CohortErrorV2> {
    value.map_err(|error| match error {
        NumericError::Arithmetic => CohortErrorV2::Arithmetic,
        NumericError::Binding => CohortErrorV2::CoordinateCreditBinding,
    })
}
fn negate(value: CohortCotangentQ32V1) -> Result<CohortCotangentQ32V1, CohortErrorV2> {
    numeric(bounds::interval(
        -i128::from(value.upper_raw),
        -i128::from(value.lower_raw),
    ))
}
fn prepay(
    out: &mut CohortCoordinateCreditProgressV1,
    meter: &mut dyn WorkMeter,
    work: &mut u64,
    units: u64,
) -> Result<(), CohortErrorV2> {
    let result = super::charge(meter, work, units);
    out.reported_work = *work;
    result
}
fn check_room(retained: u64, additional: u64) -> Result<(), CohortErrorV2> {
    if retained
        .checked_add(additional)
        .ok_or(CohortErrorV2::Arithmetic)?
        > COHORT_MAX_RETAINED_REFERENCES_V2
    {
        return Err(CohortErrorV2::Shape);
    }
    Ok(())
}
fn retained_one(retained: &mut u64) -> Result<(), CohortErrorV2> {
    *retained = retained.checked_add(1).ok_or(CohortErrorV2::Arithmetic)?;
    Ok(())
}
fn checked_units(base: u64, count: usize, each: u64) -> Result<u64, CohortErrorV2> {
    let count = u64::try_from(count).map_err(|_| CohortErrorV2::Arithmetic)?;
    count
        .checked_mul(each)
        .and_then(|units| units.checked_add(base))
        .ok_or(CohortErrorV2::Arithmetic)
}
fn checkpoint(meter: &mut dyn WorkMeter, work: u64) -> Result<(), CohortErrorV2> {
    super::checkpoint(meter, work)
}

#[cfg(test)]
#[path = "cohort_coordinate_credit_tests.rs"]
pub(super) mod tests;

#[cfg(test)]
#[path = "cohort_coordinate_credit_structure_tests.rs"]
mod structure_tests;
