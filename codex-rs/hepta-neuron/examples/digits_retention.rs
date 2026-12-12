//! Public-data retention experiment using the existing native dense-head family.
//! Selection and final evaluation are external, with separately frozen splits.

use std::error::Error;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::time::Instant;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::json;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    index: usize,
    pixels: Vec<i64>,
    label: usize,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Anchor {
    index: usize,
    pixels: Vec<i64>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    anchor_weight: f64,
    training: Vec<Row>,
    anchors: Vec<Anchor>,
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

fn features(
    head: &CellHeadV1,
    index: usize,
    pixels: &[i64],
    owner: &mut SharedEncoderOwnerV1<IdentityPixels>,
) -> Result<SharedFeatureBatchV1> {
    if pixels.len() != 64 || pixels.iter().any(|pixel| !(0..=16).contains(pixel)) {
        return Err("invalid digit pixels".into());
    }
    let input: Vec<i64> = pixels.iter().map(|pixel| pixel * (Q / 16)).collect();
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("retention-row-{index}"))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&input),
            input_features_q24: input,
        },
        std::slice::from_ref(head.cell_id()),
    )?)
}

fn main() -> Result<()> {
    let started = Instant::now();
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: digits_retention FIT_JSON PARENT_ARTIFACT NEW_OUTPUT_DIRECTORY".into());
    }
    let output = Path::new(&args[3]);
    fs::create_dir(output)?;
    let raw = fs::read(&args[1])?;
    let source = Digest32::of_bytes(&raw);
    let input: Input = serde_json::from_slice(&raw)?;
    if input.schema != "hepta.digits-retention-fit.v1"
        || input.training.is_empty()
        || input.training.len() + input.anchors.len() > 256
        || input.anchors.is_empty()
        || !input.anchor_weight.is_finite()
        || input.anchor_weight < 0.0
    {
        return Err("invalid frozen retention input".into());
    }
    let parent = CellHeadArtifactV1::from_bytes(&fs::read(&args[2])?)?.into_head();
    if parent.input_width() != 64 || parent.action_width() != 10 {
        return Err("unexpected parent family shape".into());
    }
    let mut owner =
        SharedEncoderOwnerV1::new(parent.encoder_digest(), parent.generation(), IdentityPixels)?;
    let mut training = Vec::new();
    for row in &input.training {
        if row.label >= 10 {
            return Err("invalid training label".into());
        }
        let mut targets = vec![0; 11];
        targets[row.label] = Q;
        training.push(CellHeadFitSampleV1 {
            row_id: Digest32::of_parts(&[source.as_array(), &(row.index as u64).to_be_bytes()]),
            source_digest: source,
            features: features(&parent, row.index, &row.pixels, &mut owner)?,
            targets_q24: targets,
        });
    }
    let mut anchors = Vec::new();
    for row in &input.anchors {
        anchors.push(CellHeadRetentionAnchorV1 {
            row_id: Digest32::of_parts(&[source.as_array(), &(row.index as u64).to_be_bytes()]),
            source_digest: source,
            features: features(&parent, row.index, &row.pixels, &mut owner)?,
        });
    }
    let plan = CellHeadRidgePlanV1 {
        ridge: 1.0,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    };
    let fit = if input.anchor_weight == 0.0 {
        fit_cell_head_ridge(&parent, &plan, &training)?
    } else {
        fit_cell_head_ridge_retained(
            &parent,
            &CellHeadRetentionPlanV1 {
                ridge: plan,
                anchor_weight: input.anchor_weight,
            },
            &training,
            &anchors,
        )?
    };
    let artifact_bytes = fit.artifact().to_bytes()?;
    let artifact_path = output.join("artifact.json");
    let mut file = fs::File::create_new(&artifact_path)?;
    file.write_all(&artifact_bytes)?;
    file.sync_all()?;
    let cold = CellHeadArtifactV1::from_bytes(&fs::read(&artifact_path)?)?;
    if cold != *fit.artifact() {
        return Err("cold readback changed candidate".into());
    }
    let receipt = fit.receipt();
    let record = json!({
        "schema":"hepta.digits-retention-fit-result.v1", "authority":"DENY_ALL",
        "parent_digest":parent.head_digest().to_string(), "head_digest":cold.head().head_digest().to_string(),
        "artifact_sha256":Digest32::of_bytes(&artifact_bytes).to_string(), "input_sha256":source.to_string(),
        "anchor_weight":input.anchor_weight, "new_training_rows":input.training.len(), "supplied_anchor_rows":input.anchors.len(),
        "training_digest":receipt.training_digest.to_string(), "plan_digest":receipt.plan_digest.to_string(),
        "actual_objective_rows":receipt.training_rows, "solver_multiply_adds":receipt.solver_multiply_adds,
        "solver_payload_bytes_bound":receipt.solver_payload_bytes_bound, "fit_elapsed_nanos":receipt.fit_elapsed_nanos,
        "condition_estimate":receipt.condition_estimate, "maximum_relative_residual":receipt.maximum_relative_residual,
        "total_before_result_write_nanos":started.elapsed().as_nanos(),
        "scope":"public fixed encoder; no final split loaded, no production adoption or user identity"
    });
    fs::write(
        output.join("RESULT.json"),
        serde_json::to_vec_pretty(&record)?,
    )?;
    println!("{}", serde_json::to_string(&record)?);
    Ok(())
}
