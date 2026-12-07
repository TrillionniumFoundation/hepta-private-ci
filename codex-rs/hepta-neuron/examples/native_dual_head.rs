//! Bounded research executable for precomputed features; no adoption or grants.
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;
use std::fs;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::time::Instant;
const Q: i64 = 1 << 24;
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    id: String,
    features_q24: Vec<i64>,
    action: Option<usize>,
}

#[derive(Clone, Copy)]
enum Targets {
    Required,
    Absent,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    profile: String,
    encoder_context: String,
    source_context: String,
    input_width: usize,
    action_width: usize,
    parent_action_weights_q24: Vec<i64>,
    parent_action_bias_q24: Vec<i64>,
    ridge: f64,
    maximum_solver_payload_bytes: u64,
    maximum_solver_multiply_adds: u64,
    train: Vec<Row>,
    validation: Vec<Row>,
}

struct PrecomputedEncoder;
impl SharedEncoderDriver for PrecomputedEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> std::result::Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn rows(
    head: &CellHeadV1,
    source: Digest32,
    input: &[Row],
    targets: Targets,
) -> Result<Vec<CellHeadFitSampleV1>> {
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), PrecomputedEncoder)?;
    input
        .iter()
        .map(|row| {
            if row.id.is_empty()
                || row.id.len() > 128
                || row.features_q24.len() != head.input_width()
            {
                return Err("row boundary".into());
            }
            let features = owner.encode_for_cells(
                &SharedEncoderRequestV1 {
                    request_id: StableId::new(format!("execution:{}", row.id))?,
                    generation: head.generation(),
                    encoder_digest: head.encoder_digest(),
                    input_digest: canonical_shared_encoder_input_digest_v1(&row.features_q24),
                    input_features_q24: row.features_q24.clone(),
                },
                std::slice::from_ref(head.cell_id()),
            )?;
            let targets_q24 = match (targets, row.action) {
                (Targets::Required, Some(action)) if action < head.action_width() => {
                    let mut values = vec![0; head.action_width()];
                    values[action] = Q;
                    values
                }
                (Targets::Absent, None) => Vec::new(),
                _ => return Err("action labels do not match the declared profile".into()),
            };
            Ok(CellHeadFitSampleV1 {
                row_id: Digest32::of_bytes(row.id.as_bytes()),
                source_digest: source,
                features,
                targets_q24,
            })
        })
        .collect()
}

fn predict(head: &CellHeadV1, samples: &[CellHeadFitSampleV1]) -> Result<Vec<Vec<i64>>> {
    samples
        .iter()
        .map(|row| Ok(head.evaluate(&row.features)?.action_logits_q24.to_vec()))
        .collect()
}

fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn run(input_path: &Path, output: &Path) -> Result<()> {
    let started = Instant::now();
    let file = fs::File::open(input_path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() > 32 * 1024 * 1024 {
        return Err("input byte bound".into());
    }
    let mut bytes = Vec::new();
    file.take(32 * 1024 * 1024 + 1).read_to_end(&mut bytes)?;
    if bytes.len() > 32 * 1024 * 1024 {
        return Err("input changed byte bound".into());
    }
    let input: Input = serde_json::from_slice(&bytes)?;
    let (d, k) = (input.input_width, input.action_width);
    let targets = match input.profile.as_str() {
        "native-dual-head-study-v1" => Targets::Required,
        "native-feature-map-only-v1" => Targets::Absent,
        _ => return Err("unknown profile".into()),
    };
    if !(1..=4096).contains(&d)
        || !(1..=16).contains(&k)
        || !(1..=256).contains(&input.train.len())
        || !(1..=256).contains(&input.validation.len())
        || input.parent_action_weights_q24.len() != d * k
        || input.parent_action_bias_q24.len() != k
        || input.encoder_context.is_empty()
        || input.encoder_context.len() > 4096
        || input.source_context.is_empty()
        || input.source_context.len() > 4096
    {
        return Err("input shape/profile bound".into());
    }
    fs::create_dir(output)?;
    write_new(&output.join("INPUT.json"), &bytes)?;
    let cell = StableId::new("cell:dual-head-study")?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = Digest32::of_bytes(input.encoder_context.as_bytes());
    let source = Digest32::of_bytes(input.source_context.as_bytes());
    let mut weights = input.parent_action_weights_q24;
    weights.resize((k + 2) * d, /*value*/ 0);
    let mut bias = input.parent_action_bias_q24;
    bias.resize(k + 2, /*value*/ 0);
    bias[k + 1] = Q / 2;
    let digest =
        canonical_cell_head_digest_v1(&cell, generation, encoder, d, k, &weights, &bias, Q);
    let parent = CellHeadV1::new(cell, generation, encoder, digest, d, k, weights, bias, Q)?;
    write_new(
        &output.join("PARENT.json"),
        &CellHeadArtifactV1::from_head(parent.clone()).to_bytes()?,
    )?;
    let training = rows(&parent, source, &input.train, targets)?;
    let validation_parent = rows(&parent, source, &input.validation, targets)?;
    let parent_train = predict(&parent, &training)?;
    let parent_validation = predict(&parent, &validation_parent)?;
    if matches!(targets, Targets::Absent) {
        let result = json!({"profile":input.profile,"fit_count":0,"backward_calls":0,
            "provider_calls":0,"action_labels_supplied":false,"precomputed_encoder_only":true,
            "parent_train":parent_train,"parent_validation":parent_validation,
            "elapsed_nanos_before_result_write":started.elapsed().as_nanos(),
            "adoption":false,"usefulness_qualified":false});
        write_new(
            &output.join("MAP.json"),
            &serde_json::to_vec_pretty(&result)?,
        )?;
        println!("{}", serde_json::to_string(&result)?);
        return Ok(());
    }
    let plan = CellHeadRidgePlanV1 {
        ridge: input.ridge,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: input.maximum_solver_payload_bytes,
        maximum_solver_multiply_adds: input.maximum_solver_multiply_adds,
    };
    let fit = fit_cell_head_action_only_dual_ridge(&parent, &plan, &training)?;
    write_new(&output.join("CANDIDATE.json"), &fit.artifact().to_bytes()?)?;
    let loaded =
        CellHeadArtifactV1::from_bytes(&fs::read(output.join("CANDIDATE.json"))?)?.into_head();
    let candidate_train = predict(
        &loaded,
        &rows(&loaded, source, &input.train, Targets::Required)?,
    )?;
    let validation = rows(&loaded, source, &input.validation, Targets::Required)?;
    let candidate_validation = predict(&loaded, &validation)?;
    let heldout = fit.evaluate_holdout(&loaded, &validation)?;
    let receipt = fit.receipt();
    let result = json!({
        "profile": receipt.objective_profile, "training_authority": "DENY_ALL",
        "precomputed_encoder_only": true, "provider_calls": 0, "backward_calls": 0,
        "fit_count": 1, "input_width": d, "action_width": k,
        "training_rows": input.train.len(), "validation_rows": input.validation.len(),
        "parent_train": parent_train, "parent_validation": parent_validation,
        "candidate_train": candidate_train, "candidate_validation": candidate_validation,
        "plan_digest": receipt.fit.plan_digest.as_array(),
        "training_digest": receipt.fit.training_digest.as_array(),
        "dual_condition_estimate": receipt.fit.condition_estimate,
        "dual_maximum_relative_residual": receipt.fit.maximum_relative_residual,
        "solver_payload_bytes_bound": receipt.fit.solver_payload_bytes_bound,
        "solver_multiply_adds": receipt.fit.solver_multiply_adds,
        "fit_elapsed_nanos": receipt.fit.fit_elapsed_nanos,
        "solver_elapsed_nanos": receipt.fit.solver_elapsed_nanos,
        "freeze_elapsed_nanos": receipt.fit.freeze_elapsed_nanos,
        "validation_squared_error_q48": heldout.squared_error_q48,
        "elapsed_nanos_before_result_write": started.elapsed().as_nanos(),
        "adoption": false, "usefulness_qualified": false,
    });
    write_new(
        &output.join("RESULT.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    println!("{}", serde_json::to_string(&result)?);
    Ok(())
}

fn main() {
    let args: Vec<_> = std::env::args_os().collect();
    if args.len() != 3 {
        eprintln!("usage: native_dual_head INPUT.json NEW_OUTPUT_DIR");
        std::process::exit(/*code*/ 2);
    }
    if let Err(error) = run(Path::new(&args[1]), Path::new(&args[2])) {
        eprintln!("native dual head refused: {error}");
        std::process::exit(/*code*/ 1);
    }
}

#[cfg(test)]
#[path = "support/native_dual_head_tests.rs"]
mod tests;
