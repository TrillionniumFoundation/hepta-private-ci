//! Exhaustive D=2 calibrated-policy enumeration for one declared finite task.
//! Conditional guarantees are not calibration evidence or Cell execution authority.
use std::error::Error;
use std::fmt;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::MomentNduError;
use crate::MomentNduParametersV1;
use crate::ResearchMomentTaskV1;
use crate::ResearchOccupancyBindingsV1;
use crate::ResearchOccupancyErrorV1;
use crate::ResearchOccupancyRadiusV1;
use crate::ResearchOccupancyResultV1;
use crate::StochasticFiniteNduErrorV1;
use crate::WorkControlError;
use crate::WorkControlV1;

/// Additional error outside the already-enclosed numerical and joint-law terms.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum ResearchHistoryExtraErrorV1 {
    DeclaredUpper(f64),
    Unknown,
}

/// All arrays describe one first action; padding must be canonical Known(0)/0.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchHistoryModelV1 {
    /// joint[old latent][next latent][visible observation].
    pub joint: [[[u64; 4]; 4]; 4],
    pub first_radii: [ResearchOccupancyRadiusV1; 4],
    /// second_radii[visible observation][second action][next latent].
    pub second_radii: [[[ResearchOccupancyRadiusV1; 4]; 4]; 4],
}

/// Caller declarations, validated during solve; no calibration authenticity is inferred.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchHistoryCalibrationV1 {
    pub latent_states: u8,
    pub probability_bits: u8,
    pub radius_bits: u8,
    /// The SAME initial belief and initial-law error apply to every first action.
    pub initial: [u64; 4],
    pub initial_radius: ResearchOccupancyRadiusV1,
    pub actions: Vec<ResearchHistoryModelV1>,
    pub bindings: ResearchOccupancyBindingsV1,
    pub extra_error: ResearchHistoryExtraErrorV1,
}

/// One complete visible policy and its own value/error; coordinates are never mixed.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchHistoryPolicyBoundV1 {
    pub ordinal: usize,
    pub first_action: u8,
    /// Includes every real history of every first action. Unselected rows use action0.
    pub second_actions: [[u8; 4]; 4],
    pub model_value_interval_f64: [f64; 2],
    pub conditional_value_interval_f64: [f64; 2],
    /// Exact e only, without the common initial-law term; denominator is Q^2 R.
    pub uncapped_occupancy_error_ratio: [u64; 2],
    /// Its raw numerator is delta_b+e, NOT e; its ratio has the single path cap.
    pub path_radius: ResearchOccupancyResultV1,
    pub total_error_upper_f64: f64,
}

/// Semantic work units, not CPU instructions or measured end-to-end cost.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct ResearchHistoryEnumerationWorkV1 {
    /// Actual shared numerical/outer checkpoints plus successful conservative reservations.
    pub budgeted_operations: u64,
    pub scope_reserved_operations: u64,
    pub occupancy_reserved_operations: u64,
    pub occupancy_successful_steps: u64,
    pub scope_calls_started: u64,
    pub scope_calls_completed: u64,
    pub occupancy_calls_started: u64,
    pub occupancy_calls_completed: u64,
    pub mathematical_backups_started: u64,
    pub mathematical_backups_completed: u64,
    pub point_calls_started: u64,
    pub point_calls_completed: u64,
    pub enclosure_calls_started: u64,
    pub enclosure_calls_completed: u64,
}

/// Every retained row is a complete policy for the same task and common declarations.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchCalibratedHistoryPlanV1 {
    pub task_identity: Digest32,
    pub calibration_input_identity: Digest32,
    pub parameters: MomentNduParametersV1,
    pub policies: Vec<ResearchHistoryPolicyBoundV1>,
    pub selected_ordinal: usize,
    pub selected_lower_bound_f64: f64,
    pub global_upper_bound_f64: f64,
    pub regret_upper_bound_f64: f64,
    pub common_extra_error: ResearchHistoryExtraErrorV1,
    pub work: ResearchHistoryEnumerationWorkV1,
    pub planning_elapsed: Duration,
    pub physical_calibration_verified: Option<bool>,
    pub full_host_cost: Option<f64>,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ResearchCalibratedHistoryErrorV1 {
    InvalidInput(&'static str),
    Arithmetic,
    Moment(StochasticFiniteNduErrorV1),
    Backup(MomentNduError),
    Occupancy(ResearchOccupancyErrorV1),
    WorkControl(WorkControlError),
}

/// Failure preserves work diagnostics and never returns a partially enumerated policy set.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchCalibratedHistoryFailureV1 {
    pub error: ResearchCalibratedHistoryErrorV1,
    pub work: ResearchHistoryEnumerationWorkV1,
    pub planning_elapsed: Duration,
}
impl fmt::Display for ResearchCalibratedHistoryFailureV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{:?}", self.error)
    }
}
impl Error for ResearchCalibratedHistoryFailureV1 {}
type E = ResearchCalibratedHistoryErrorV1;

struct Budget<'a> {
    control: &'a WorkControlV1,
    work: ResearchHistoryEnumerationWorkV1,
}
impl Budget<'_> {
    fn reserve(&mut self, units: u64) -> Result<(), E> {
        let next = self.work.budgeted_operations.checked_add(units).ok_or(E::Arithmetic)?;
        self.control.checkpoint(next).map_err(E::WorkControl)?;
        self.work.budgeted_operations = next;
        Ok(())
    }
    fn step(&mut self) -> Result<(), E> {
        self.reserve(/*units*/ 1)
    }
}

/// Enumerate every D=2 behavior representative; no dominance pruning or extra horizon.
/// Reuses the accepted occupancy overlay and original point/enclosure functions.
/// One absolute deadline/cancellation handle and a cumulative reservation budget apply.
/// No decoder, owner action, learned-weight update or physical observation is performed.
pub fn solve_research_calibrated_history_controlled_v1(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    control: &WorkControlV1,
) -> Result<ResearchCalibratedHistoryPlanV1, ResearchCalibratedHistoryFailureV1> {
    let started = Instant::now();
    let mut budget = Budget { control, work: ResearchHistoryEnumerationWorkV1::default() };
    let result = enumerate::solve(task, calibration, &mut budget).and_then(|mut plan| {
        budget.step()?;
        plan.work = budget.work.clone();
        plan.planning_elapsed = started.elapsed();
        control.checkpoint(budget.work.budgeted_operations).map_err(E::WorkControl)?;
        Ok(plan)
    });
    result.map_err(|error| ResearchCalibratedHistoryFailureV1 {
        error, work: budget.work, planning_elapsed: started.elapsed(),
    })
}

#[path = "research_calibrated_history_input.rs"]
mod input;
#[path = "research_calibrated_history_numeric.rs"]
mod numeric;
#[path = "research_calibrated_history_enumerate.rs"]
mod enumerate;
#[cfg(test)]
#[path = "research_calibrated_history_tests.rs"]
mod tests;
