//! Actual native fitting and cold loading. Dataset digests describe bytes only.
use std::fs;
use std::path::Path;

use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadFitSampleV1;
use codex_hepta_neuron::CellHeadFitV1;
use codex_hepta_neuron::CellHeadRidgePlanV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use codex_hepta_neuron::fit_cell_head_ridge;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

use super::contract::Meter;
use super::contract::Q;
use super::contract::Result;
use super::contract::Times;
use super::contract::timed;
use super::contract::write_bytes;
use super::fixture::InputPair;
use super::fixture::sender_inputs;
use super::message::Encoder;
use super::message::Encoding;

pub struct Fitted {
    pub fit: CellHeadFitV1,
    pub head: CellHeadV1,
    pub report: Value,
    pub changed: usize,
}

pub fn fixed_head(
    cell: &str,
    encoding: Encoding,
    action: &[i64],
    action_bias: i64,
) -> Result<CellHeadV1> {
    let width = match encoding {
        Encoding::Scalar => 1,
        Encoding::Pair | Encoding::SparsePair => 2,
    };
    if action.len() != width {
        return Err("fixed numerical head shape".into());
    }
    let generation = Generation::new(1)?;
    let cell = StableId::new(cell)?;
    let mut weights = vec![0; width * 3];
    weights[..width].copy_from_slice(action);
    let bias = vec![action_bias, 0, 0];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoding.digest(),
        width,
        /*action_width*/ 1,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ 0,
    );
    Ok(CellHeadV1::new(
        cell,
        generation,
        encoding.digest(),
        digest,
        width,
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    )?)
}

pub fn sample(
    input: &InputPair,
    source: Digest32,
    features: SharedFeatureBatchV1,
    target_q24: i64,
) -> CellHeadFitSampleV1 {
    CellHeadFitSampleV1 {
        row_id: Digest32::of_parts(&[source.as_array(), input.digest().as_array()]),
        source_digest: source,
        features,
        targets_q24: vec![target_q24, 0],
    }
}

pub fn cold(
    artifact: &CellHeadArtifactV1,
    path: &Path,
    meter: &Meter,
    times: &mut Times,
) -> Result<CellHeadV1> {
    let bytes = timed(times, "artifact_serialize", || Ok(artifact.to_bytes()?))?;
    timed(times, "artifact_write_and_file_sync", || {
        write_bytes(path, &bytes)?;
        Ok(())
    })?;
    let decoded = timed(times, "artifact_read_and_native_decode", || {
        meter.hit("native_artifact_decode_calls");
        Ok(CellHeadArtifactV1::from_bytes(&fs::read(path)?)?)
    })?;
    if decoded != *artifact {
        return Err("cold-loaded artifact differs".into());
    }
    Ok(decoded.into_head())
}

pub fn fit(
    parent: CellHeadV1,
    samples: &[CellHeadFitSampleV1],
    path: &Path,
    meter: &Meter,
    times: &mut Times,
) -> Result<Fitted> {
    let plan = CellHeadRidgePlanV1 {
        ridge: 1.0 / 4096.0,
        maximum_parameter_delta_q24: 8 * Q,
        maximum_solver_payload_bytes: 4096,
        maximum_solver_multiply_adds: 10_000,
    };
    let fit = timed(times, "native_ridge_fit_inclusive", || {
        meter.hit("native_ridge_fit_calls");
        Ok(fit_cell_head_ridge(&parent, &plan, samples)?)
    })?;
    let head = cold(fit.artifact(), path, meter, times)?;
    let changed = parent
        .weights_q24()
        .iter()
        .chain(parent.bias_q24())
        .zip(head.weights_q24().iter().chain(head.bias_q24()))
        .filter(|(a, b)| a != b)
        .count();
    let receipt = fit.receipt();
    let report = json!({
        "parent_digest": parent.head_digest().to_string(), "head_digest": head.head_digest().to_string(),
        "artifact_digest": Digest32::of_bytes(&fit.artifact().to_bytes()?).to_string(),
        "training_digest": receipt.training_digest.to_string(), "plan_digest": receipt.plan_digest.to_string(),
        "rows": receipt.training_rows, "changed_parameters": changed, "cold_load_exact": true,
        "condition_estimate": receipt.condition_estimate, "native_residual": receipt.maximum_relative_residual,
        "solver_payload_bytes_bound": receipt.solver_payload_bytes_bound, "solver_terms": receipt.solver_multiply_adds,
        "native_fit_nanos_nested": receipt.fit_elapsed_nanos, "native_solver_nanos_nested": receipt.solver_elapsed_nanos,
        "authority": "DENY_ALL"
    });
    Ok(Fitted {
        fit,
        head,
        report,
        changed,
    })
}

pub fn sender(
    directory: &Path,
    source: Digest32,
    meter: &Meter,
    times: &mut Times,
) -> Result<Fitted> {
    let parent = fixed_head("cell-a", Encoding::Scalar, &[0], /*action_bias*/ 0)?;
    let samples = timed(times, "sender_training_features", || {
        let mut encoder = Encoder::new(Encoding::Scalar, parent.generation(), meter)?;
        sender_inputs()
            .iter()
            .map(|input| {
                let features = encoder.encode(input.index, vec![input.a_q24], parent.cell_id())?;
                Ok(sample(input, source, features, input.a_q24))
            })
            .collect::<Result<Vec<_>>>()
    })?;
    fit(
        parent,
        &samples,
        &directory.join("artifact.json"),
        meter,
        times,
    )
}
