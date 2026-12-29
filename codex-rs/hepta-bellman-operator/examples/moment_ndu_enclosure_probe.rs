//! Bounded qualification adapter. Point solve and enclosure have separate budgets.
use codex_hepta_bellman_operator::MomentContinuationAtomV1;
use codex_hepta_bellman_operator::MomentNduParametersV1;
use codex_hepta_bellman_operator::MomentNduProfileV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::enclose_moment_ndu_at_value_controlled_v1;
use codex_hepta_bellman_operator::evaluate_moment_ndu_controlled_v1;
use std::error::Error;
use std::io::Read;
use std::io::{self};

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = String::new();
    io::stdin()
        .lock()
        .take(2_097_153)
        .read_to_string(&mut input)?;
    if input.len() > 2_097_152 || input.lines().count() > 256 {
        return Err("probe input bound exceeded".into());
    }
    for line in input.lines() {
        let words: Vec<_> = line.split_whitespace().collect();
        if words.len() < 11 || (words.len() - 9) % 2 != 0 || words.len() > 2057 {
            return Err(
                "expected id, six profile values, reward, point-or-solve, count/value pairs".into(),
            );
        }
        let id: u32 = words[0].parse()?;
        let profile = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
            delta: words[1].parse()?,
            rho: words[2].parse()?,
            lambda: words[3].parse()?,
            beta: words[4].parse()?,
            bound: words[5].parse()?,
            reward_bound: words[6].parse()?,
        })?;
        let reward: f64 = words[7].parse()?;
        let mut atoms = Vec::new();
        for pair in words[9..].chunks_exact(2) {
            atoms.push(MomentContinuationAtomV1 {
                count: pair[0].parse()?,
                value: pair[1].parse()?,
            });
        }
        let mut solver_operations = 0;
        let point = if words[8] == "solve" {
            let (control, _) = WorkControlV1::new(1_000, 100_000)?;
            let estimate = evaluate_moment_ndu_controlled_v1(&profile, &atoms, reward, &control)?;
            solver_operations = estimate.completed_operations;
            estimate.value_f64
        } else {
            words[8].parse()?
        };
        let (control, _) = WorkControlV1::new(1_000, 100_000)?;
        let bound =
            enclose_moment_ndu_at_value_controlled_v1(&profile, &atoms, reward, point, &control)?;
        let mut fields = vec![
            id.to_string(),
            format!("{point:.17e}"),
            format!("{:.17e}", bound.absolute_error_bound_f64),
            format!("{:.17e}", bound.root_interval_f64[0]),
            format!("{:.17e}", bound.root_interval_f64[1]),
            format!("{:.17e}", bound.contraction_upper_f64),
            bound.completed_operations.to_string(),
        ];
        for endpoints in [
            bound.mean_interval_f64,
            bound.variance_interval_f64,
            bound.right_hand_side_interval_f64,
            bound.left_hand_side_interval_f64,
            bound.equation_residual_interval_f64,
        ] {
            fields.extend(endpoints.into_iter().map(|v| format!("{v:.17e}")));
        }
        fields.push(solver_operations.to_string());
        println!("{}", fields.join("\t"));
    }
    Ok(())
}
