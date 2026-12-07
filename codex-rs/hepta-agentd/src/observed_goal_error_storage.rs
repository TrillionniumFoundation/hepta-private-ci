//! Durable research completion, with byte-exact numerical cold restoration.
//! A completion is historical evidence only. It grants neither a current source
//! capability nor permission to adopt this unqualified GoalError candidate.

use super::fit::ObservedGoalErrorFitMeasurementsV1;
use super::fit::ObservedGoalErrorRow;
use super::model::ObservedGoalErrorModelV1;
use super::model::RECIPE;
use crate::SemanticPredictionResultV1;
use crate::cell_semantic_process::write_new;
use crate::cell_semantic_wire::require_digest;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Value;
use std::collections::BTreeMap;
use std::fs::File;
use std::path::Path;

#[derive(Clone, Debug)]
pub struct ObservedGoalErrorCandidateV1 {
    model: ObservedGoalErrorModelV1,
    measurements: ObservedGoalErrorFitMeasurementsV1,
    parent: Digest32,
    dataset: Digest32,
    completion: Digest32,
}

impl ObservedGoalErrorCandidateV1 {
    pub fn model(&self) -> &ObservedGoalErrorModelV1 {
        &self.model
    }
    pub fn measurements(&self) -> &ObservedGoalErrorFitMeasurementsV1 {
        &self.measurements
    }
    pub fn parent_digest(&self) -> Digest32 {
        self.parent
    }
    pub fn dataset_digest(&self) -> Digest32 {
        self.dataset
    }
    pub fn completion_digest(&self) -> Digest32 {
        self.completion
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Completion {
    schema: String,
    recipe: String,
    authority: String,
    intent_sha256: String,
    preview_sha256: String,
    parent_sha256: String,
    dataset_sha256: String,
    candidate_sha256: String,
    candidate_parameters_sha256: String,
    files: BTreeMap<String, String>,
}

const FILES: [&str; 13] = [
    "intent.json",
    "parent.json",
    "parent-parameters.f64le",
    "rows.json",
    "sources.json",
    "original-checkpoint.json",
    "original-sources.bin",
    "preview.json",
    "model-lease.json",
    "admitted.json",
    "candidate.json",
    "measurements.json",
    "measurements.f64le",
];

fn bounded_read(path: &Path) -> SemanticPredictionResultV1<Vec<u8>> {
    crate::cell_semantic_process::read_bounded(path, 16 * 1024 * 1024)
}

pub(super) fn persist_candidate(
    directory: &Path,
    intent: &[u8],
    preview: Digest32,
    parent: &ObservedGoalErrorModelV1,
    model: ObservedGoalErrorModelV1,
    measurements: ObservedGoalErrorFitMeasurementsV1,
) -> SemanticPredictionResultV1<ObservedGoalErrorCandidateV1> {
    if bounded_read(&directory.join("intent.json"))? != intent {
        return Err("original admitted research intent changed".into());
    }
    let intent_value: Value = serde_json::from_slice(intent)?;
    let dataset = require_digest(
        intent_value["dataset_sha256"]
            .as_str()
            .ok_or("original dataset absent")?,
    )?;
    let parent_digest = parent.digest()?;
    if intent_value["parent_sha256"] != parent_digest.to_string()
        || intent_value["recipe"] != RECIPE
        || intent_value["authority"] != "NO_ADOPTION"
    {
        return Err("original admitted feedback target or parent changed".into());
    }
    let model_bytes = serde_json::to_vec(&model)?;
    let parameters = model.parameter_bytes();
    write_new(&directory.join("candidate.json"), &model_bytes)?;
    write_new(&directory.join("candidate-parameters.f64le"), &parameters)?;
    write_new(
        &directory.join("measurements.json"),
        &serde_json::to_vec(&measurements)?,
    )?;
    write_new(
        &directory.join("measurements.f64le"),
        &measurements.numerical_bytes(),
    )?;
    let mut files = BTreeMap::new();
    for name in FILES.into_iter().chain(["candidate-parameters.f64le"]) {
        files.insert(
            name.into(),
            Digest32::of_bytes(&bounded_read(&directory.join(name))?).to_string(),
        );
    }
    let completion = Completion {
        schema: "hepta.observed-program-risk-research-completion.v1".into(),
        recipe: RECIPE.into(),
        authority: "NO_ADOPTION".into(),
        intent_sha256: Digest32::of_bytes(intent).to_string(),
        preview_sha256: preview.to_string(),
        parent_sha256: parent_digest.to_string(),
        dataset_sha256: dataset.to_string(),
        candidate_sha256: model.digest()?.to_string(),
        candidate_parameters_sha256: model.numerical_digest().to_string(),
        files,
    };
    // Publication occurs last, inside the live ModelUpdate dispatch boundary.
    // Partial attempts have no completion and cannot restart numerical work.
    File::open(directory)?.sync_all()?;
    let bytes = serde_json::to_vec(&completion)?;
    write_new(&directory.join("completion.json"), &bytes)?;
    File::open(directory)?.sync_all()?;
    Ok(ObservedGoalErrorCandidateV1 {
        model,
        measurements,
        parent: parent_digest,
        dataset,
        completion: Digest32::of_bytes(&bytes),
    })
}

/// Verify one pinned historical completion and recover its exact parameters.
/// Missing/partial files return an error; this never repeats fit or claims a
/// revoked source is current. An independent adoption gate is still required.
pub fn recover_observed_goal_error_candidate_v1(
    directory: &Path,
    expected_completion: Digest32,
) -> SemanticPredictionResultV1<ObservedGoalErrorCandidateV1> {
    if !directory.is_absolute() || expected_completion.is_zero() {
        return Err("exact absolute research recovery pin required".into());
    }
    let bytes = bounded_read(&directory.join("completion.json"))?;
    if Digest32::of_bytes(&bytes) != expected_completion {
        return Err("research completion pin changed".into());
    }
    let completion: Completion = serde_json::from_slice(&bytes)?;
    if completion.schema != "hepta.observed-program-risk-research-completion.v1"
        || completion.recipe != RECIPE
        || completion.authority != "NO_ADOPTION"
        || completion.files.len() != FILES.len() + 1
    {
        return Err("research completion has incompatible target or authority".into());
    }
    let mut files = BTreeMap::new();
    for name in FILES.into_iter().chain(["candidate-parameters.f64le"]) {
        let bytes = bounded_read(&directory.join(name))?;
        if completion.files.get(name) != Some(&Digest32::of_bytes(&bytes).to_string()) {
            return Err("original research artifact changed after completion".into());
        }
        files.insert(name, bytes);
    }
    let intent: Value = serde_json::from_slice(&files["intent.json"])?;
    if Digest32::of_bytes(&files["intent.json"]).to_string() != completion.intent_sha256
        || Digest32::of_bytes(&files["preview.json"]).to_string() != completion.preview_sha256
        || intent["schema"] != "hepta.observed-program-risk-training-intent.v1"
        || intent["recipe"] != RECIPE
        || intent["authority"] != "NO_ADOPTION"
        || intent["unobserved_program_targets"] != "absent"
        || intent["parent_sha256"] != completion.parent_sha256
        || intent["dataset_sha256"] != completion.dataset_sha256
    {
        return Err("research completion differs from original admitted intent".into());
    }
    for (name, field) in [
        ("parent.json", "parent_sha256"),
        ("parent-parameters.f64le", "parent_parameters_sha256"),
        ("rows.json", "rows_sha256"),
        ("sources.json", "sources_sha256"),
        ("original-checkpoint.json", "original_checkpoint_sha256"),
        ("original-sources.bin", "original_source_archive_sha256"),
    ] {
        if Digest32::of_bytes(&files[name]).to_string() != intent[field] {
            return Err("original research source commitment changed".into());
        }
    }
    let mut parent: ObservedGoalErrorModelV1 = serde_json::from_slice(&files["parent.json"])?;
    parent.restore_parameters(&files["parent-parameters.f64le"])?;
    let mut model: ObservedGoalErrorModelV1 = serde_json::from_slice(&files["candidate.json"])?;
    model.restore_parameters(&files["candidate-parameters.f64le"])?;
    if parent.digest()?.to_string() != completion.parent_sha256
        || model.digest()?.to_string() != completion.candidate_sha256
        || model.numerical_digest().to_string() != completion.candidate_parameters_sha256
        || model.generation
            != parent
                .generation
                .checked_add(1)
                .ok_or("research generation overflow")?
        || model.encoder != parent.encoder
        || model.base != parent.base
        || model.mean != parent.mean
        || model.scale != parent.scale
        || model.original_checkpoint()? != parent.original_checkpoint()?
        || model.original_readout()? != parent.original_readout()?
    {
        return Err("cold candidate changed original semantic basis or generation".into());
    }
    let rows: Vec<ObservedGoalErrorRow> = serde_json::from_slice(&files["rows.json"])?;
    if !(1..=16).contains(&rows.len()) {
        return Err("cold observed row count invalid".into());
    }
    for row in &rows {
        parent.normalized(&row.features)?;
        let bytes = row
            .features
            .iter()
            .flat_map(|value| value.to_le_bytes())
            .collect::<Vec<_>>();
        if Digest32::of_bytes(&bytes).to_string() != row.feature_f32le_sha256 {
            return Err("cold selected-program original FP32 tensor changed".into());
        }
    }
    let ledger = intent["ledger_dataset_sha256"]
        .as_str()
        .ok_or("original ledger dataset missing")?;
    let dataset = Digest32::of_bytes(&serde_json::to_vec(&(
        RECIPE,
        completion.parent_sha256.clone(),
        ledger,
        &rows,
    ))?);
    if dataset.to_string() != completion.dataset_sha256 {
        return Err("cold exact observed dataset changed".into());
    }
    let mut measurements: ObservedGoalErrorFitMeasurementsV1 =
        serde_json::from_slice(&files["measurements.json"])?;
    measurements.restore_numbers(&files["measurements.f64le"])?;
    if measurements.observed_programs != rows.len()
        || measurements.fabricated_counterfactual_targets != 0
        || measurements.independent_evaluation_performed
    {
        return Err("training measurement claims incompatible evaluation or targets".into());
    }
    Ok(ObservedGoalErrorCandidateV1 {
        model,
        measurements,
        parent: parent.digest()?,
        dataset,
        completion: expected_completion,
    })
}
