use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use crate::ResearchCalibratedHistoryPlanV1;
use crate::ResearchHistoryCalibrationV1;
use crate::ResearchMomentTaskV1;
use crate::ResearchOccupancyModelV1;
use crate::ResearchOccupancyPolicyV1;
use crate::bind_research_occupancy_scope_controlled_v1;
use crate::solve_research_calibrated_history_controlled_v1;
use super::Budget;
use super::E;
use super::ResearchTerminalKernelCompatibilityV1;
use super::ResearchTerminalKernelModelV1;
use super::check;

// Pinned D2 source upper bound 2_004_526 plus one failed numeric checkpoint.
// Changing that dependency requires re-establishing this reservation before release.
const CONTROLLER_RESERVATION: u64 = 2_004_527;

pub(super) fn solve(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    second: &ResearchTerminalKernelModelV1,
    budget: &mut Budget<'_>,
) -> Result<(ResearchCalibratedHistoryPlanV1, ResearchTerminalKernelCompatibilityV1), E> {
    budget.step()?;
    let n = calibration.latent_states;
    let q1 = calibration.probability_bits;
    if !(1..=4).contains(&n) || !(1..=20).contains(&q1)
        || calibration.radius_bits > 20 || !(1..=4).contains(&task.actions.len())
        || calibration.actions.len() != task.actions.len()
        || !(1..=4).contains(&second.next_latent_states) || second.probability_bits > 20
    {
        return Err(E::InvalidInput("terminal-kernel dimensions"));
    }
    if second.bindings != calibration.bindings { return Err(E::BindingMismatch); }
    let mut scopes = [Digest32::ZERO; 4];
    let mut task_identity = Digest32::ZERO;
    for (a, (action, model)) in task.actions.iter().zip(&calibration.actions).enumerate() {
        budget.step()?;
        // Validate complete task, B/T and first visible law using the accepted binder.
        let model = ResearchOccupancyModelV1::new(
            [n, action.observations.len() as u8], [q1, calibration.radius_bits],
            calibration.initial, model.joint,
        );
        let policy = ResearchOccupancyPolicyV1::new(a as u8, [[0; 4]; 4]);
        budget.reserve(/*units*/ 378)?;
        budget.work.scope_reserved_operations += 378;
        budget.work.scope_calls[0] += 1;
        let scope = bind_research_occupancy_scope_controlled_v1(
            task, &policy, &model, calibration.bindings, budget.control,
        ).map_err(E::Occupancy)?;
        budget.work.scope_calls[1] += 1;
        if a != 0 && task_identity != scope.task_identity() {
            return Err(E::BindingMismatch);
        }
        task_identity = scope.task_identity();
        scopes[a] = scope.identity();
    }
    let mut compatibility = check::validate(task, calibration, second, scopes, budget)?;
    // A shared control does not accumulate public-call counters: pre-reserve explicitly.
    // No reservation is refunded, on success or error; the original deadline is reused.
    budget.reserve(CONTROLLER_RESERVATION)?;
    budget.work.controller_reserved_operations = CONTROLLER_RESERVATION;
    budget.work.controller_calls[0] += 1;
    let result = solve_research_calibrated_history_controlled_v1(
        task, calibration, budget.control,
    );
    let reported = match &result {
        Ok(plan) => plan.work.budgeted_operations,
        Err(failure) => failure.work.budgeted_operations,
    };
    budget.work.controller_reported_operations = reported;
    if reported > CONTROLLER_RESERVATION { return Err(E::DependencyBoundExceeded); }
    let plan = result.map_err(E::Controller)?;
    budget.work.controller_calls[1] += 1;
    if plan.task_identity != task_identity { return Err(E::BindingMismatch); }
    compatibility.task_identity = plan.task_identity;
    compatibility.calibration_input_identity = plan.calibration_input_identity;
    let mut hash = Digest32Builder::default();
    hash.update(b"hepta.terminal-kernel.d2.complete-input.v1\0");
    hash.update(plan.task_identity.as_array());
    hash.update(plan.calibration_input_identity.as_array());
    hash.update(compatibility.raw_second_kernel_identity.as_array());
    for scope in &scopes { hash.update(scope.as_array()); }
    compatibility.input_identity = hash.finish();
    budget.step()?;
    budget.control.checkpoint(budget.work.budgeted_operations).map_err(E::WorkControl)?;
    Ok((plan, compatibility))
}
