//! A separately identified normalized-BP arm over the unchanged comparison driver.
#![forbid(unsafe_code)]
#![allow(dead_code)]
mod batch;
#[path = "../reflected_comparison_20261221/candidates.rs"]
mod candidates;
#[path = "../reflected_comparison_20261221/coordinates.rs"]
mod coordinates;
#[path = "../reflected_network_20261221/data.rs"]
mod data;
#[path = "../reflected_comparison_20261221/direct.rs"]
mod direct;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "../reflected_network_20261221/network.rs"]
mod network;
#[path = "../reflected_comparison_20261221/batch.rs"]
mod original_batch;
#[path = "../reflected_comparison_20261221/records.rs"]
mod records;
#[path = "../reflected_boundary_20261221/reflected_ops.rs"]
mod reflected_ops;
#[path = "../reflected_network_20261221/reverse.rs"]
mod reverse;
#[cfg(test)]
#[path = "normalization_tests.rs"]
mod tests;
#[path = "../reflected_comparison_20261221/training.rs"]
mod training;

use std::path::Path;
const PARENT_COMMIT: &str = "f3f73e2a24371ddea2d72e50733649bb4c50d298";
const INITIALIZER: &[u8] =
    include_bytes!("../reflected_network_20261221/fixtures/initializer.f64le");

fn run() -> data::Result<()> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    if args.len() != 6 || args[0] != "arm" {
        return Err("usage: normalized arm INIT FIT DEV ORIGINAL_PREFLIGHT NEWOUT".into());
    }
    if std::fs::read(&args[1])? != INITIALIZER {
        return Err("initializer differs from the pinned original warm start".into());
    }
    let mut ledger = records::Ledger::new(Path::new(&args[5]), "normalized_bp_search")?;
    records::save_json(
        &ledger.directory.join("INVOCATION.json"),
        &records::object(&[
            ("parent_commit", records::quote(PARENT_COMMIT)),
            ("method", records::quote("normalized_bp_search")),
            ("profile", records::quote(network::PROFILE)),
            (
                "direction_rule",
                records::quote("D=-0.01*(g/maxabs(g)); zero g remains zero"),
            ),
            ("preflight", records::quote(&args[4])),
            (
                "arguments",
                format!(
                    "[{}]",
                    args.iter()
                        .map(|v| records::quote(v))
                        .collect::<Vec<_>>()
                        .join(",")
                ),
            ),
        ]),
    )?;
    let result = training::run(
        batch::Arm::BpSearch,
        Path::new(&args[1]),
        Path::new(&args[2]),
        Path::new(&args[3]),
        Path::new(&args[4]),
        &mut ledger,
    )
    .map(|(details, passed)| {
        (
            records::object(&[
                ("method", records::quote("normalized_bp_search")),
                ("inherited_training", details),
            ]),
            passed,
        )
    });
    records::finish(&mut ledger, result)
}
fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}
