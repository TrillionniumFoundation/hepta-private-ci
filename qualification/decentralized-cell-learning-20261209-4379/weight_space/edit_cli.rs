//! Text transport for cross-language qualification; not a production endpoint.
#[path = "edit_admissibility.rs"]
mod edit_admissibility;
use edit_admissibility::solve_edit;
use edit_admissibility::Outcome;
use edit_admissibility::Rat;
use std::io::Read;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut input = String::new();
    std::io::stdin()
        .take(1_048_577)
        .read_to_string(&mut input)?;
    if input.len() > 1_048_576 {
        return Err("input budget".into());
    }
    let mut tokens = input.split_whitespace();
    let mut size = || {
        tokens
            .next()
            .ok_or("missing shape")?
            .parse::<usize>()
            .map_err(|_| "shape")
    };
    let (d, g, k, m) = (size()?, size()?, size()?, size()?);
    if d > 32 || g.checked_add(k).ok_or("overflow")? > 96 || m > 16 {
        return Err("shape budget".into());
    }
    let mut matrix = |rows, width| -> Result<Vec<Vec<Rat>>, Box<dyn std::error::Error>> {
        let mut values = Vec::new();
        for _ in 0..rows {
            let mut row = Vec::new();
            for _ in 0..width {
                let token = tokens.next().ok_or("missing scalar")?;
                let (n, den) = token.split_once('/').ok_or("scalar syntax")?;
                row.push(Rat::new(n.parse()?, den.parse()?).map_err(|e| format!("{e:?}"))?);
            }
            values.push(row);
        }
        Ok(values)
    };
    let guards = matrix(g, d)?;
    let keys = matrix(k, d)?;
    let residuals = matrix(k, m)?;
    if tokens.next().is_some() {
        return Err("trailing tokens".into());
    }
    match solve_edit(&guards, &keys, &residuals, d) {
        Ok(Outcome::Admissible(result)) => {
            println!(
                "admissible {} {} {} {}",
                result.guard_rank,
                result.joint_rank,
                result.free_dimensions_per_output,
                result.squared_norm
            );
            for row in result.delta {
                println!(
                    "{}",
                    row.iter()
                        .map(ToString::to_string)
                        .collect::<Vec<_>>()
                        .join(" ")
                );
            }
        }
        Ok(Outcome::Incompatible(result)) => {
            println!("incompatible");
            println!(
                "{}",
                result
                    .coefficients
                    .iter()
                    .map(ToString::to_string)
                    .collect::<Vec<_>>()
                    .join(" ")
            );
            println!(
                "{}",
                result
                    .target_contradiction
                    .iter()
                    .map(ToString::to_string)
                    .collect::<Vec<_>>()
                    .join(" ")
            );
        }
        Err(error) => println!("error {error:?}"),
    }
    Ok(())
}
