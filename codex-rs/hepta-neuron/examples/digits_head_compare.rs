//! Frozen public-data comparison. No user, adoption, grant, or learned encoder
//! is represented here. Every reported prediction uses the native integer head.

use std::collections::BTreeMap;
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
type Times = BTreeMap<String, u128>;
const Q: i64 = 1 << 24;
const D: usize = 64;
const P: usize = D + 1;
const K: usize = 11;

#[derive(Clone, Deserialize)]
struct Row {
    index: usize,
    label: usize,
    pixels: Vec<i64>,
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

fn add(times: &mut Times, name: &str, started: Instant) {
    *times.entry(name.to_owned()).or_default() += started.elapsed().as_nanos();
}

fn samples(rows: &[Row], head: &CellHeadV1, source: Digest32) -> Result<Vec<CellHeadFitSampleV1>> {
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityPixels)?;
    rows.iter()
        .map(|row| {
            if row.pixels.len() != D
                || row.label >= 10
                || row.pixels.iter().any(|v| !(0..=16).contains(v))
            {
                return Err("invalid frozen public row".into());
            }
            let pixels: Vec<i64> = row.pixels.iter().map(|pixel| pixel * (Q / 16)).collect();
            let request = SharedEncoderRequestV1 {
                request_id: StableId::new(format!("digits-row-{}", row.index))?,
                generation: head.generation(),
                encoder_digest: head.encoder_digest(),
                input_digest: canonical_shared_encoder_input_digest_v1(&pixels),
                input_features_q24: pixels,
            };
            let features =
                owner.encode_for_cells(&request, std::slice::from_ref(head.cell_id()))?;
            let mut targets_q24 = vec![0; K];
            targets_q24[row.label] = Q;
            Ok(CellHeadFitSampleV1 {
                row_id: Digest32::of_parts(&[source.as_array(), &(row.index as u64).to_be_bytes()]),
                source_digest: source,
                features,
                targets_q24,
            })
        })
        .collect()
}

fn coefficients(head: &CellHeadV1) -> Vec<f64> {
    (0..K)
        .flat_map(|row| {
            (0..P).map(move |column| {
                let q = if column == D {
                    head.bias_q24()[row]
                } else {
                    head.weights_q24()[row * D + column]
                };
                q as f64 / Q as f64
            })
        })
        .collect()
}

fn frozen(parent: &CellHeadV1, theta: &[f64]) -> Result<CellHeadArtifactV1> {
    let mut weights = parent.weights_q24().to_vec();
    let mut bias = parent.bias_q24().to_vec();
    for row in 0..K {
        for column in 0..P {
            let value = (theta[row * P + column] * Q as f64).round();
            if !value.is_finite() || value.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err("candidate parameter outside native head bounds".into());
            }
            if column == D {
                bias[row] = value as i64;
            } else {
                weights[row * D + column] = value as i64;
            }
        }
    }
    let generation = parent.generation().next()?;
    let digest = canonical_cell_head_digest_v1(
        parent.cell_id(),
        generation,
        parent.encoder_digest(),
        D,
        /*action_width*/ 10,
        &weights,
        &bias,
        parent.abstain_threshold_q24(),
    );
    let head = CellHeadV1::new(
        parent.cell_id().clone(),
        generation,
        parent.encoder_digest(),
        digest,
        D,
        /*action_width*/ 10,
        weights,
        bias,
        parent.abstain_threshold_q24(),
    )?;
    Ok(CellHeadArtifactV1::from_head(head))
}

fn zero_head() -> Result<CellHeadV1> {
    let cell = StableId::new("public-digits-head")?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = Digest32::of_bytes(b"hepta.public-digits.pixel-over-16.identity.v1");
    let weights = vec![0; (K + 1) * D];
    let bias = vec![0; K + 1];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, D, /*action_width*/ 10, &weights, &bias,
        /*abstain_threshold_q24*/ 0,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, D, /*action_width*/ 10, weights, bias,
        /*abstain_threshold_q24*/ 0,
    )?)
}

fn plan() -> CellHeadRidgePlanV1 {
    CellHeadRidgePlanV1 {
        ridge: 1.0,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    }
}

fn cold(artifact: &CellHeadArtifactV1, path: &Path, times: &mut Times) -> Result<CellHeadV1> {
    let started = Instant::now();
    let bytes = artifact.to_bytes()?;
    add(times, "serialize", started);
    let started = Instant::now();
    let mut file = fs::File::create(path)?;
    file.write_all(&bytes)?;
    file.sync_all()?;
    add(times, "write_and_sync_artifact", started);
    let started = Instant::now();
    let loaded = CellHeadArtifactV1::from_bytes(&fs::read(path)?)?.into_head();
    if loaded.head_digest() != artifact.head().head_digest() {
        return Err("cold artifact identity mismatch".into());
    }
    add(times, "read_and_cold_load", started);
    Ok(loaded)
}

