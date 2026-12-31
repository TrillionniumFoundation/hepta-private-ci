//! Exact declared K2-to-terminal-law compatibility attached to an actual D=2 solve.
//! This supplies no natural calibration, physical-model authentication or dispatch.
use std::error::Error;
use std::fmt;
use std::time::Duration;
use std::time::Instant;
use codex_hepta_types::Digest32;
use crate::ResearchCalibratedHistoryFailureV1;
use crate::ResearchCalibratedHistoryPlanV1;
use crate::ResearchHistoryCalibrationV1;
use crate::ResearchMomentTaskV1;
use crate::ResearchMomentTerminalV1;
use crate::ResearchOccupancyBindingsV1;
use crate::ResearchOccupancyErrorV1;
use crate::WorkControlError;
use crate::WorkControlV1;

/// One visible (first action, observation, second action) row; joint[j][k][z].
/// Labels are the complete task terminals, including count, loss and output contract.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct ResearchTerminalKernelRowV1 {
    labels: [Option<ResearchMomentTerminalV1>; 4],
    joint: [[[u64; 4]; 4]; 4],
}
impl ResearchTerminalKernelRowV1 {
    pub fn new(
        labels: [Option<ResearchMomentTerminalV1>; 4],
        joint: [[[u64; 4]; 4]; 4],
    ) -> Self { Self { labels, joint } }
}

/// Fixed 4x4x4 visible rows. Inactive rows/labels/indices must be zero/None.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchTerminalKernelModelV1 {
    next_latent_states: u8,
    probability_bits: u8,
    bindings: ResearchOccupancyBindingsV1,
    rows: [[[ResearchTerminalKernelRowV1; 4]; 4]; 4],
}
impl ResearchTerminalKernelModelV1 {
    /// q2 is 0..20; Q2=1 is a valid deterministic second-stage law.
    pub fn new(
        next_latent_states: u8,
        probability_bits: u8,
        bindings: ResearchOccupancyBindingsV1,
        rows: [[[ResearchTerminalKernelRowV1; 4]; 4]; 4],
    ) -> Self { Self { next_latent_states, probability_bits, bindings, rows } }
}

/// Exact integer witnesses; zero-mass histories have no conditional-law claim.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchTerminalKernelCompatibilityV1 {
    task_identity: Digest32,
    calibration_input_identity: Digest32,
    raw_second_kernel_identity: Digest32,
    input_identity: Digest32,
    first_scopes: [Digest32; 4],
    history_masses: [[u64; 4]; 4],
    terminal_joint_masses: [[[[u64; 4]; 4]; 4]; 4],
    units: [u64; 2],
    checked_rows: [u16; 3],
    largest_cross_product: u128,
}
impl ResearchTerminalKernelCompatibilityV1 {
    pub fn task_identity(&self) -> Digest32 { self.task_identity }
    pub fn calibration_input_identity(&self) -> Digest32 { self.calibration_input_identity }
    pub fn raw_second_kernel_identity(&self) -> Digest32 { self.raw_second_kernel_identity }
    pub fn input_identity(&self) -> Digest32 { self.input_identity }
    pub fn first_scopes(&self) -> &[Digest32; 4] { &self.first_scopes }
    /// M[a][y], denominator Q1^2. Inactive slots are zero.
    pub fn history_masses(&self) -> &[[u64; 4]; 4] { &self.history_masses }
    /// A[a][y][b][z], joint denominator Q1^2*Q2, conditional denominator M[a][y]*Q2.
    pub fn terminal_joint_masses(&self) -> &[[[[u64; 4]; 4]; 4]; 4] {
        &self.terminal_joint_masses
    }
    /// [Q1^2, Q2], not a posterior at a zero-mass history.
    pub fn units(&self) -> [u64; 2] { self.units }
    /// [positive history/action rows, zero-mass rows, positive-row count equations].
    pub fn checked_rows(&self) -> [u16; 3] { self.checked_rows }
    pub fn largest_cross_product(&self) -> u128 { self.largest_cross_product }
    pub fn method(&self) -> &'static str { "hepta.terminal-kernel.d2.exact-u128.v1" }
}

