//! Bounded fixed four-state/two-action probe; never activates a policy.
use std::error::Error;
use std::io::Read;
use std::io::{self};

use codex_hepta_bellman_operator::FrozenMomentNduModelV1;
use codex_hepta_bellman_operator::MomentNduActionV1;
use codex_hepta_bellman_operator::MomentNduParametersV1;
use codex_hepta_bellman_operator::MomentNduProfileV1;
use codex_hepta_bellman_operator::MomentNduTransitionV1;
use codex_hepta_bellman_operator::StationaryNduOptionsV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::solve_stationary_moment_ndu_controlled_v1;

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
            return Err("expected id, six profile values, then eight reward/count rows".into());
        }
        let id: u32 = fields[0].parse()?;
        let profile = MomentNduProfileV1::new(MomentNduParametersV1 {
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
        let (control, _) = WorkControlV1::new(
            /*max_duration_millis*/ 30_000, /*max_operations*/ 10_000_000,
        )?;
        let estimate = solve_stationary_moment_ndu_controlled_v1(
            &model,
            StationaryNduOptionsV1 {
                maximum_sweeps: 1_000,
                bellman_tolerance: 1e-11,
            },
            &control,
        )?;
        let mut output = vec![
            id.to_string(),
            format!("{:?}", estimate.status),
            estimate.completed_operations.to_string(),
            estimate.residual_history_f64.len().to_string(),
            format!("{:.17e}", estimate.final_root_error_estimate_max_f64),
            format!("{:.17e}", estimate.ideal_value_error_if_exact_f64),
            format!("{:.17e}", estimate.ideal_policy_loss_if_exact_f64),
        ];
        output.extend(
            estimate
                .values_f64
                .iter()
                .map(|value| format!("{value:.17e}")),
        );
        output.extend(
            estimate
                .bellman_values_f64
                .iter()
                .map(|value| format!("{value:.17e}")),
        );
        output.extend(
            estimate
                .greedy_action_indices
                .iter()
                .map(ToString::to_string),
        );
        output.push(
            estimate
                .residual_history_f64
                .iter()
                .map(|value| format!("{value:.17e}"))
                .collect::<Vec<_>>()
                .join(","),
        );
        println!("{}", output.join("\t"));
    }
    Ok(())
}
