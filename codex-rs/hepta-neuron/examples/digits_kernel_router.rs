//! Frozen public-data research: integer Cauchy features route two fixed heads.
//! The topology is authored. This example grants no Replay, adoption or reward.
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::io::Read;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

#[path = "digits_kernel_router/encoder.rs"]
mod kernel;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
use kernel::D;
use kernel::Q;
const THRESHOLDS: [i64; 7] = [-Q, -Q / 2, -Q / 4, 0, Q / 4, Q / 2, Q];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    index: u64,
    pixels: Vec<i64>,
    label: usize,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    rows: Vec<Row>,
}

fn read_bounded(path: &Path, maximum: usize) -> Result<Vec<u8>> {
    let mut raw = Vec::new();
    fs::File::open(path)?
        .take((maximum + 1) as u64)
        .read_to_end(&mut raw)?;
    if raw.len() > maximum {
        return Err("research input byte bound".into());
    }
    Ok(raw)
}

fn write_new(path: &Path, raw: &[u8]) -> Result<()> {
    let mut file = fs::File::create_new(path)?;
    file.write_all(raw)?;
    file.sync_all()?;
    Ok(())
}

fn read_input(path: &str, schema: &str, maximum: usize) -> Result<(Input, Digest32)> {
    let raw = read_bounded(Path::new(path), /*maximum*/ 1_048_576)?;
    let input: Input = serde_json::from_slice(&raw)?;
    let mut ids = BTreeSet::new();
    let mut pixels = BTreeSet::new();
    if input.schema != schema || input.rows.is_empty() || input.rows.len() > maximum {
        return Err("research input schema/count".into());
    }
    for row in &input.rows {
        if row.label >= 10
            || row.pixels.len() != D
            || row.pixels.iter().any(|v| !(0..=16).contains(v))
            || !ids.insert(row.index)
            || !pixels.insert(row.pixels.clone())
        {
            return Err("research row identity/domain".into());
        }
    }
    Ok((input, Digest32::of_bytes(&raw)))
}

fn prepare(args: &[String], output: &Path) -> Result<Value> {
    let started = Instant::now();
    let (input, source) = read_input(
        &args[2],
        "hepta.digits-router.training.v1",
        kernel::TRAINING_ROWS,
    )?;
    let rows: Vec<_> = input
        .rows
        .iter()
        .map(|r| (r.index, r.pixels.as_slice()))
        .collect();
    let (encoder, preparation) = kernel::prepare(&rows)?;
    let path = output.join("encoder.json");
    write_new(&path, encoder.bytes())?;
    let raw = read_bounded(&path, kernel::MAX_ENCODER_BYTES)?;
    let (cold, decoded) = kernel::Encoder::from_bytes(&raw)?;
    if cold.bytes() != encoder.bytes() {
        return Err("kernel cold encoder identity".into());
    }
    Ok(json!({
        "schema":"hepta.digits-kernel-router.prepare.v1", "authority":"DENY_ALL",
        "input_sha256":source.to_string(), "rows":input.rows.len(), "centers":kernel::CENTERS,
        "encoder_sha256":encoder.digest().to_string(), "encoder_digest":encoder.digest().to_string(),
        "training_input_digest":encoder.training_input_digest().to_string(),
        "scale_squared_q48":encoder.scale_squared_q48(),
        "encoder_artifact_bytes":encoder.bytes().len(), "center_word_bytes":kernel::CENTER_WORD_BYTES,
        "encoder_preparation":preparation, "encoder_cold_decode":decoded,
        "total_before_result_write_nanos":started.elapsed().as_nanos()
    }))
}

struct IdentityPixels;
impl SharedEncoderDriver for IdentityPixels {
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

fn features<E: SharedEncoderDriver>(
    head: &CellHeadV1,
    row: &Row,
    owner: &mut SharedEncoderOwnerV1<E>,
) -> Result<SharedFeatureBatchV1> {
    let input: Vec<i64> = row.pixels.iter().map(|pixel| pixel * (Q / 16)).collect();
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("kernel-router-row-{}", row.index))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}

