//! Line-oriented differential test driver. See OUTPUT_BELLMAN.md.
#![forbid(unsafe_code)]

use std::error::Error;
use std::io;
use std::io::BufRead;
use std::io::Write;
use std::str::FromStr;
use std::str::SplitWhitespace;

#[path = "../../../codex-rs/hepta-ndu/src/output_bellman.rs"]
pub mod output_bellman;

use output_bellman::solve_output_portfolio_v1;
use output_bellman::OutputActionV1;
use output_bellman::OutputBranchV1;
use output_bellman::OutputOfferV1;
use output_bellman::OutputPlanError;
use output_bellman::OutputProblemV1;
use output_bellman::OutputStateV1;

type Parsed<T> = Result<T, Box<dyn Error>>;

fn read<T: FromStr>(row: &mut SplitWhitespace<'_>) -> Parsed<T> {
    row.next()
        .ok_or("short row")?
        .parse()
        .map_err(|_| "malformed field".into())
}

fn finish(mut row: SplitWhitespace<'_>) -> Parsed<()> {
    if row.next().is_some() {
        return Err("trailing field".into());
    }
    Ok(())
}

fn request(
    header: &str,
    lines: &mut impl Iterator<Item = io::Result<String>>,
) -> Parsed<OutputProblemV1> {
    let mut row = header.split_whitespace();
    if row.next() != Some("P") {
        return Err("expected problem".into());
    }
    let count: usize = read(&mut row)?;
    if !(1..=4096).contains(&count) {
        return Err("invalid graph size".into());
    }
    let initial = OutputStateV1 {
        node: read(&mut row)?,
        remaining_macs: read(&mut row)?,
        remaining_refinements: read(&mut row)?,
    };
    let required_mask = read(&mut row)?;
    let gamma = read(&mut row)?;
    let discount = read(&mut row)?;
    finish(row)?;
    let mut nodes = Vec::with_capacity(count);
    let mut edges = 0;
    for _ in 0..count {
        let line = lines.next().ok_or("missing node")??;
        let mut row = line.split_whitespace();
        if row.next() != Some("N") {
            return Err("expected node".into());
        }
        let n: usize = read(&mut row)?;
        if n > 30 {
            return Err("too many actions".into());
        }
        finish(row)?;
        let mut offers = Vec::with_capacity(n);
        for _ in 0..n {
            let line = lines.next().ok_or("missing action")??;
            let mut row = line.split_whitespace();
            let action = match row.next() {
                Some("E") => OutputActionV1::Emit(read(&mut row)?),
                Some("R") => OutputActionV1::Refine(read(&mut row)?),
                _ => return Err("expected offer".into()),
            };
            let cost_macs = read(&mut row)?;
            let utility = read(&mut row)?;
            let mut branches = Vec::new();
            if let OutputActionV1::Refine(_) = action {
                let k: usize = read(&mut row)?;
                if !(1..=128).contains(&k) || edges + k > 65_536 {
                    return Err("invalid branch count".into());
                }
                edges += k;
                for _ in 0..k {
                    branches.push(OutputBranchV1 {
                        successor: read(&mut row)?,
                        weight: read(&mut row)?,
                    });
                }
            }
            finish(row)?;
            offers.push(OutputOfferV1 {
                action,
                cost_macs,
                utility,
                branches,
            });
        }
        nodes.push(offers);
    }
    Ok(OutputProblemV1 {
        initial,
        required_mask,
        gamma,
        discount,
        nodes,
    })
}

fn action_id(action: OutputActionV1) -> String {
    match action {
        OutputActionV1::Emit(mask) => format!("E {mask}"),
        OutputActionV1::Refine(mask) => format!("R {mask}"),
    }
}

fn main() -> Parsed<()> {
    let mut lines = io::stdin().lock().lines();
    let mut out = io::BufWriter::new(io::stdout().lock());
    while let Some(header) = lines.next() {
        let problem = request(&header?, &mut lines)?;
        match solve_output_portfolio_v1(&problem) {
            Err(OutputPlanError::Infeasible) => writeln!(out, "INFEASIBLE")?,
            Err(error) => return Err(error.into()),
            Ok(plan) => {
                let d = plan.decision(problem.initial).ok_or("missing root")?;
                writeln!(
                    out,
                    "V {:.17e} {} {}",
                    d.value,
                    action_id(d.action),
                    d.cost_macs
                )?;
                for (&action, q) in &d.q_values {
                    writeln!(out, "Q {} {q:.17e}", action_id(action))?;
                }
                writeln!(out, "END")?;
            }
        }
        out.flush()?;
    }
    Ok(())
}
