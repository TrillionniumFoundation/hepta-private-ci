//! Bounded research-only line protocol for independent numerical qualification.
use std::error::Error;
use std::io::Read;

use codex_hepta_bellman_operator::MomentContinuationAtomV1;
use codex_hepta_bellman_operator::MomentNduParametersV1;
use codex_hepta_bellman_operator::MomentNduProfileV1;
use codex_hepta_bellman_operator::WorkControlV1;
use codex_hepta_bellman_operator::evaluate_moment_ndu_controlled_v1;

fn main() -> Result<(), Box<dyn Error>> {
    let mut input = String::new();
    std::io::stdin().take(524_289).read_to_string(&mut input)?;
    if input.len() > 524_288 || input.lines().count() > 1_024 {
        return Err("input limit".into());
    }
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 30_000, /*max_operations*/ 2_000_000,
    )?;
    let mut completed = 0;
    for line in input.lines() {
        if line.len() > 32_768 {
            return Err("line limit".into());
        }
        let fields: Vec<_> = line.split_whitespace().collect();
        if fields.len() < 9 || fields.len() > 1_032 {
            return Err("field count".into());
        }
        let row: usize = fields[0].parse()?;
        let numbers: Vec<f64> = fields[1..8]
            .iter()
            .map(|word| word.parse())
            .collect::<Result<_, _>>()?;
        let profile = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
            delta: numbers[0],
            rho: numbers[1],
            lambda: numbers[2],
            beta: numbers[3],
            bound: numbers[4],
            reward_bound: numbers[5],
        })?;
        let mut atoms = Vec::with_capacity(fields.len() - 8);
        for field in &fields[8..] {
            let (count, value) = field.split_once(':').ok_or("atom syntax")?;
            atoms.push(MomentContinuationAtomV1 {
                count: count.parse()?,
                value: value.parse()?,
            });
        }
        let result = evaluate_moment_ndu_controlled_v1(&profile, &atoms, numbers[6], &control)?;
        completed += result.completed_operations;
        control.checkpoint(completed)?;
        println!(
            "{row}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}\t{:.17e}\t{}\t{}",
            result.value_f64,
            result.mean_f64,
            result.variance_f64,
            result.implicit_residual_abs_f64,
            result.residual_error_estimate_f64,
            result.bisection_steps,
            result.completed_operations
        );
    }
    Ok(())
}
