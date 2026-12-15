//! Helpers from the frozen original Digits example.
//! Original measured/final bytes and helper provenance remain in the supplement.
//! The identity driver echoes current request identity; this adaptation is not
//! covered by the original measurements. See HELPER_ORIGIN.json and SOURCE_MAP.json.

use std::collections::BTreeMap;
use std::error::Error;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

pub(crate) type Result<T> = std::result::Result<T, Box<dyn Error>>;
pub(crate) type Times = BTreeMap<String, u128>;
pub(crate) const Q: i64 = 1 << 24;
pub(crate) const D: usize = 64;
pub(crate) const P: usize = D + 1;
pub(crate) const K: usize = 11;

#[derive(Clone, Deserialize)]
pub(crate) struct Row {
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

pub(crate) fn add(times: &mut Times, name: &str, started: Instant) {
    *times.entry(name.to_owned()).or_default() += started.elapsed().as_nanos();
}

pub(crate) fn samples(
    rows: &[Row],
    head: &CellHeadV1,
    source: Digest32,
) -> Result<Vec<CellHeadFitSampleV1>> {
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

pub(crate) fn coefficients(head: &CellHeadV1) -> Vec<f64> {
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

pub(crate) fn frozen(parent: &CellHeadV1, theta: &[f64]) -> Result<CellHeadArtifactV1> {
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

pub(crate) fn plan() -> CellHeadRidgePlanV1 {
    CellHeadRidgePlanV1 {
        ridge: 1.0,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    }
}

pub(crate) fn cold(
    artifact: &CellHeadArtifactV1,
    path: &Path,
    times: &mut Times,
) -> Result<CellHeadV1> {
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

pub(crate) fn evaluate(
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

pub(crate) fn gram(parent: &CellHeadV1, train: &[CellHeadFitSampleV1]) -> (Vec<f64>, Vec<f64>) {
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

pub(crate) fn multiply(h: &[f64], theta: &[f64]) -> Vec<f64> {
    let mut result = vec![0.0; K * P];
    for row in 0..K {
        for i in 0..P {
            result[row * P + i] = (0..P).map(|j| h[i * P + j] * theta[row * P + j]).sum();
        }
    }
    result
}

pub(crate) fn residual(h: &[f64], b: &[f64], theta: &[f64]) -> f64 {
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
