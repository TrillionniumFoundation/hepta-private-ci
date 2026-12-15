//! Bounded stdin/TSV adapter for the crate's actual Bellman implementation.
//! The protocol and unexecuted validation status are in NATIVE_VALIDATION.md.

#[path = "../../../codex-rs/hepta-ndu/src/generation_control.rs"]
mod generation_control;

use generation_control::{
    GenerationActionV1, GenerationControlModelV1, GenerationOutcomeV1, GenerationRefinementV1,
    GenerationStateV1, GenerationUtilityV1, solve_generation_control_v1,
};
use std::io::{self, Read, Write};
use std::str::{FromStr, SplitWhitespace};

const MAX_INPUT_BYTES: u64 = 1_048_576;

fn token<T: FromStr>(input: &mut SplitWhitespace<'_>, field: &str) -> Result<T, String> {
    input
        .next()
        .ok_or_else(|| format!("missing {field}"))?
        .parse()
        .map_err(|_| format!("invalid {field}"))
}

fn run() -> Result<(), String> {
    let mut bytes = Vec::new();
    io::stdin()
        .lock()
        .take(MAX_INPUT_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(|error| format!("stdin: {error}"))?;
    if bytes.len() as u64 > MAX_INPUT_BYTES {
        return Err("input exceeds 1 MiB".into());
    }
    let text = std::str::from_utf8(&bytes).map_err(|_| "input is not UTF-8")?;
    let mut input = text.split_whitespace();
    let count: usize = token(&mut input, "state count")?;
    let budget: u32 = token(&mut input, "budget")?;
    let horizon: u16 = token(&mut input, "horizon")?;
    let eta: f64 = token(&mut input, "risk aversion")?;
    if !(1..=256).contains(&count) || budget > 4096 || horizon > 32 {
        return Err("header exceeds model bounds".into());
    }
    let mut states = Vec::with_capacity(count);
    for _ in 0..count {
        let emit_utility = token(&mut input, "emit utility")?;
        let emit_units = token(&mut input, "emit units")?;
        let refinements_count: usize = token(&mut input, "refinement count")?;
        if refinements_count > 8 {
            return Err("more than 8 refinements per state".into());
        }
        let mut refinements = Vec::with_capacity(refinements_count);
        for _ in 0..refinements_count {
            let cost_units = token(&mut input, "refinement cost units")?;
            let utility_charge = token(&mut input, "refinement utility charge")?;
            let outcomes_count: usize = token(&mut input, "outcome count")?;
            if !(1..=16).contains(&outcomes_count) {
                return Err("outcome count must be between 1 and 16".into());
            }
            let mut outcomes = Vec::with_capacity(outcomes_count);
            for _ in 0..outcomes_count {
                let next_state = token(&mut input, "next state")?;
                let probability = token(&mut input, "outcome probability")?;
                outcomes.push(GenerationOutcomeV1 {
                    probability,
                    next_state,
                });
            }
            refinements.push(GenerationRefinementV1 {
                cost_units,
                utility_charge,
                outcomes,
            });
        }
        states.push(GenerationStateV1 {
            emit_utility,
            emit_units,
            refinements,
        });
    }
    if input.next().is_some() {
        return Err("unexpected trailing token".into());
    }
    let utility = if eta == 0.0 {
        GenerationUtilityV1::ExpectedValue
    } else {
        GenerationUtilityV1::Entropic { risk_aversion: eta }
    };
    let solution = solve_generation_control_v1(GenerationControlModelV1 {
        states,
        budget_units: budget,
        horizon,
        utility,
    })
    .map_err(|error| format!("model: {error}"))?;
    let mut output = io::BufWriter::new(io::stdout().lock());
    writeln!(output, "steps\tbudget\tstate\taction\tvalue\tcost_units")
        .map_err(|error| format!("stdout: {error}"))?;
    for steps in 0..=horizon {
        for available in 0..=budget {
            for state in 0..count {
                let decision = solution
                    .decision(steps, available, state)
                    .map_err(|error| format!("query: {error}"))?;
                match decision {
                    Some(choice) => {
                        let action = match choice.action {
                            GenerationActionV1::Emit => "emit".into(),
                            GenerationActionV1::Refine(index) => format!("refine:{index}"),
                        };
                        writeln!(
                            output,
                            "{steps}\t{available}\t{state}\t{action}\t{:.16e}\t{}",
                            choice.value, choice.cost_units
                        )
                    }
                    None => writeln!(output, "{steps}\t{available}\t{state}\tinfeasible\tNA\tNA"),
                }
                .map_err(|error| format!("stdout: {error}"))?;
            }
        }
    }
    output.flush().map_err(|error| format!("stdout: {error}"))
}

fn main() {
    if let Err(error) = run() {
        eprintln!("native_control: {error}");
        std::process::exit(2);
    }
}
