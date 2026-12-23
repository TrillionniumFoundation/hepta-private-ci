//! Cold consumer of the actual compact-field neuron crate API.
use std::error::Error;
use std::fs::File;
use std::io::Read;

use codex_hepta_neuron::HcsnNative24CompactPredictionErrorV1;
use codex_hepta_neuron::HcsnNative24CompactProfileV1;
use codex_hepta_neuron::HcsnNative24CompactScopeV1;
use codex_hepta_neuron::HcsnNative24CompactV1;
use serde_json::json;

const EDITS: [[f64; 2]; 5] = [[0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [1.0, 1.0], [2.0, 0.0]];
const PRESERVED: [[f64; 2]; 6] = [
    [2.0, 1.0],
    [0.0, 2.0],
    [1.0, 2.0],
    [2.0, 2.0],
    [3.0, 0.0],
    [3.0, 1.0],
];

fn bit(value: f64) -> String {
    format!("{:016x}", value.to_bits())
}

fn run() -> Result<(), Box<dyn Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 8 {
        return Err("usage: native24_compact_cold ARTIFACT PIN SOURCE RESULT PROTOCOL BOUNDARY candidate|baseline".into());
    }
    let scope = HcsnNative24CompactScopeV1 {
        artifact: args[2].parse()?,
        profile: HcsnNative24CompactProfileV1::CompactNodalHostF64,
        construction_source: args[3].parse()?,
        construction_result: args[4].parse()?,
        construction_protocol: args[5].parse()?,
        boundary: args[6].parse()?,
    };
    let mut bytes = Vec::new();
    File::open(&args[1])?
        .take(/*limit*/ 241)
        .read_to_end(&mut bytes)?;
    let model = HcsnNative24CompactV1::load(&bytes, scope)?;
    let predictions = match args[7].as_str() {
        "candidate" => {
            let mut contexts = [[0.0; 2]; 11];
            contexts[..5].copy_from_slice(&EDITS);
            contexts[5..].copy_from_slice(&PRESERVED);
            model.predict_contexts(contexts)?.to_vec()
        }
        "baseline" => model.predict_contexts(PRESERVED)?.to_vec(),
        _ => return Err("invalid evaluation panel".into()),
    };
    let contexts: Vec<_> = predictions.iter().enumerate().map(|(index, row)| {
        let cells: Vec<_> = row.cells.iter().enumerate().map(|(cell_index, cell)| {
            json!({"cell_index": cell_index, "eta_bits": bit(cell.eta), "tanh_bits": bit(cell.tanh),
                "drift_bits": bit(cell.drift), "probability_bits": bit(cell.upper_probability)})
        }).collect();
        let role = if args[7] == "candidate" && index < 5 { "edit_target" } else { "preserved_observation" };
        json!({"context_index": index, "context": row.context, "role": role, "cells": cells, "output_bits": bit(row.terminal)})
    }).collect();
    let weights: Vec<_> = model
        .parameter_bits()
        .into_iter()
        .map(|value| format!("{value:016x}"))
        .collect();
    println!(
        "{}",
        json!({
            "schema": "hepta.neuron.native24-compact.cold.v1", "panel": args[7],
            "artifact_sha256": scope.artifact.to_string(), "profile_sha256": scope.profile.digest().to_string(),
            "construction_source_freeze_sha256": scope.construction_source.to_string(),
            "construction_result_sha256": scope.construction_result.to_string(),
            "construction_protocol_sha256": scope.construction_protocol.to_string(), "boundary_sha256": scope.boundary.to_string(),
            "loaded_weight_bits": weights, "contexts": contexts, "process_id": std::process::id(),
            "new_native_upper_calls": predictions.len() * 2, "native_upper_attempts": predictions.len() * 2,
            "new_cyclic_outputs": predictions.len(), "new_inverse_solves": 0, "new_weight_updates": 0,
            "physical_decentralized_training_claim": false, "production_adoption": false
        })
    );
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        let (stage, attempts, completed) =
            match error.downcast_ref::<HcsnNative24CompactPredictionErrorV1>() {
                Some(failure) => (
                    "predict",
                    failure.native_upper_attempts,
                    failure.completed_outputs,
                ),
                None => ("before_predict", 0, 0),
            };
        eprintln!(
            "{}",
            json!({"schema": "hepta.neuron.native24-compact.cold-failure.v1", "stage": stage,
            "cause": error.to_string(), "native_upper_attempts": attempts, "completed_outputs": completed})
        );
        std::process::exit(2);
    }
}
