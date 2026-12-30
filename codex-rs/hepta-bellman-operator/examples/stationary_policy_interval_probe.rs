//! Explicit finite-model input; no policy-value oracle and no optimal-value solve.
use codex_hepta_bellman_operator::FrozenMomentNduModelV1;
use codex_hepta_bellman_operator::MomentNduActionV1;
use codex_hepta_bellman_operator::MomentNduParametersV1;
use codex_hepta_bellman_operator::MomentNduProfileV1;
use codex_hepta_bellman_operator::MomentNduTransitionV1;
use codex_hepta_bellman_operator::StationaryPolicyIntervalOptionsV1;
use codex_hepta_bellman_operator::StationaryPolicyIntervalStatusV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::improve_stationary_policy_interval_controlled_v1;
use std::error::Error;
use std::io::Read;
use std::io::{self};
use std::time::Instant;

fn number(x: f64) -> String {
    format!("{x:.17e}")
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
        let started = Instant::now();
        let f: Vec<_> = line.split_whitespace().collect();
        if f.len() != 52 {
            return Err("expected 52 input fields".into());
        }
        let id: u32 = f[0].parse()?;
        let case: u32 = f[1].parse()?;
        let profile = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
            delta: f[2].parse()?,
            rho: f[3].parse()?,
            lambda: f[4].parse()?,
            beta: f[5].parse()?,
            bound: f[6].parse()?,
            reward_bound: f[7].parse()?,
        })?;
        let mut states = Vec::new();
        for state in 0..4 {
            let mut actions = Vec::new();
            for action in 0..2 {
                let offset = 8 + 5 * (2 * state + action);
                let mut transitions = Vec::new();
                for next_state in 0..4 {
                    transitions.push(MomentNduTransitionV1 {
                        count: f[offset + 1 + next_state].parse()?,
                        next_state,
                    });
                }
                actions.push(MomentNduActionV1 {
                    reward: f[offset].parse()?,
                    transitions,
                });
            }
            states.push(actions);
        }
        let model = FrozenMomentNduModelV1::new(profile, states)?;
        let policy: Vec<usize> = f[48..52]
            .iter()
            .map(|v| v.parse())
            .collect::<Result<_, _>>()?;
        let (control, _) = WorkControlV1::new(
            /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
        )?;
        let result = improve_stationary_policy_interval_controlled_v1(
            &model,
            &policy,
            StationaryPolicyIntervalOptionsV1 {
                maximum_sweeps: 512,
                target_width: 1e-10,
                minimum_advantage: 1e-12,
            },
            &control,
        )?;
        let status = match result.status {
            StationaryPolicyIntervalStatusV1::TargetWidthReached => "target_width",
            StationaryPolicyIntervalStatusV1::EndpointStagnation => "stagnation",
            StationaryPolicyIntervalStatusV1::SweepLimitReached => "sweep_limit",
        };
        let history = &result.width_upper_history_f64;
        let mut row = vec![
            id.to_string(),
            case.to_string(),
            status.to_owned(),
            (history.len() - 1).to_string(),
            result.completed_operations.to_string(),
            started.elapsed().as_nanos().to_string(),
            number(result.contraction_upper_f64),
            number(*history.last().ok_or("empty width history")?),
        ];
        row.extend(
            result
                .baseline_action_indices
                .iter()
                .map(ToString::to_string),
        );
        row.extend(
            result
                .proposed_action_indices
                .iter()
                .map(ToString::to_string),
        );
        row.extend(result.selected_gain_lower_f64.iter().copied().map(number));
        row.extend(
            result
                .baseline_value_intervals_f64
                .iter()
                .flatten()
                .copied()
                .map(number),
        );
        row.extend(
            result
                .advantage_intervals_f64
                .iter()
                .flatten()
                .flatten()
                .copied()
                .map(number),
        );
        row.push(
            history
                .iter()
                .copied()
                .map(number)
                .collect::<Vec<_>>()
                .join(","),
        );
        row.push(
            result
                .backup_width_upper_history_f64
                .iter()
                .copied()
                .map(number)
                .collect::<Vec<_>>()
                .join(","),
        );
        if row.len() != 46 {
            return Err("invalid output schema".into());
        }
        println!("{}", row.join("\t"));
    }
    Ok(())
}