fn fit(args: &[String], output: &Path) -> Result<Value> {
    let started = Instant::now();
    let ridge: f64 = args[5].parse()?;
    if ![0.01, 0.1, 1.0, 10.0].contains(&ridge) {
        return Err("ridge outside frozen grid".into());
    }
    let (input, source) = read_input(
        &args[2],
        "hepta.digits-router.training.v1",
        kernel::TRAINING_ROWS,
    )?;
    let raw = read_bounded(Path::new(&args[3]), kernel::MAX_ENCODER_BYTES)?;
    let (encoder, decoded) = kernel::Encoder::from_bytes(&raw)?;
    let rows: Vec<_> = input
        .rows
        .iter()
        .map(|r| (r.index, r.pixels.as_slice()))
        .collect();
    let (rebuilt, preparation) = kernel::prepare(&rows)?;
    if rebuilt.bytes() != raw {
        return Err("kernel training encoder reconstruction".into());
    }
    drop(rebuilt);
    let cell = StableId::new("public-digits-kernel-router")?;
    let generation = Generation::new(/*value*/ 1)?;
    let weights = vec![0; 4 * D];
    let bias = vec![0; 4];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder.digest(),
        D,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    let parent = CellHeadV1::new(
        cell,
        generation,
        encoder.digest(),
        digest,
        D,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    )?;
    let mut owner = SharedEncoderOwnerV1::new(
        encoder.digest(),
        generation,
        kernel::Driver::new(encoder.clone()),
    )?;
    let mut samples = Vec::with_capacity(input.rows.len());
    for row in &input.rows {
        let mut targets = vec![0; 3];
        targets[usize::from(row.label >= 5)] = Q;
        samples.push(CellHeadFitSampleV1 {
            row_id: Digest32::of_parts(&[source.as_array(), &row.index.to_be_bytes()]),
            source_digest: source,
            features: features(&parent, row, &mut owner)?,
            targets_q24: targets,
        });
    }
    let result = fit_cell_head_ridge(
        &parent,
        &CellHeadRidgePlanV1 {
            ridge,
            maximum_parameter_delta_q24: 16 * Q,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 100_000_000,
        },
        &samples,
    )?;
    let payload = result.artifact().to_bytes()?;
    let path = output.join("artifact.json");
    write_new(&path, &payload)?;
    let cold = CellHeadArtifactV1::from_bytes(&read_bounded(&path, /*maximum*/ 1_048_576)?)?;
    if cold != *result.artifact() {
        return Err("kernel router cold identity".into());
    }
    let receipt = result.receipt();
    Ok(json!({
        "schema":"hepta.digits-kernel-router.fit.v1", "authority":"DENY_ALL",
        "ridge":ridge, "rows":input.rows.len(), "encoder_forwards":samples.len(),
        "input_sha256":source.to_string(), "artifact_sha256":Digest32::of_bytes(&payload).to_string(),
        "head_digest":cold.head().head_digest().to_string(),
        "encoder_sha256":encoder.digest().to_string(), "encoder_digest":encoder.digest().to_string(),
        "training_input_digest":encoder.training_input_digest().to_string(),
        "encoder_artifact_bytes":encoder.bytes().len(), "center_word_bytes":kernel::CENTER_WORD_BYTES,
        "encoder_preparation":preparation, "encoder_cold_decode":decoded,
        "router_encoder":owner.into_driver().cost(),
        "training_digest":receipt.training_digest.to_string(), "plan_digest":receipt.plan_digest.to_string(),
        "solver_multiply_adds":receipt.solver_multiply_adds,
        "solver_payload_bytes_bound":receipt.solver_payload_bytes_bound,
        "condition_estimate":receipt.condition_estimate,
        "maximum_relative_residual":receipt.maximum_relative_residual,
        "fit_elapsed_nanos":receipt.fit_elapsed_nanos,
        "total_before_result_write_nanos":started.elapsed().as_nanos()
    }))
}

