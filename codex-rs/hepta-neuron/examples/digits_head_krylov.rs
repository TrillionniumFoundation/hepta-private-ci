//! Supplemental stronger baselines on the already examined frozen Digits split.
//! One new executable; no production activation or large-model training claim.

use std::collections::BTreeMap;
use std::fs;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

#[path = "digits_krylov/fixture.rs"]
mod fixture;
#[path = "digits_krylov/search.rs"]
mod search;
#[path = "digits_krylov/solver.rs"]
mod solver;

use fixture::*;
use search::dev_eligible;
use search::fit_krylov;
use search::require_delta;
use solver::Preconditioner;

const DATA_SHA256: &str = "6a8a3d1b174f9e9a771e4c4b8ef80402aa40285352f0a5f0bc38cff50eb435b8";
const PARENT_SHA256: &str = "070f829890b891f75bef3238f06969914f500be206b23b46e7ff6af624214087";

fn run(args: &[String], times: &mut Times) -> Result<Value> {
    if args.len() != 6 {
        return Err("usage: digits_head_krylov MODE DATA_JSON PARENT_OR_CANDIDATE_JSON OUTPUT_DIRECTORY fit|all".into());
    }
    let mode = args[1].as_str();
    if !["ridge", "cg", "pcg", "eval"].contains(&mode)
        || !["fit", "all"].contains(&args[5].as_str())
    {
        return Err("unknown frozen supplement mode or phase".into());
    }
    let out = Path::new(&args[4]);
    fs::create_dir_all(out)?;
    let reading = Instant::now();
    let raw = fs::read(&args[2])?;
    let source = Digest32::of_bytes(&raw);
    if source.to_string() != DATA_SHA256 {
        return Err("frozen data bytes changed".into());
    }
    let data: BTreeMap<String, Vec<Row>> = serde_json::from_slice(&raw)?;
    for (name, count) in [
        ("parent", 125),
        ("adapt", 250),
        ("dev", 100),
        ("heldout", 250),
        ("retention", 200),
    ] {
        if data.get(name).is_none_or(|rows| rows.len() != count) {
            return Err("frozen split changed".into());
        }
    }
    let parent_raw = fs::read(&args[3])?;
    let parent_file_digest = Digest32::of_bytes(&parent_raw);
    if mode != "eval" && parent_file_digest.to_string() != PARENT_SHA256 {
        return Err("frozen parent bytes changed".into());
    }
    let parent = CellHeadArtifactV1::from_bytes(&parent_raw)?.into_head();
    if parent.input_width() != D
        || parent.action_width() != 10
        || (mode != "eval" && parent.generation().get() != 2)
    {
        return Err("frozen parent shape or generation changed".into());
    }
    add(times, "read_inputs_and_parent_cold_load", reading);
    if mode == "eval" {
        return Ok(
            json!({"mode":mode,"qualified":true,"head_digest":parent.head_digest().to_string(),
            "artifact_digest":parent_file_digest.to_string(),"source_digest":source.to_string(),
            "heldout":evaluate("heldout", &parent, &data["heldout"], source, times)?,
            "retention":evaluate("retention", &parent, &data["retention"], source, times)?}),
        );
    }
    let encoding = Instant::now();
    let train = samples(&data["adapt"], &parent, source)?;
    add(times, "train_fresh_owner_features", encoding);
    let fitting = Instant::now();
    let fit_result = match mode {
        "ridge" => fit_cell_head_ridge(&parent, &plan(), &train).map(|fit| {
            let receipt = fit.receipt();
            let diagnostics = json!({"native_maximum_per_output_residual":receipt.maximum_relative_residual,
                "condition_estimate":receipt.condition_estimate,"solver_payload_bytes_bound":receipt.solver_payload_bytes_bound,
                "solver_multiply_adds":receipt.solver_multiply_adds,"fit_elapsed_nanos":receipt.fit_elapsed_nanos,
                "solver_elapsed_nanos":receipt.solver_elapsed_nanos,"freeze_elapsed_nanos":receipt.freeze_elapsed_nanos,
                "training_digest":receipt.training_digest.to_string(),"plan_digest":receipt.plan_digest.to_string()});
            (fit.artifact().clone(), diagnostics)
        }).map_err(|error| -> Box<dyn std::error::Error> { Box::new(error) }),
        "cg" => fit_krylov(&parent, &train, &data["dev"], source, Preconditioner::Identity, out, times),
        "pcg" => fit_krylov(&parent, &train, &data["dev"], source, Preconditioner::Diagonal, out, times),
        _ => unreachable!("mode was validated before input work"),
    };
    add(times, "fit_or_all_search_inclusive", fitting);
    let (artifact, algorithm) = fit_result?;
    require_delta(&parent, artifact.head())?;
    let loaded = cold(&artifact, &out.join("artifact.json"), times)?;
    if loaded.generation().get() != 3 {
        return Err("candidate generation must be three".into());
    }

    // Identical extra diagnostic work for all arms. Never supplied to a solver.
    let diagnostic = Instant::now();
    let (h, b) = gram(&parent, &train);
    add(times, "common_diagnostic_gram_and_rhs", diagnostic);
    let diagnostic = Instant::now();
    let q24 = residual(&h, &b, &coefficients(&loaded));
    add(times, "common_decoded_q24_residual", diagnostic);
    let train_score = evaluate("train", &loaded, &data["adapt"], source, times)?;
    let dev = evaluate("dev", &loaded, &data["dev"], source, times)?;
    let delta_squared: f64 = coefficients(&loaded)
        .iter()
        .zip(coefficients(&parent))
        .map(|(a, b)| (a - b).powi(/*n*/ 2))
        .sum();
    let qualified = q24.is_finite() && q24 <= 1e-7 && dev_eligible(&dev)?;
    let mut result = json!({"mode":mode,"qualified":qualified,"supplemental_not_blind":true,
        "source_digest":source.to_string(),"parent_digest":parent.head_digest().to_string(),
        "parent_artifact_digest":parent_file_digest.to_string(),"head_digest":loaded.head_digest().to_string(),
        "artifact_digest":Digest32::of_bytes(&artifact.to_bytes()?).to_string(),"generation":loaded.generation().get(),
        "decoded_q24_normalized_residual":q24,"delta_l2":delta_squared.sqrt(),
        "objective_q24_sum":train_score["mse"].as_f64().ok_or("missing train MSE")? * (data["adapt"].len() * K) as f64 + delta_squared,
        "train":train_score,"dev":dev,"algorithm":algorithm,
        "scope":"experimental numerical comparison; no production admission or useful-work authority"});
    if args[5] == "all" && qualified {
        result["heldout"] = evaluate("heldout", &loaded, &data["heldout"], source, times)?;
        result["retention"] = evaluate("retention", &loaded, &data["retention"], source, times)?;
    }
    Ok(result)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let started = Instant::now();
    let mut times = Times::new();
    let mut result = match run(&args, &mut times) {
        Ok(result) => result,
        Err(error) => {
            json!({"qualified":false,"error":error.to_string(),"mode":args.get(/*index*/ 1),"supplemental_not_blind":true})
        }
    };
    result["stage_nanos"] = json!(times);
    result["total_inner_nanos"] = json!(started.elapsed().as_nanos());
    if args.len() == 6 {
        let write_result = serde_json::to_vec_pretty(&result)
            .map_err(|error| error.to_string())
            .and_then(|bytes| {
                fs::write(Path::new(&args[4]).join("result.json"), bytes)
                    .map_err(|error| error.to_string())
            });
        if let Err(error) = write_result {
            eprintln!("result persistence: {error}");
            std::process::exit(/*code*/ 2);
        }
    }
    println!(
        "{}",
        json!({"mode":result["mode"],"qualified":result["qualified"],"error":result["error"],
        "head_digest":result["head_digest"],"total_inner_nanos":result["total_inner_nanos"]})
    );
    if result["qualified"] != true {
        std::process::exit(/*code*/ 2);
    }
}
