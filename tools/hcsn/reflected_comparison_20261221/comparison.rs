//! Three-arm matched upper32 comparison. Stage execution requires separate CLI calls.
#![forbid(unsafe_code)]
#![allow(dead_code)]
mod batch;
mod candidates;
mod coordinates;
#[path = "../reflected_network_20261221/data.rs"]
mod data;
mod direct;
#[path = "../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs"]
mod hcsn_qvi;
#[path = "../reflected_network_20261221/network.rs"]
mod network;
mod preflight;
mod records;
#[path = "../reflected_boundary_20261221/reflected_ops.rs"]
mod reflected_ops;
#[path = "../reflected_network_20261221/reverse.rs"]
mod reverse;
mod training;

use data::Data;
use data::Result;
use network::Network;
use records::Ledger;
use std::path::Path;

fn initial(
    initializer: &Path,
    fit_path: &Path,
    development_path: &Path,
    preflight: &Path,
    ledger: &mut Ledger,
) -> Result<(String, bool)> {
    records::require_preflight(preflight, initializer)?;
    let parameters = data::read_initializer(initializer)?;
    let effective = coordinates::extract(&parameters)?;
    let network = Network::from_research_initializer(parameters)?;
    let fit = Data::load(fit_path, 5999)?;
    let development = Data::load(development_path, 1495)?;
    let directory = ledger.directory.clone();
    data::write_parameters(&directory.join("INITIAL.f64le"), &parameters)?;
    records::save_json(
        &directory.join("INITIAL_EFFECTIVE.json"),
        &batch::effective_json(&effective),
    )?;
    let fit_metric = records::evaluate(
        &network,
        &fit,
        &batch::fit_panel(),
        &directory.join("INITIAL_FIT.csv"),
        ledger,
    )?;
    let development_metric = records::evaluate(
        &network,
        &development,
        &(0..development.count).collect::<Vec<_>>(),
        &directory.join("INITIAL_DEVELOPMENT.csv"),
        ledger,
    )?;
    Ok((
        records::object(&[
            ("fit", fit_metric.json()),
            ("development", development_metric.json()),
            (
                "scope",
                records::quote("Shared initial metrics, not repeated by the three arms"),
            ),
        ]),
        true,
    ))
}
fn run() -> Result<()> {
    let arguments = std::env::args().skip(1).collect::<Vec<_>>();
    let valid = match arguments.first().map(String::as_str) {
        Some("preflight") => arguments.len() == 4,
        Some("initial") => arguments.len() == 6,
        Some("arm") => arguments.len() == 7,
        _ => false,
    };
    if !valid {
        return Err("usage: comparison preflight INIT FIT NEWOUT | initial INIT FIT DEV PREFLIGHT_OUT NEWOUT | arm ARM INIT FIT DEV PREFLIGHT_OUT NEWOUT".into());
    }
    let stage = if arguments[0] == "arm" {
        batch::Arm::parse(&arguments[1])?.name()
    } else {
        arguments[0].as_str()
    };
    let mut ledger = Ledger::new(Path::new(arguments.last().unwrap()), stage)?;
    records::save_json(
        &ledger.directory.join("INVOCATION.json"),
        &records::object(&[
            (
                "arguments",
                format!(
                    "[{}]",
                    arguments
                        .iter()
                        .map(|value| records::quote(value))
                        .collect::<Vec<_>>()
                        .join(",")
                ),
            ),
            ("profile", records::quote(network::PROFILE)),
            (
                "purpose",
                records::quote("Frozen fixed-physics research comparison"),
            ),
        ]),
    )?;
    let result = match arguments[0].as_str() {
        "preflight" => preflight::run(
            Path::new(&arguments[1]),
            Path::new(&arguments[2]),
            &mut ledger,
        ),
        "initial" => initial(
            Path::new(&arguments[1]),
            Path::new(&arguments[2]),
            Path::new(&arguments[3]),
            Path::new(&arguments[4]),
            &mut ledger,
        ),
        "arm" => training::run(
            batch::Arm::parse(&arguments[1])?,
            Path::new(&arguments[2]),
            Path::new(&arguments[3]),
            Path::new(&arguments[4]),
            Path::new(&arguments[5]),
            &mut ledger,
        ),
        _ => unreachable!("validated CLI"),
    };
    records::finish(&mut ledger, result)
}
fn main() {
    if let Err(error) = run() {
        eprintln!("{error}");
        std::process::exit(1);
    }
}