fn evaluate(
    name: &str,
    head: &CellHeadV1,
    rows: &[Row],
    source: Digest32,
    times: &mut Times,
) -> Result<Value> {
    let started = Instant::now();
    let encoded = samples(rows, head, source)?;
    add(times, &format!("{name}_fresh_owner_features"), started);
    let started = Instant::now();
    let mut squared = 0_u128;
    let mut correct = 0;
    let mut predictions = Vec::new();
    for (sample, row) in encoded.iter().zip(rows) {
        let output = head.evaluate(&sample.features)?;
        if output.uncertainty_q24 != 0 || output.abstain {
            return Err("frozen uncertainty behavior changed".into());
        }
        let mut selected = 0;
        for action in 1..10 {
            if output.action_logits_q24[action] > output.action_logits_q24[selected] {
                selected = action;
            }
        }
        correct += usize::from(selected == row.label);
        for (value, target) in output
            .action_logits_q24
            .iter()
            .chain(std::iter::once(&output.value_q24))
            .zip(&sample.targets_q24)
        {
            let error = (i128::from(*value) - i128::from(*target)).unsigned_abs();
            squared += error * error;
        }
        predictions.push(json!({"index":row.index,"actual":row.label,"predicted":selected}));
    }
    add(times, &format!("{name}_native_evaluate"), started);
    Ok(
        json!({"rows":rows.len(),"correct":correct,"accuracy":correct as f64 / rows.len() as f64,
        "squared_error_q48":squared.to_string(),"mse":squared as f64 / (rows.len() * K) as f64 / (Q as f64).powi(/*n*/ 2),"predictions":predictions}),
    )
}

fn gram(parent: &CellHeadV1, train: &[CellHeadFitSampleV1]) -> (Vec<f64>, Vec<f64>) {
    let mut h = vec![0.0; P * P];
    let mut b = vec![0.0; K * P];
    for sample in train {
        let mut z: Vec<f64> = sample
            .features
            .feature_vector_q24()
            .iter()
            .map(|value| *value as f64 / Q as f64)
            .collect();
        z.push(/*value*/ 1.0);
        for i in 0..P {
            for j in 0..P {
                h[i * P + j] += z[i] * z[j];
            }
        }
        for row in 0..K {
            for j in 0..P {
                b[row * P + j] += z[j] * (sample.targets_q24[row] as f64 / Q as f64);
            }
        }
    }
    for j in 0..P {
        h[j * P + j] += 1.0;
    }
    for (value, prior) in b.iter_mut().zip(coefficients(parent)) {
        *value += prior;
    }
    (h, b)
}

fn multiply(h: &[f64], theta: &[f64]) -> Vec<f64> {
    let mut result = vec![0.0; K * P];
    for row in 0..K {
        for i in 0..P {
            result[row * P + i] = (0..P).map(|j| h[i * P + j] * theta[row * P + j]).sum();
        }
    }
    result
}

fn residual(h: &[f64], b: &[f64], theta: &[f64]) -> f64 {
    let error = multiply(h, theta)
        .iter()
        .zip(b)
        .map(|(value, expected)| (value - expected).abs())
        .fold(/*init*/ 0.0, f64::max);
    let norm = h
        .chunks_exact(P)
        .map(|row| row.iter().map(|value| value.abs()).sum::<f64>())
        .fold(/*init*/ 0.0, f64::max);
    let largest = theta
        .iter()
        .map(|value| value.abs())
        .fold(/*init*/ 0.0, f64::max);
    let target = b
        .iter()
        .map(|value| value.abs())
        .fold(/*init*/ 0.0, f64::max);
    error / (norm * largest + target).max(/*other*/ 1.0)
}

