//! Cold research scoring against a separately observed actual semantic input.
//! This exposes numerical change, not an adopted action or calibrated value.

use super::model::ObservedGoalErrorModelV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use codex_hepta_types::Digest32;
use std::path::Path;
use std::time::Instant;

pub fn score_cold_observed_goal_error_v1(
    directory: &Path,
    completion: Digest32,
    observation: &SoftwarePredictionObservationV1,
) -> SemanticPredictionResultV1<serde_json::Value> {
    let started = Instant::now();
    let candidate = super::recover_observed_goal_error_candidate_v1(directory, completion)?;
    let completed: serde_json::Value =
        serde_json::from_slice(&crate::cell_semantic_process::read_pinned(
            &directory.join("completion.json"),
            completion,
            65536,
        )?)?;
    let retained = |name: &str| -> SemanticPredictionResultV1<Vec<u8>> {
        let pin = completed["files"][name]
            .as_str()
            .ok_or("original scoring artifact pin absent")?
            .parse()?;
        crate::cell_semantic_process::read_pinned(&directory.join(name), pin, 1024 * 1024)
    };
    let mut parent: ObservedGoalErrorModelV1 = serde_json::from_slice(&retained("parent.json")?)?;
    parent.restore_parameters(&retained("parent-parameters.f64le")?)?;
    if parent.digest()? != candidate.parent_digest()
        || parent.encoder() != observation.encoder()
        || candidate.model().encoder() != observation.encoder()
        || candidate.model().original_checkpoint()? != observation.checkpoint_digest()
    {
        return Err(
            "cold research scoring changed the parent, encoder or original semantic checkpoint"
                .into(),
        );
    }
    let rows: Vec<super::fit::ObservedGoalErrorRow> =
        serde_json::from_slice(&retained("rows.json")?)?;
    if rows
        .iter()
        .any(|row| row.semantic_source_sha256 == observation.source_digest().to_string())
    {
        return Err(
            "next-source scoring requires a separately recorded semantic invocation".into(),
        );
    }
    let mut predictions = Vec::new();
    for activation in observation.activations() {
        let before = parent.estimate_goal_error(activation.values())?;
        let after = candidate.model().estimate_goal_error(activation.values())?;
        predictions.push(serde_json::json!({ "candidate_id":activation.candidate_id(),
            "feature_operation_id":activation.feature_operation_id(), "tensor_f32le_sha256":activation.tensor_digest().to_string(),
            "parent_uncalibrated_goal_error":before, "candidate_uncalibrated_goal_error":after,
            "parent_f64_bits":format!("{:016x}",before.to_bits()), "candidate_f64_bits":format!("{:016x}",after.to_bits()),
            "actual_numerical_change":after-before }));
    }
    Ok(
        serde_json::json!({ "schema":"hepta.observed-goal-error-next-source-research-scores.v1", "authority":"NO_ADOPTION",
        "score_semantics":"uncalibrated shared binary GoalError research estimate; no selected-policy qualification",
        "completion_sha256":completion.to_string(), "parent_sha256":parent.digest()?.to_string(),
        "candidate_sha256":candidate.model().digest()?.to_string(), "candidate_parameters_sha256":candidate.model().numerical_digest().to_string(),
        "semantic_source_sha256":observation.source_digest().to_string(), "request_id":observation.request().request_id,
        "full1024_source_retained_by_original_owner":true, "predictions":predictions,
        "actual_score_elapsed_nanos":started.elapsed().as_nanos(), "feature_multiply_accumulates":4*1024,
        "original_perception_cost": { "forwards":observation.cost().forward_passes, "prompt_tokens":observation.cost().input_tokens,
            "process_elapsed_nanos":observation.process_elapsed_nanos() },
        "executed_next_programs":0, "observed_next_outcomes":0, "independent_qualification_cases":0 }),
    )
}
