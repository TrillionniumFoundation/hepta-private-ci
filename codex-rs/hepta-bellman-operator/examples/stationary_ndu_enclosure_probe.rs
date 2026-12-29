//! Frozen four-state/two-action probe for complete finite-model error bounds.
use codex_hepta_bellman_operator::FrozenMomentNduModelV1;
use codex_hepta_bellman_operator::MomentNduActionV1;
use codex_hepta_bellman_operator::MomentNduParametersV1;
use codex_hepta_bellman_operator::MomentNduProfileV1;
use codex_hepta_bellman_operator::MomentNduTransitionV1;
use codex_hepta_bellman_operator::StationaryNduOptionsV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::enclose_stationary_moment_ndu_controlled_v1;
use codex_hepta_bellman_operator::solve_stationary_moment_ndu_controlled_v1;
use std::error::Error;
use std::io::Read;
use std::io::{self};

fn number(value: f64) -> String {
    format!("{value:.17e}")
}

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = String::new();
    io::stdin()
        .lock()
        .take(262_145)
        .read_to_string(&mut input)?;
    if input.len() > 262_144 || input.lines().count() > 64 {
        return Err("probe input bound exceeded".into());
    }
    for line in input.lines() {
        let fields: Vec<_> = line.split_whitespace().collect();
        if fields.len() != 47 {
            return Err("expected id, profile and eight reward/count rows".into());
        }
        let id: u32 = fields[0].parse()?;
        let profile = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
            delta: fields[1].parse()?,
            rho: fields[2].parse()?,
            lambda: fields[3].parse()?,
            beta: fields[4].parse()?,
            bound: fields[5].parse()?,
            reward_bound: fields[6].parse()?,
        })?;
        let mut states = Vec::new();
        for state in 0..4 {
            let mut actions = Vec::new();
            for action in 0..2 {
                let offset = 7 + 5 * (2 * state + action);
                let mut transitions = Vec::new();
                for next_state in 0..4 {
                    transitions.push(MomentNduTransitionV1 {
                        count: fields[offset + 1 + next_state].parse()?,
                        next_state,
                    });
                }
                actions.push(MomentNduActionV1 {
                    reward: fields[offset].parse()?,
                    transitions,
                });
            }
            states.push(actions);
        }
        let model = FrozenMomentNduModelV1::new(profile, states)?;
        let (solve_control, _) = WorkControlV1::new(2_000, 1_000_000)?;
        let estimate = solve_stationary_moment_ndu_controlled_v1(
            &model,
            StationaryNduOptionsV1 {
                maximum_sweeps: 1_000,
                bellman_tolerance: 1e-11,
            },
            &solve_control,
        )?;
        for case in 0..3 {
            let values = if case == 2 {
                vec![0.0; 4]
            } else {
                estimate.values_f64.clone()
            };
            let policy: Vec<_> = estimate
                .greedy_action_indices
                .iter()
                .map(|index| if case == 1 { 1 - *index } else { *index })
                .collect();
            let (control, _) = WorkControlV1::new(2_000, 100_000)?;
            let result =
                enclose_stationary_moment_ndu_controlled_v1(&model, &values, &policy, &control)?;
            let mut row = vec![id.to_string(), case.to_string()];
            row.extend(values.iter().copied().map(number));
            row.extend(policy.iter().map(ToString::to_string));
            row.extend(
                [
                    result.contraction_upper_f64,
                    result.bellman_residual_upper_f64,
                    result.policy_residual_upper_f64,
                    result.greedy_gap_upper_f64,
                    result.value_error_upper_f64,
                    result.policy_loss_upper_f64,
                ]
                .into_iter()
                .map(number),
            );
            row.push(result.completed_operations.to_string());
            for intervals in [
                &result.bellman_intervals_f64,
                &result.policy_intervals_f64,
                &result.optimal_value_intervals_f64,
            ] {
                row.extend(intervals.iter().flatten().copied().map(number));
            }
            row.extend(
                result
                    .action_enclosures
                    .iter()
                    .flatten()
                    .flat_map(|bound| bound.root_interval_f64)
                    .map(number),
            );
            row.extend(
                result
                    .action_enclosures
                    .iter()
                    .flatten()
                    .map(|bound| number(bound.point_f64)),
            );
            row.extend(
                result
                    .action_enclosures
                    .iter()
                    .flatten()
                    .map(|bound| number(bound.absolute_error_bound_f64)),
            );
            row.push(estimate.completed_operations.to_string());
            if row.len() != 74 {
                return Err("invalid output schema".into());
            }
            println!("{}", row.join("\t"));
        }
    }
    Ok(())
}