/// Explicit cumulative semantic reservations; no claim of measured CPU/physical cost.
#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub struct ResearchTerminalKernelWorkV1 {
    budgeted_operations: u64,
    local_operations: u64,
    scope_reserved_operations: u64,
    controller_reserved_operations: u64,
    scope_calls: [u64; 2],
    controller_calls: [u64; 2],
    controller_reported_operations: u64,
}
impl ResearchTerminalKernelWorkV1 {
    pub fn budgeted_operations(&self) -> u64 { self.budgeted_operations }
    pub fn local_operations(&self) -> u64 { self.local_operations }
    pub fn scope_reserved_operations(&self) -> u64 { self.scope_reserved_operations }
    pub fn controller_reserved_operations(&self) -> u64 { self.controller_reserved_operations }
    /// [started, completed]; failed pre-reservations do not start a call.
    pub fn scope_calls(&self) -> [u64; 2] { self.scope_calls }
    pub fn controller_calls(&self) -> [u64; 2] { self.controller_calls }
    pub fn controller_reported_operations(&self) -> u64 { self.controller_reported_operations }
}

/// Constructible only by the controlled entry point; the actual plan is immutable here.
/// Its original DENY_ALL/physical_calibration_verified=None semantics are retained.
#[derive(Clone, Debug, PartialEq)]
pub struct ResearchTerminalKernelHistoryPlanV1 {
    plan: ResearchCalibratedHistoryPlanV1,
    compatibility: ResearchTerminalKernelCompatibilityV1,
    work: ResearchTerminalKernelWorkV1,
    planning_elapsed: Duration,
}
impl ResearchTerminalKernelHistoryPlanV1 {
    pub fn plan(&self) -> &ResearchCalibratedHistoryPlanV1 { &self.plan }
    pub fn compatibility(&self) -> &ResearchTerminalKernelCompatibilityV1 { &self.compatibility }
    pub fn work(&self) -> &ResearchTerminalKernelWorkV1 { &self.work }
    pub fn planning_elapsed(&self) -> Duration { self.planning_elapsed }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ResearchTerminalKernelErrorV1 {
    InvalidInput(&'static str),
    BindingMismatch,
    LabelMismatch([u8; 4]),
    TerminalLawMismatch([u8; 4]),
    Arithmetic,
    DependencyBoundExceeded,
    Occupancy(ResearchOccupancyErrorV1),
    Controller(ResearchCalibratedHistoryFailureV1),
    WorkControl(WorkControlError),
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchTerminalKernelFailureV1 {
    error: ResearchTerminalKernelErrorV1,
    work: ResearchTerminalKernelWorkV1,
    planning_elapsed: Duration,
}
impl ResearchTerminalKernelFailureV1 {
    pub fn error(&self) -> &ResearchTerminalKernelErrorV1 { &self.error }
    pub fn work(&self) -> &ResearchTerminalKernelWorkV1 { &self.work }
    pub fn planning_elapsed(&self) -> Duration { self.planning_elapsed }
}
impl fmt::Display for ResearchTerminalKernelFailureV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{:?}", self.error)
    }
}
impl Error for ResearchTerminalKernelFailureV1 {}
type E = ResearchTerminalKernelErrorV1;

struct Budget<'a> { control: &'a WorkControlV1, work: ResearchTerminalKernelWorkV1 }
impl Budget<'_> {
    fn reserve(&mut self, units: u64) -> Result<(), E> {
        let next = self.work.budgeted_operations.checked_add(units).ok_or(E::Arithmetic)?;
        self.control.checkpoint(next).map_err(E::WorkControl)?;
        self.work.budgeted_operations = next;
        Ok(())
    }
    fn step(&mut self) -> Result<(), E> {
        self.reserve(/*units*/ 1)?;
        self.work.local_operations += 1;
        Ok(())
    }
}

/// Validate the complete K2 declaration, then invoke the existing D=2 controller once.
/// No actor receives a latent index. No external process, owner action or I/O occurs.
pub fn solve_research_terminal_kernel_history_controlled_v1(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    second: &ResearchTerminalKernelModelV1,
    control: &WorkControlV1,
) -> Result<ResearchTerminalKernelHistoryPlanV1, ResearchTerminalKernelFailureV1> {
    let started = Instant::now();
    let mut budget = Budget { control, work: ResearchTerminalKernelWorkV1::default() };
    match driver::solve(task, calibration, second, &mut budget) {
        Ok((plan, compatibility)) => Ok(ResearchTerminalKernelHistoryPlanV1 {
            plan, compatibility, work: budget.work, planning_elapsed: started.elapsed(),
        }),
        Err(error) => Err(ResearchTerminalKernelFailureV1 {
            error, work: budget.work, planning_elapsed: started.elapsed(),
        }),
    }
}

#[path = "research_terminal_kernel_check.rs"]
mod check;
#[path = "research_terminal_kernel_driver.rs"]
mod driver;
#[cfg(test)]
#[path = "research_terminal_kernel_tests.rs"]
mod tests;
