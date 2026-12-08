//! Research-only live encoder and source-bound numerical persistence probe.
//! No training, policy, calibration or adoption owners are invoked.
use super::model::ObservedGoalErrorModelV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwareInferenceRequestV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_process::SoftwarePredictionProcessConfigV1;
use crate::cell_semantic_process::SoftwarePredictionProcessV1;
use crate::cell_semantic_process::read_pinned;
use crate::cell_semantic_process::write_new;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use serde_json::json;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;
use std::time::Duration;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    python: PathBuf,
    project_root: PathBuf,
    assets: PathBuf,
    assets_sha256: String,
    checkpoint: PathBuf,
    checkpoint_sha256: String,
    source_manifest: PathBuf,
    source_manifest_sha256: String,
    request: PathBuf,
    request_sha256: String,
    readouts: Vec<String>,
    output: PathBuf,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Snapshot {
    readout: String,
    model_sha256: String,
    parameter_sha256: String,
    model_file: String,
    parameter_file: String,
    score_bits: Vec<String>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Completion {
    schema: String,
    config_sha256: String,
    source_sha256: String,
    checkpoint_sha256: String,
    models: Vec<Snapshot>,
}

fn digest(value: &str) -> SemanticPredictionResultV1<Digest32> {
    Ok(Digest32::from_str(value)?)
}
fn load(path: &Path, pin: &str) -> SemanticPredictionResultV1<Vec<u8>> {
    let maximum = 1024 * 1024;
    read_pinned(path, digest(pin)?, maximum)
}
fn scores(
    model: &ObservedGoalErrorModelV1,
    obs: &SoftwarePredictionObservationV1,
) -> SemanticPredictionResultV1<(Vec<String>, serde_json::Value)> {
    let mut bits = Vec::new();
    let mut candidates = Vec::new();
    for a in obs.activations() {
        if a.values().len() != 1024 || !a.values().iter().any(|x| *x < 0.0) {
            return Err("complete signed 1024D real features required".into());
        }
        let bound = model.estimate_semantic_candidate_v1(obs, a.candidate_id())?;
        let raw = model.estimate_goal_error(a.values())?;
        if bound.to_bits() != raw.to_bits() {
            return Err("source-bound and raw calculation differ".into());
        }
        let bit = format!("{:016x}", bound.to_bits());
        bits.push(bit.clone());
        candidates.push(json!({"candidate_id":a.candidate_id(),"width":a.values().len(),
            "tensor_f32le_sha256":a.tensor_digest().to_string(),"raw_goal_error":bound,"score_f64_bits":bit,
            "feature_operation_id":a.feature_operation_id(),"prediction_operation_id":a.prediction_operation_id()}));
    }
    Ok((
        bits,
        json!({"target":model.target_semantics(),"generation":model.generation(),
        "readout":model.original_readout()?.to_string(),"model_sha256":model.digest()?.to_string(),
        "numerical_sha256":model.numerical_digest().to_string(),"candidates":candidates}),
    ))
}
pub fn run() -> SemanticPredictionResultV1<()> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 || !matches!(args[1].as_str(), "live" | "cold") {
        return Err("usage: probe live|cold config.json [completion-sha256]".into());
    }
    let config_bytes = std::fs::read(&args[2])?;
    let config: Config = serde_json::from_slice(&config_bytes)?;
    if config.readouts.len() != 2 || config.readouts[0] == config.readouts[1] {
        return Err("exact two distinct original readouts required".into());
    }
    let pins: BTreeMap<PathBuf, String> = serde_json::from_slice(&load(
        &config.source_manifest,
        &config.source_manifest_sha256,
    )?)?;
    let source_pins = pins
        .into_iter()
        .map(|(p, h)| Ok((p, digest(&h)?)))
        .collect::<SemanticPredictionResultV1<BTreeMap<_, _>>>()?;
    let request: SoftwareInferenceRequestV1 =
        serde_json::from_slice(&load(&config.request, &config.request_sha256)?)?;
    let checkpoint = load(&config.checkpoint, &config.checkpoint_sha256)?;
    let process = SoftwarePredictionProcessV1::new(SoftwarePredictionProcessConfigV1 {
        python: config.python,
        project_root: config.project_root,
        assets: config.assets,
        assets_digest: digest(&config.assets_sha256)?,
        checkpoint: config.checkpoint,
        checkpoint_digest: digest(&config.checkpoint_sha256)?,
        source_pins,
        maximum_elapsed: Duration::from_secs(600),
    })?;
    let attempt = config.output.join("live-attempt");
    let live = args[1] == "live";
    if live {
        std::fs::create_dir(&config.output)?;
    }
    let observation = if live {
        process.predict_in_new_directory(request, &attempt)?
    } else {
        process.recover_completed(request, &attempt)?
    };
    if observation.cost().forward_passes != 2 || observation.cost().assessments != 2 {
        return Err("exactly two genuine encoder forwards required".into());
    }
    let mut reports = Vec::new();
    let completion_pin;
    if live {
        let mut snapshots = Vec::new();
        for (index, readout) in config.readouts.iter().enumerate() {
            let model = ObservedGoalErrorModelV1::from_frozen_readout(
                &checkpoint,
                digest(&config.checkpoint_sha256)?,
                digest(readout)?,
            )?;
            let (bits, report) = scores(&model, &observation)?;
            let model_file = format!("model-{index}.json");
            let parameter_file = format!("model-{index}.f64le");
            let model_bytes = serde_json::to_vec(&model)?;
            let parameter_bytes = model.parameter_bytes();
            write_new(&config.output.join(&model_file), &model_bytes)?;
            write_new(&config.output.join(&parameter_file), &parameter_bytes)?;
            snapshots.push(Snapshot {
                readout: readout.clone(),
                model_sha256: Digest32::of_bytes(&model_bytes).to_string(),
                parameter_sha256: Digest32::of_bytes(&parameter_bytes).to_string(),
                model_file,
                parameter_file,
                score_bits: bits,
            });
            reports.push(report);
        }
        let completion = Completion {
            schema: "hepta.real-encoder-research-persistence.v1".into(),
            config_sha256: Digest32::of_bytes(&config_bytes).to_string(),
            source_sha256: observation.source_digest().to_string(),
            checkpoint_sha256: config.checkpoint_sha256.clone(),
            models: snapshots,
        };
        let bytes = serde_json::to_vec(&completion)?;
        completion_pin = Digest32::of_bytes(&bytes).to_string();
        write_new(&config.output.join("completion.json"), &bytes)?;
    } else {
        completion_pin = args
            .get(3)
            .ok_or("externally pinned cold completion required")?
            .clone();
        let completion: Completion = serde_json::from_slice(&load(
            &config.output.join("completion.json"),
            &completion_pin,
        )?)?;
        if completion.schema != "hepta.real-encoder-research-persistence.v1"
            || completion.config_sha256 != Digest32::of_bytes(&config_bytes).to_string()
            || completion.source_sha256 != observation.source_digest().to_string()
            || completion.checkpoint_sha256 != config.checkpoint_sha256
            || completion.models.len() != 2
        {
            return Err("cold persistence source identity differs".into());
        }
        for (index, saved) in completion.models.iter().enumerate() {
            if saved.readout != config.readouts[index]
                || saved.model_file != format!("model-{index}.json")
                || saved.parameter_file != format!("model-{index}.f64le")
            {
                return Err("cold model identity or path differs".into());
            }
            let model_bytes = load(&config.output.join(&saved.model_file), &saved.model_sha256)?;
            let parameters = load(
                &config.output.join(&saved.parameter_file),
                &saved.parameter_sha256,
            )?;
            let mut model: ObservedGoalErrorModelV1 = serde_json::from_slice(&model_bytes)?;
            model.restore_parameters(&parameters)?;
            if model.digest()?.to_string() != saved.model_sha256
                || model.numerical_digest().to_string() != saved.parameter_sha256
                || model.original_readout()?.to_string() != saved.readout
            {
                return Err("exact cold parameter restore differs".into());
            }
            let (bits, report) = scores(&model, &observation)?;
            if bits != saved.score_bits {
                return Err("cold source-bound score bits differ".into());
            }
            reports.push(report);
        }
    }
    let report = json!({"schema":"hepta.real-encoder-source-bound-probe.v1","status":"COMPLETED",
        "mode":args[1],"completion_sha256":completion_pin,"source_sha256":observation.source_digest().to_string(),
        "checkpoint_sha256":observation.checkpoint_digest().to_string(),"base_sha256":observation.base_digest().to_string(),
        "implementation_sha256":observation.implementation_digest().to_string(),"encoder_identity":observation.encoder(),
        "original_process_elapsed_ns":observation.process_elapsed_nanos(),"original_service_seconds":observation.measured_service_seconds(),
        "recorded_source_cost":{"forwards":observation.cost().forward_passes,"assessments":observation.cost().assessments,
            "input_tokens":observation.cost().input_tokens},
        "new_forwards_in_this_process":if live {2} else {0},"models":reports,
        "model_updates":0,"independent_evaluation_cases":0,"actor_programs_executed":0,"adoption_calls":0,
        "scope":"actual encoder, source-bound raw GoalError inference and exact research-model persistence; no training, calibration, model quality, policy adoption or RSI claim"});
    let name = if live {
        "live-result.json"
    } else {
        "cold-result.json"
    };
    write_new(
        &config.output.join(name),
        &serde_json::to_vec_pretty(&report)?,
    )?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