fn gradient_descent(
    parent: &CellHeadV1,
    train: &[CellHeadFitSampleV1],
    dev: &[Row],
    source: Digest32,
    reference_accuracy: f64,
    directory: &Path,
    times: &mut Times,
) -> Result<(CellHeadArtifactV1, Value)> {
    let started = Instant::now();
    let (h, b) = gram(parent, train);
    add(times, "gd_gram_and_rhs", started);
    let mut theta = coefficients(parent);
    let mut attempts = Vec::new();
    let mut previous = 0;
    for checkpoint in [64, 256, 1024, 4096] {
        let started = Instant::now();
        for _ in previous..checkpoint {
            let g: Vec<f64> = multiply(&h, &theta)
                .iter()
                .zip(&b)
                .map(|(value, target)| value - target)
                .collect();
            let squared: f64 = g.iter().map(|value| value * value).sum();
            if squared == 0.0 {
                continue;
            }
            let hg = multiply(&h, &g);
            let curvature: f64 = g.iter().zip(&hg).map(|(a, b)| a * b).sum();
            if !squared.is_finite() || !curvature.is_finite() || curvature <= 0.0 {
                return Err("invalid GD line search".into());
            }
            let rate = squared / curvature;
            for (value, gradient) in theta.iter_mut().zip(g) {
                *value -= rate * gradient;
            }
        }
        add(times, "gd_all_steps", started);
        previous = checkpoint;
        let started = Instant::now();
        let normalized = residual(&h, &b, &theta);
        let artifact = frozen(parent, &theta)?;
        add(times, "gd_checkpoint_residual_and_freeze", started);
        let loaded = cold(
            &artifact,
            &directory.join(format!("checkpoint-{checkpoint}.json")),
            times,
        )?;
        let score = evaluate("gd_checkpoint_dev", &loaded, dev, source, times)?;
        let accuracy = score["accuracy"].as_f64().ok_or("missing dev accuracy")?;
        let eligible = normalized <= 1e-7 && accuracy >= reference_accuracy - 0.01;
        attempts.push(
            json!({"steps":checkpoint,"normalized_gradient_residual":normalized,
            "q24_residual":residual(&h,&b,&coefficients(&loaded)),"dev":score,"eligible":eligible,
            "head_digest":loaded.head_digest().to_string(),"cumulative_stage_nanos":times}),
        );
        fs::write(
            directory.join("gd-attempts.json"),
            serde_json::to_vec_pretty(&attempts)?,
        )?;
        if eligible {
            return Ok((
                artifact,
                json!({"selected_steps":checkpoint,"attempts":attempts}),
            ));
        }
    }
    Err("frozen GD budget exhausted without an eligible checkpoint".into())
}

fn random_delta(parent: &CellHeadV1, reference: &CellHeadV1) -> Vec<f64> {
    let prior = coefficients(parent);
    let wanted = coefficients(reference)
        .iter()
        .zip(&prior)
        .map(|(a, b)| (a - b).powi(/*n*/ 2))
        .sum::<f64>()
        .sqrt();
    let mut state = 20261130_u64;
    let mut uniform = || {
        state = state.wrapping_add(/*rhs*/ 0x9e3779b97f4a7c15);
        let mut value = state;
        value = (value ^ (value >> 30)).wrapping_mul(/*rhs*/ 0xbf58476d1ce4e5b9);
        value = (value ^ (value >> 27)).wrapping_mul(/*rhs*/ 0x94d049bb133111eb);
        value ^= value >> 31;
        ((value >> 11) as f64 + 0.5) / 9_007_199_254_740_992.0
    };
    let mut direction: Vec<f64> = (0..K * P)
        .map(|_| {
            let u = uniform();
            let v = uniform();
            (-2.0 * u.ln()).sqrt() * (std::f64::consts::TAU * v).cos()
        })
        .collect();
    let magnitude = direction
        .iter()
        .map(|value| value * value)
        .sum::<f64>()
        .sqrt();
    for (value, base) in direction.iter_mut().zip(prior) {
        *value = base + *value * wanted / magnitude;
    }
    direction
}

