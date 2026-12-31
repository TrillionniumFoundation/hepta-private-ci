use codex_hepta_types::AuthorityPosture;
use crate::ResearchMomentTaskV1;
use crate::ResearchOccupancyPolicyV1;
use crate::ResearchOccupancyRadiiV1;
use crate::ResearchOccupancyRadiusV1;
use crate::ResearchOccupancyRequestV1;
use crate::evaluate_research_occupancy_controlled_v1;
use super::Budget;
use super::E;
use super::ResearchCalibratedHistoryPlanV1;
use super::ResearchHistoryCalibrationV1;
use super::ResearchHistoryEnumerationWorkV1;
use super::ResearchHistoryPolicyBoundV1;
use super::input;
use super::numeric;

/// This cache contains each actual second-action backup once, including zero-count histories.
fn child_values(
    task: &ResearchMomentTaskV1,
    validated: &input::Validated,
    budget: &mut Budget<'_>,
) -> Result<Vec<Vec<Vec<[f64; 2]>>>, E> {
    let mut result = Vec::with_capacity(task.actions.len());
    for action in &task.actions {
        let mut observations = Vec::with_capacity(action.observations.len());
        for observation in &action.observations {
            let mut choices = Vec::with_capacity(observation.actions.len());
            for second in &observation.actions {
                budget.step()?;
                let mut counts = Vec::with_capacity(second.outcomes.len());
                let mut values = Vec::with_capacity(second.outcomes.len());
                for terminal in &second.outcomes {
                    budget.step()?;
                    counts.push(terminal.count);
                    values.push(numeric::loss_interval(
                        terminal.terminal_loss_ticks, task.parameters.bound,
                    )?);
                }
                let reward = numeric::loss_interval(second.loss_rate_ticks, task.parameters.reward_bound)?;
                choices.push(numeric::backup(
                    &validated.profile, &counts, &values, reward, budget,
                )?);
            }
            observations.push(choices);
        }
        result.push(observations);
    }
    Ok(result)
}

pub(super) fn solve(
    task: &ResearchMomentTaskV1,
    calibration: &ResearchHistoryCalibrationV1,
    budget: &mut Budget<'_>,
) -> Result<ResearchCalibratedHistoryPlanV1, E> {
    let validated = input::validate(task, calibration, budget)?;
    let children = child_values(task, &validated, budget)?;
    let mut policies = Vec::with_capacity(1024);
    for (first, action) in task.actions.iter().enumerate() {
        let combinations = action.observations.iter().try_fold(1_usize, |total, history| {
            total.checked_mul(history.actions.len()).ok_or(E::Arithmetic)
        })?;
        if combinations > 256 {
            return Err(E::InvalidInput("history behavior count"));
        }
        let reward = numeric::loss_interval(action.loss_rate_ticks, task.parameters.reward_bound)?;
        for code in 0..combinations {
            budget.step()?;
            let mut rest = code;
            let mut second = [[0_u8; 4]; 4];
            for y in (0..action.observations.len()).rev() {
                budget.step()?;
                let width = action.observations[y].actions.len();
                second[first][y] = (rest % width) as u8;
                rest /= width;
            }
            let policy = ResearchOccupancyPolicyV1::new(first as u8, second);
            let scope = if code == 0 {
                validated.canonical_scopes[first]
            } else {
                input::bind(
                    task, &policy, &validated.models[first], calibration.bindings, budget,
                )?
            };
            let mut radius = [[ResearchOccupancyRadiusV1::Known(0); 4]; 4];
            for (j, row) in radius.iter_mut().enumerate() {
                for (y, value) in row.iter_mut().enumerate().take(action.observations.len()) {
                    budget.step()?;
                    *value = calibration.actions[first].second_radii[y][usize::from(second[first][y])][j];
                }
            }
            let request = ResearchOccupancyRequestV1::new(
                scope, policy, validated.models[first].clone(),
                ResearchOccupancyRadiiV1::new(
                    calibration.initial_radius, calibration.actions[first].first_radii, radius,
                ),
            );
            //606 bounds the inherited evaluator INCLUDING its internal re-binding.
            //Reserve before entry; its local counter is not mistaken for the outer total.
            budget.reserve(/*units*/ 606)?;
            budget.work.occupancy_reserved_operations += 606;
            budget.work.occupancy_calls_started += 1;
            let path_radius = evaluate_research_occupancy_controlled_v1(
                task, &request, &scope, budget.control,
            ).map_err(E::Occupancy)?;
            budget.work.occupancy_calls_completed += 1;
            if path_radius.completed_operations() > 606 {
                return Err(E::Arithmetic);
            }
            budget.work.occupancy_successful_steps += path_radius.completed_operations();
            let gamma = path_radius.ratio();
            let e_numerator = path_radius.unclipped_numerator()
                .checked_sub(validated.initial_term).ok_or(E::Arithmetic)?;
            let mut counts = Vec::with_capacity(action.observations.len());
            let mut values = Vec::with_capacity(action.observations.len());
            for (y, observation) in action.observations.iter().enumerate() {
                budget.step()?;
                counts.push(observation.count);
                values.push(children[first][y][usize::from(second[first][y])]);
            }
            let model_value = numeric::backup(
                &validated.profile, &counts, &values, reward, budget,
            )?;
            let (conditional_value, error) = numeric::conditional_interval(
                model_value, gamma, validated.twice_lipschitz_upper,
                validated.extra_upper, task.parameters.bound,
            )?;
            if policies.len() >= 1024 {
                return Err(E::InvalidInput("history total behavior count"));
            }
            policies.push(ResearchHistoryPolicyBoundV1 {
                ordinal: policies.len(), first_action: first as u8,
                second_actions: second, model_value_interval_f64: model_value,
                conditional_value_interval_f64: conditional_value,
                uncapped_occupancy_error_ratio: [e_numerator, gamma[1]],
                path_radius, total_error_upper_f64: error,
            });
        }
    }
    if policies.is_empty() {
        return Err(E::InvalidInput("history empty behavior set"));
    }
    let mut selected = 0;
    let mut upper = -task.parameters.bound;
    for (ordinal, policy) in policies.iter().enumerate() {
        budget.step()?;
        if policy.conditional_value_interval_f64[0]
            > policies[selected].conditional_value_interval_f64[0]
        {
            selected = ordinal;
        }
        upper = upper.max(policy.conditional_value_interval_f64[1]);
    }
    let lower = policies[selected].conditional_value_interval_f64[0];
    let regret = numeric::gap(lower, upper, task.parameters.bound)?;
    budget.step()?;
    Ok(ResearchCalibratedHistoryPlanV1 {
        task_identity: validated.task_identity,
        calibration_input_identity: validated.input_identity,
        parameters: task.parameters, policies, selected_ordinal: selected,
        selected_lower_bound_f64: lower, global_upper_bound_f64: upper,
        regret_upper_bound_f64: regret, common_extra_error: calibration.extra_error,
        work: ResearchHistoryEnumerationWorkV1::default(),
        planning_elapsed: std::time::Duration::ZERO,
        physical_calibration_verified: None, full_host_cost: None,
        authority: AuthorityPosture::DENY_ALL,
    })
}
