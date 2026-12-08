//! Frozen research: learn a two-way route between fixed parent and child heads.
//! The topology is authored. Native fits and all predictions use real Q24 owners.
//! This executable has no source consent, adoption, reward, or product authority.
use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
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

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;
const D: usize = 64;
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

fn read_input(path: &str, schema: &str, maximum: usize) -> Result<(Input, Digest32)> {
    let raw = fs::read(path)?;
    if raw.len() > 1_048_576 {
        return Err("research input byte bound".into());
    }
    let input: Input = serde_json::from_slice(&raw)?;
    let mut ids = BTreeSet::new();
    let mut pixels = BTreeSet::new();
    if input.schema != schema || input.rows.is_empty() || input.rows.len() > maximum {
        return Err("research input schema/count".into());
    }
    for row in &input.rows {
        if row.label >= 10
            || row.pixels.len() != D
            || row.pixels.iter().any(|value| !(0..=16).contains(value))
            || !ids.insert(row.index)
            || !pixels.insert(row.pixels.clone())
        {
            return Err("research row identity/domain".into());
        }
    }
    Ok((input, Digest32::of_bytes(&raw)))
}

fn features(
    head: &CellHeadV1,
    row: &Row,
    owner: &mut SharedEncoderOwnerV1<IdentityPixels>,
) -> Result<SharedFeatureBatchV1> {
    let input: Vec<i64> = row.pixels.iter().map(|value| value * (Q / 16)).collect();
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("router-row-{}", row.index))?,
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
    let ridge: f64 = args[4].parse()?;
    if ![0.01, 0.1, 1.0, 10.0].contains(&ridge) {
        return Err("ridge outside frozen grid".into());
    }
    let (input, source) = read_input(
        &args[2],
        "hepta.digits-router.training.v1",
        /*maximum*/ 256,
    )?;
    let cell = StableId::new("public-digits-group-router")?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = Digest32::of_bytes(b"hepta.public-digits.pixel-over-16.identity.v1");
    let weights = vec![0; 4 * D];
    let bias = vec![0; 4];
    let head_digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, D, /*action_width*/ 2, &weights, &bias,
        /*abstain_threshold_q24*/ 0,
    );
    let parent = CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        D,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    )?;
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, IdentityPixels)?;
    let mut samples = Vec::new();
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
    let mut stream = fs::File::create_new(&path)?;
    stream.write_all(&payload)?;
    stream.sync_all()?;
    let cold = CellHeadArtifactV1::from_bytes(&fs::read(&path)?)?;
    if cold != *result.artifact() {
        return Err("router cold identity".into());
    }
    let receipt = result.receipt();
    Ok(json!({
        "schema":"hepta.digits-router.fit.v1", "authority":"DENY_ALL",
        "ridge":ridge, "rows":input.rows.len(), "encoder_forwards":samples.len(),
        "input_sha256":source.to_string(), "artifact_sha256":Digest32::of_bytes(&payload).to_string(),
        "head_digest":cold.head().head_digest().to_string(),
        "training_digest":receipt.training_digest.to_string(),
        "plan_digest":receipt.plan_digest.to_string(),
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
    let threshold: i64 = args[7].parse()?;
    let variant = args[6].as_str();
    let intervention = args[8].as_str();
    if !THRESHOLDS.contains(&threshold)
        || !["full", "new_only"].contains(&variant)
        || !["intact", "cut_parent", "cut_child", "mismatch"].contains(&intervention)
    {
        return Err("route outside frozen protocol".into());
    }
    let (input, source) = read_input(
        &args[2],
        "hepta.digits-router.evaluation.v1",
        /*maximum*/ 4096,
    )?;
    let raw_parent = fs::read(&args[3])?;
    let raw_child = fs::read(&args[4])?;
    let raw_router = fs::read(&args[5])?;
    let parent = CellHeadArtifactV1::from_bytes(&raw_parent)?.into_head();
    let child = CellHeadArtifactV1::from_bytes(&raw_child)?.into_head();
    let router = CellHeadArtifactV1::from_bytes(&raw_router)?.into_head();
    let expected_encoder = Digest32::of_bytes(b"hepta.public-digits.pixel-over-16.identity.v1");
    if parent.input_width() != D
        || child.input_width() != D
        || router.input_width() != D
        || parent.action_width() != 10
        || child.action_width() != 10
        || router.action_width() != 2
        || parent.cell_id() != child.cell_id()
        || parent.cell_id().as_str() != "public-digits-head"
        || router.cell_id().as_str() != "public-digits-group-router"
        || parent.generation().get() != 2
        || child.generation().get() != 3
        || router.generation().get() != 2
        || [
            parent.encoder_digest(),
            child.encoder_digest(),
            router.encoder_digest(),
        ]
        .iter()
        .any(|value| *value != expected_encoder)
    {
        return Err("circuit artifact coordinates".into());
    }
    let mut parent_owner =
        SharedEncoderOwnerV1::new(expected_encoder, parent.generation(), IdentityPixels)?;
    let mut child_owner =
        SharedEncoderOwnerV1::new(expected_encoder, child.generation(), IdentityPixels)?;
    let mut router_owner =
        SharedEncoderOwnerV1::new(expected_encoder, router.generation(), IdentityPixels)?;
    let mut outputs = Vec::new();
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
    let mut predictions = Vec::new();
    for (i, row) in input.rows.iter().enumerate() {
        let (p, c, r) = &outputs[i];
        let gate = if intervention == "mismatch" {
            &outputs[(i + input.rows.len() / 2) % input.rows.len()].2
        } else {
            r
        };
        let child_selected = match intervention {
            "cut_parent" => true,
            "cut_child" => false,
            "intact" | "mismatch" => {
                i128::from(gate[1]) - i128::from(gate[0]) > i128::from(threshold)
            }
            _ => return Err("invalid intervention".into()),
        };
        let parent_prediction = argmax(p, /*first*/ 0);
        let child_prediction = argmax(c, if variant == "new_only" { 5 } else { 0 });
        predictions.push(json!({
            "index":row.index, "actual":row.label, "child_selected":child_selected,
            "parent":parent_prediction, "child":child_prediction,
            "predicted":if child_selected { child_prediction } else { parent_prediction },
            "route_margin_q24":(i128::from(gate[1]) - i128::from(gate[0])).to_string()
        }));
    }
    Ok(json!({
        "schema":"hepta.digits-router.predictions.v1", "authority":"DENY_ALL",
        "input_sha256":source.to_string(), "variant":variant,
        "threshold_q24":threshold, "intervention":intervention,
        "parent_sha256":Digest32::of_bytes(&raw_parent).to_string(),
        "child_sha256":Digest32::of_bytes(&raw_child).to_string(),
        "router_sha256":Digest32::of_bytes(&raw_router).to_string(),
        "encoder_forwards":input.rows.len()*3, "head_forwards":input.rows.len()*3,
        "predictions":predictions, "total_before_result_write_nanos":started.elapsed().as_nanos(),
        "execution_scope":"all three heads run for auditable controls; no sparse-speed claim"
    }))
}

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let mode = args.get(/*index*/ 1).map(String::as_str);
    let output = match mode {
        Some("fit") if args.len() == 5 => Path::new(&args[3]),
        Some("predict") if args.len() == 10 => Path::new(&args[9]),
        _ => return Err("usage: digits_router fit TRAIN OUT RIDGE | predict DATA PARENT CHILD ROUTER VARIANT THRESHOLD INTERVENTION OUT".into()),
    };
    fs::create_dir(output)?;
    let result = match mode {
        Some("fit") => fit(&args, output)?,
        Some("predict") => predict(&args)?,
        _ => return Err("unknown mode".into()),
    };
    fs::write(
        output.join("RESULT.json"),
        serde_json::to_vec_pretty(&result)?,
    )?;
    println!(
        "{}",
        json!({"schema":result["schema"],"result":output.join("RESULT.json"),"authority":"DENY_ALL"})
    );
    Ok(())
}
