//! Cold qualification consumer of the actual exported neuron crate API.
use std::error::Error;
use std::fs::File;
use std::io::Read;

use codex_hepta_neuron::HcsnNative24CyclicProfileV1;
use codex_hepta_neuron::HcsnNative24CyclicScopeV1;
use codex_hepta_neuron::HcsnNative24CyclicV1;
use serde_json::json;

fn bit(value: f64) -> String {
    format!("{:016x}", value.to_bits())
}

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 8 {
        return Err(
            "usage: native24_cyclic_cold ARTIFACT PIN SESSION SOURCE OWNER0 OWNER1 BOUNDARY".into(),
        );
    }
    let scope = HcsnNative24CyclicScopeV1 {
        artifact: args[2].parse()?,
        profile: HcsnNative24CyclicProfileV1::FixedUpwindHostF64,
        session: args[3].parse()?,
        physical_source: args[4].parse()?,
        owner_results: [args[5].parse()?, args[6].parse()?],
        boundary: args[7].parse()?,
    };
    let mut bytes = Vec::new();
    File::open(&args[1])?
        .take(/*limit*/ 249)
        .read_to_end(&mut bytes)?;
    let model = HcsnNative24CyclicV1::load(&bytes, scope)?;
    let predictions = model.predict_fixed_contexts()?;
    let contexts: Vec<_> = predictions
        .iter()
        .enumerate()
        .map(|(i, row)| {
            let cells: Vec<_> = row
                .cells
                .iter()
                .enumerate()
                .map(|(owner, cell)| {
                    json!({
                        "owner": owner,
                        "eta_bits": bit(cell.eta),
                        "tanh_bits": bit(cell.tanh),
                        "drift_bits": bit(cell.drift),
                        "probability_bits": bit(cell.upper_probability),
                    })
                })
                .collect();
            json!({"context_index": i, "context": row.context,
            "cells": cells, "output_bits": bit(row.terminal)})
        })
        .collect();
    let weights: Vec<_> = model
        .parameter_bits()
        .into_iter()
        .flatten()
        .map(|value| format!("{value:016x}"))
        .collect();
    println!(
        "{}",
        json!({
            "schema": "hepta.neuron.native24-cyclic.cold.v1",
            "artifact_sha256": scope.artifact.to_string(),
            "profile_sha256": scope.profile.digest().to_string(),
            "session_id": scope.session.to_string(),
            "physical_source_sha256": scope.physical_source.to_string(),
            "owner_result_sha256": scope.owner_results.map(|value| value.to_string()),
            "boundary_sha256": scope.boundary.to_string(),
            "loaded_weight_bits": weights,
            "contexts": contexts,
            "process_id": std::process::id(),
            "new_native_upper_calls": 10,
            "new_cyclic_outputs": 5,
            "new_inverse_solves": 0,
            "new_weight_updates": 0,
            "production_adoption": false,
        })
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("native24 cyclic consumer rejected: {error}");
        std::process::exit(2);
    }
}