fn run(args: &[String]) -> Result<Value> {
    if args.len() != 7 {
        return Err("usage: digits_head_compare MODE DATA_JSON PARENT_JSON REFERENCE_DIRECTORY OUTPUT_DIRECTORY PHASE".into());
    }
    let started = Instant::now();
    let mut times = Times::new();
    let mode = args[1].as_str();
    let out = Path::new(&args[5]);
    fs::create_dir_all(out)?;
    let reading = Instant::now();
    let raw = fs::read(&args[2])?;
    let source = Digest32::of_bytes(&raw);
    let data: BTreeMap<String, Vec<Row>> = serde_json::from_slice(&raw)?;
    let parent = if mode == "parent" {
        zero_head()?
    } else {
        CellHeadArtifactV1::from_bytes(&fs::read(&args[3])?)?.into_head()
    };
    add(&mut times, "read_inputs_and_parent_cold_load", reading);
    if mode == "eval" {
        let heldout = evaluate("heldout", &parent, &data["heldout"], source, &mut times)?;
        let retention = evaluate("retention", &parent, &data["retention"], source, &mut times)?;
        return Ok(
            json!({"mode":mode,"head_digest":parent.head_digest().to_string(),"heldout":heldout,"retention":retention,"stage_nanos":times,"total_inner_nanos":started.elapsed().as_nanos()}),
        );
    }
    let train_rows = &data[if mode == "parent" { "parent" } else { "adapt" }];
    let encoding = Instant::now();
    let train = samples(train_rows, &parent, source)?;
    add(&mut times, "train_fresh_owner_features", encoding);
    let fitting = Instant::now();
    let (artifact, algorithm) = match mode {
        "parent" | "ridge" => {
            let fit = fit_cell_head_ridge(&parent, &plan(), &train)?;
            let receipt = fit.receipt();
            let detail = json!({"solver_payload_bytes_bound":receipt.solver_payload_bytes_bound,
                "solver_multiply_adds":receipt.solver_multiply_adds,"condition_estimate":receipt.condition_estimate,
                "maximum_relative_residual":receipt.maximum_relative_residual,"fit_elapsed_nanos":receipt.fit_elapsed_nanos,
                "solver_elapsed_nanos":receipt.solver_elapsed_nanos,"freeze_elapsed_nanos":receipt.freeze_elapsed_nanos,
                "training_digest":receipt.training_digest.to_string(),"plan_digest":receipt.plan_digest.to_string()});
            (fit.artifact().clone(), detail)
        }
        "noop" => (
            frozen(&parent, &coefficients(&parent))?,
            json!({"learning":false,"generation_advance_only":true}),
        ),
        "random" => {
            let reference = CellHeadArtifactV1::from_bytes(&fs::read(
                Path::new(&args[4]).join("artifact.json"),
            )?)?
            .into_head();
            (
                frozen(&parent, &random_delta(&parent, &reference))?,
                json!({"seed":20261130,"reference_required":true,"resampled":false}),
            )
        }
        "gd" => {
            let reference: Value =
                serde_json::from_slice(&fs::read(Path::new(&args[4]).join("result.json"))?)?;
            let accuracy = reference["dev"]["accuracy"]
                .as_f64()
                .ok_or("reference dev accuracy missing")?;
            gradient_descent(
                &parent,
                &train,
                &data["dev"],
                source,
                accuracy,
                out,
                &mut times,
            )?
        }
        _ => return Err("unknown frozen comparison arm".into()),
    };
    add(&mut times, "fit_or_all_search_inclusive", fitting);
    let loaded = cold(&artifact, &out.join("artifact.json"), &mut times)?;
    if mode != "parent" && loaded.generation().get() != 3 {
        return Err("comparison generations must all be three".into());
    }
    let train_score = evaluate("train", &loaded, train_rows, source, &mut times)?;
    let dev = evaluate("dev", &loaded, &data["dev"], source, &mut times)?;
    let delta_l2_squared: f64 = coefficients(&loaded)
        .iter()
        .zip(coefficients(&parent))
        .map(|(a, b)| (a - b).powi(/*n*/ 2))
        .sum();
    let mut result = json!({"mode":mode,"source_digest":source.to_string(),"parent_digest":parent.head_digest().to_string(),
        "head_digest":loaded.head_digest().to_string(),"generation":loaded.generation().get(),"artifact_digest":Digest32::of_bytes(&artifact.to_bytes()?).to_string(),
        "changed_trainable_coordinates":coefficients(&loaded).iter().zip(coefficients(&parent)).filter(|(a,b)| **a != *b).count(),
        "delta_l2":delta_l2_squared.sqrt(),"objective_q24_sum":train_score["mse"].as_f64().ok_or("missing MSE")? * (train_rows.len() * K) as f64 + delta_l2_squared,
        "train":train_score,"dev":dev,"algorithm":algorithm});
    if args[6] == "all" {
        result["heldout"] = evaluate("heldout", &loaded, &data["heldout"], source, &mut times)?;
        result["retention"] =
            evaluate("retention", &loaded, &data["retention"], source, &mut times)?;
    } else if args[6] != "fit" {
        return Err("phase must be fit or all".into());
    }
    result["stage_nanos"] = json!(times);
    result["total_inner_nanos"] = json!(started.elapsed().as_nanos());
    Ok(result)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    match run(&args) {
        Ok(result) => {
            let written = serde_json::to_vec_pretty(&result).and_then(|bytes| {
                fs::write(Path::new(&args[5]).join("result.json"), bytes)
                    .map_err(serde_json::Error::io)
            });
            if let Err(error) = written {
                eprintln!("{error}");
                std::process::exit(/*code*/ 2);
            }
            println!(
                "{}",
                json!({"mode":result["mode"],"head_digest":result["head_digest"],"total_inner_nanos":result["total_inner_nanos"]})
            );
        }
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(/*code*/ 2);
        }
    }
}