fn argmax(values: &[i64], first: usize) -> usize {
    let mut selected = first;
    for action in first + 1..values.len() {
        if values[action] > values[selected] {
            selected = action;
        }
    }
    selected
}

fn predict(args: &[String]) -> Result<Value> {
    let started = Instant::now();
    let calibrated = match args[1].as_str() {
        "predict" => false,
        "predict_calibrated" => true,
        _ => return Err("unknown prediction profile".into()),
    };
    let threshold: i64 = args[8].parse()?;
    let threshold_allowed = if calibrated {
        (-Q..=Q).contains(&threshold)
    } else {
        THRESHOLDS.contains(&threshold)
    };
    let variant = args[7].as_str();
    let intervention = args[9].as_str();
    if !threshold_allowed
        || !["full", "new_only"].contains(&variant)
        || !["intact", "cut_parent", "cut_child", "mismatch"].contains(&intervention)
    {
        return Err(if calibrated {
            "route outside calibrated protocol"
        } else {
            "route outside frozen protocol"
        }
        .into());
    }
    let (input, source) = read_input(
        &args[2],
        "hepta.digits-router.evaluation.v1",
        /*maximum*/ 4096,
    )?;
    let raw_parent = read_bounded(Path::new(&args[3]), /*maximum*/ 1_048_576)?;
    let raw_child = read_bounded(Path::new(&args[4]), /*maximum*/ 1_048_576)?;
    let raw_router = read_bounded(Path::new(&args[5]), /*maximum*/ 1_048_576)?;
    let raw_encoder = read_bounded(Path::new(&args[6]), kernel::MAX_ENCODER_BYTES)?;
    let (encoder, decoded) = kernel::Encoder::from_bytes(&raw_encoder)?;
    let parent = CellHeadArtifactV1::from_bytes(&raw_parent)?.into_head();
    let child = CellHeadArtifactV1::from_bytes(&raw_child)?.into_head();
    let router = CellHeadArtifactV1::from_bytes(&raw_router)?.into_head();
    if router.encoder_digest() != encoder.digest() {
        return Err("kernel router encoder identity".into());
    }
    let identity = Digest32::of_bytes(b"hepta.public-digits.pixel-over-16.identity.v1");
    if parent.input_width() != D
        || child.input_width() != D
        || router.input_width() != D
        || parent.action_width() != 10
        || child.action_width() != 10
        || router.action_width() != 2
        || parent.cell_id() != child.cell_id()
        || parent.cell_id().as_str() != "public-digits-head"
        || router.cell_id().as_str() != "public-digits-kernel-router"
        || parent.generation().get() != 2
        || child.generation().get() != 3
        || router.generation().get() != 2
        || parent.encoder_digest() != identity
        || child.encoder_digest() != identity
    {
        return Err("kernel circuit artifact coordinates".into());
    }
    let mut parent_owner =
        SharedEncoderOwnerV1::new(identity, parent.generation(), IdentityPixels)?;
    let mut child_owner = SharedEncoderOwnerV1::new(identity, child.generation(), IdentityPixels)?;
    let mut router_owner = SharedEncoderOwnerV1::new(
        encoder.digest(),
        router.generation(),
        kernel::Driver::new(encoder.clone()),
    )?;
    let mut outputs = Vec::with_capacity(input.rows.len());
    for row in &input.rows {
        let p = parent.evaluate(&features(&parent, row, &mut parent_owner)?)?;
        let c = child.evaluate(&features(&child, row, &mut child_owner)?)?;
        let r = router.evaluate(&features(&router, row, &mut router_owner)?)?;
        if [p.abstain, c.abstain, r.abstain].contains(&true)
            || [p.uncertainty_q24, c.uncertainty_q24, r.uncertainty_q24]
                .iter()
                .any(|v| *v != 0)
        {
            return Err("fixed uncertainty/abstention changed".into());
        }
        outputs.push((
            p.action_logits_q24,
            c.action_logits_q24,
            r.action_logits_q24,
        ));
    }
    let mut predictions = Vec::with_capacity(input.rows.len());
    for (index, row) in input.rows.iter().enumerate() {
        let (parent, child, route) = &outputs[index];
        let gate = if intervention == "mismatch" {
            &outputs[(index + input.rows.len() / 2) % input.rows.len()].2
        } else {
            route
        };
        let child_selected = match intervention {
            "cut_parent" => true,
            "cut_child" => false,
            "intact" | "mismatch" => {
                i128::from(gate[1]) - i128::from(gate[0]) > i128::from(threshold)
            }
            _ => return Err("invalid intervention".into()),
        };
        let parent_prediction = argmax(parent, /*first*/ 0);
        let child_prediction = argmax(child, if variant == "new_only" { 5 } else { 0 });
        predictions.push(json!({
            "index":row.index, "actual":row.label, "child_selected":child_selected,
            "parent":parent_prediction, "child":child_prediction,
            "predicted":if child_selected { child_prediction } else { parent_prediction },
            "route_margin_q24":(i128::from(gate[1]) - i128::from(gate[0])).to_string()
        }));
    }
    let mut result = json!({
        "schema":if calibrated { "hepta.digits-kernel-router.calibrated-predictions.v1" } else { "hepta.digits-kernel-router.predictions.v1" },
        "authority":"DENY_ALL",
        "input_sha256":source.to_string(), "variant":variant, "threshold_q24":threshold, "intervention":intervention,
        "parent_sha256":Digest32::of_bytes(&raw_parent).to_string(),
        "child_sha256":Digest32::of_bytes(&raw_child).to_string(),
        "router_sha256":Digest32::of_bytes(&raw_router).to_string(),
        "encoder_sha256":encoder.digest().to_string(), "encoder_digest":encoder.digest().to_string(),
        "training_input_digest":encoder.training_input_digest().to_string(),
        "encoder_artifact_bytes":encoder.bytes().len(), "center_word_bytes":kernel::CENTER_WORD_BYTES,
        "encoder_cold_decode":decoded, "router_encoder":router_owner.into_driver().cost(),
        "encoder_forwards":input.rows.len() * 3, "head_forwards":input.rows.len() * 3,
        "predictions":predictions, "total_before_result_write_nanos":started.elapsed().as_nanos(),
        "execution_scope":"all three heads and encoders execute; includes 4096 distance terms plus 64 divisions per router input; no sparse-speed claim"
    });
    if calibrated {
        result["calibration_profile"] =
            json!("hepta.digits-kernel-router.continuous-integer-calibration.v1");
    }
    Ok(result)
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(/*index*/ 1).map(String::as_str);
    let output = match mode {
        Some("prepare") if args.len() == 4 => Path::new(&args[3]),
        Some("fit") if args.len() == 6 => Path::new(&args[4]),
        Some("predict" | "predict_calibrated") if args.len() == 11 => Path::new(&args[10]),
        _ => return Err("usage: digits_kernel_router prepare TRAIN OUT | fit TRAIN ENCODER OUT RIDGE | predict or predict_calibrated DATA PARENT CHILD ROUTER ENCODER VARIANT THRESHOLD INTERVENTION OUT".into()),
    };
    fs::create_dir(output)?;
    let result = match mode {
        Some("prepare") => prepare(&args, output)?,
        Some("fit") => fit(&args, output)?,
        Some("predict" | "predict_calibrated") => predict(&args)?,
        _ => return Err("unknown mode".into()),
    };
    write_new(
        &output.join("RESULT.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    println!(
        "{}",
        json!({"schema":result["schema"],"result":output.join("RESULT.json"),"authority":"DENY_ALL"})
    );
    Ok(())
}

#[cfg(test)]
#[path = "digits_kernel_router/calibrated_tests.rs"]
mod calibrated_tests;
