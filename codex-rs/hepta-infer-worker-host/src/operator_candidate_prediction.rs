//! Explicit numerical readout of a retained local candidate; no live adoption.
//! Original capture/Memory permissions are not reconstructed or renewed here.

use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;
use std::time::Instant;

use codex_hepta_agentd::CalibratedCellActivationProfileV1;
use codex_hepta_agentd::descriptive_calibrated_request_from_bytes_v1;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellActionHeadRequestV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_ARTIFACT_BYTES_V1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

use super::operator_action_sample::OperatorResult;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::read_private_config;
use super::operator_runtime_config::OperatorConfigV1;
use super::operator_runtime_owners::new_operator_parent;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PredictionRequestV1 {
    schema: String,
    original_run_root: PathBuf,
    output_root: PathBuf,
    expected_candidate_sha256: String,
    expected_original_config_sha256: String,
    /// Exact existing structured-predecision-request.v1 JSON strings. These
    /// operator descriptions never become observed invocations or teacher labels.
    requests_canonical_json: Vec<String>,
}

pub(crate) fn predict(path: &Path) -> OperatorResult<Value> {
    let started = Instant::now();
    let request_bytes = read_private_config(path)?;
    let request: PredictionRequestV1 = serde_json::from_slice(&request_bytes)?;
    if request.schema != "hepta.operator.candidate-prediction.v1"
        || !(1..=16).contains(&request.requests_canonical_json.len())
        || !request.original_run_root.is_absolute()
        || !request.output_root.is_absolute()
        || request.original_run_root.starts_with(&request.output_root)
        || request.output_root.starts_with(&request.original_run_root)
    {
        return Err("invalid isolated candidate-prediction request".into());
    }
    let (original, config_bytes, config) = preflight_original(&request)?;
    let output = PrivateOperatorDirectoryV1::create(&request.output_root)?;
    output.write_new("original-request.json", &request_bytes)?;
    let mut executed = 0;
    let result = predict_original(
        &request,
        &output,
        &mut executed,
        &original,
        &config_bytes,
        &config,
    );
    let report = match &result {
        Ok(value) => value.clone(),
        Err(error) => json!({
            "schema":"hepta.operator.candidate-prediction.result.v1",
            "status":"refused_or_unknown", "error":error.to_string(),
            "executed_readout_attempts":executed, "automatic_retry":false,
            "provider_calls":0, "training_calls":0, "candidate_adopted":false,
            "independent_usefulness":false, "pouw":false, "authority":"DENY_ALL"
        }),
    };
    output.write_new("result.json", &serde_json::to_vec(&json!({
        "result":report,
        "whole_through_last_receipt_elapsed_nanos":started.elapsed().as_nanos().to_string(),
        "time_scope":"from prediction entry through source reads, preflight, initial request, admission and per-attempt fsync; excludes this final result write"
    }))?)?;
    result
}

fn preflight_original(
    request: &PredictionRequestV1,
) -> OperatorResult<(PrivateOperatorDirectoryV1, Vec<u8>, OperatorConfigV1)> {
    let original = PrivateOperatorDirectoryV1::open_existing(&request.original_run_root)?;
    let config_bytes = original.read_file("original-config.json", /*maximum*/ 1_048_576)?;
    let expected_config: Digest32 = request.expected_original_config_sha256.parse()?;
    if expected_config.is_zero() || Digest32::of_bytes(&config_bytes) != expected_config {
        return Err("original configuration pin differs".into());
    }
    let config: OperatorConfigV1 = serde_json::from_slice(&config_bytes)?;
    config.native()?;
    // Verify an existing canonical private parent before creating any output.
    // A relocated historical fixture may refer to custody that no longer
    // exists; that never grants permission to reopen or reconstruct its owner.
    let parent = request
        .output_root
        .parent()
        .ok_or("prediction output has no parent")?;
    PrivateOperatorDirectoryV1::open_existing(parent)?;
    if config
        .custody_root
        .components()
        .any(|part| matches!(part, std::path::Component::ParentDir))
    {
        return Err("original custody path is not canonical".into());
    }
    let resolved_custody = match config.custody_root.canonicalize() {
        Ok(path) => path,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => config.custody_root.clone(),
        Err(error) => return Err(error.into()),
    };
    for custody in [&config.custody_root, &resolved_custody] {
        if request.output_root.starts_with(custody) || custody.starts_with(&request.output_root) {
            return Err("prediction output overlaps original authority custody".into());
        }
    }
    Ok((original, config_bytes, config))
}

fn predict_original(
    request: &PredictionRequestV1,
    output: &PrivateOperatorDirectoryV1,
    executed: &mut usize,
    original: &PrivateOperatorDirectoryV1,
    config_bytes: &[u8],
    config: &OperatorConfigV1,
) -> OperatorResult<Value> {
    let expected_config: Digest32 = request.expected_original_config_sha256.parse()?;
    let expected_candidate: Digest32 = request.expected_candidate_sha256.parse()?;
    if expected_candidate.is_zero() {
        return Err("candidate content pin is empty".into());
    }
    let completed_bytes = original.read_file("result.json", /*maximum*/ 1_048_576)?;
    let completed: Value = serde_json::from_slice(&completed_bytes)?;
    if completed["result"]["status"] != "completed"
        || completed["result"]["candidate"]["artifact_sha256"] != expected_candidate.to_string()
    {
        return Err("no matching retained completed candidate description".into());
    }
    let candidate_bytes =
        original.read_file("candidate-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?;
    if Digest32::of_bytes(&candidate_bytes) != expected_candidate {
        return Err("candidate content pin differs".into());
    }
    let candidate = CellHeadArtifactV1::from_bytes(&candidate_bytes)?;
    let (parent, mut binding, _) = new_operator_parent(config)?;
    let parent_bytes =
        original.read_file("parent-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?;
    if parent_bytes != parent.to_bytes()? {
        return Err("original parent and complete source interpretation differ".into());
    }
    let head = candidate.head();
    let prior = parent.head();
    let action_parameters = prior.action_width() * prior.input_width();
    if head.cell_id() != prior.cell_id()
        || Some(head.generation().get()) != prior.generation().get().checked_add(1)
        || head.encoder_digest() != prior.encoder_digest()
        || head.input_width() != prior.input_width()
        || head.action_width() != prior.action_width()
        || head.weights_q24()[action_parameters..] != prior.weights_q24()[action_parameters..]
        || head.bias_q24()[prior.action_width()..] != prior.bias_q24()[prior.action_width()..]
        || head.abstain_threshold_q24() != prior.abstain_threshold_q24()
        || completed["result"]["candidate"]["generation"] != head.generation().get()
    {
        return Err("candidate is outside the original action-only successor profile".into());
    }
    let profile = CalibratedCellActivationProfileV1::new(config.profile()?)?;
    let mut ids = BTreeSet::new();
    let mut inputs = BTreeSet::new();
    let mut prepared = Vec::with_capacity(request.requests_canonical_json.len());
    for bytes in &request.requests_canonical_json {
        let decoded = descriptive_calibrated_request_from_bytes_v1(bytes.as_bytes())?;
        let activation = profile.encode(&decoded)?;
        if !ids.insert(decoded.decision_id.clone()) || !inputs.insert(activation.input_digest()) {
            return Err("duplicate prediction request or frozen Q24 input".into());
        }
        let evidence = Digest32::of_parts(&[
            b"hepta.operator.descriptive-prediction-input.v1",
            expected_config.as_array(),
            bytes.as_bytes(),
        ]);
        prepared.push((decoded.decision_id, activation, evidence, bytes));
    }
    output.write_new("original-config.json", config_bytes)?;
    output.write_new("candidate-artifact.json", &candidate_bytes)?;
    output.write_new("original-completion-description.json", &completed_bytes)?;
    let construction_started = Instant::now();
    binding.spec.artifact_digest = expected_candidate;
    let mut port = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &candidate_bytes,
        binding.spec.clone(),
    )?;
    let construction_nanos = construction_started.elapsed().as_nanos().to_string();
    output.write_new("binding.json", &serde_json::to_vec(&json!({
        "candidate_artifact_sha256":expected_candidate.to_string(),
        "original_config_sha256":expected_config.to_string(),
        "source_profile_digest":profile.source_profile_digest().to_string(),
        "ordered_candidates":binding.spec.candidate_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),
        "binding_digest":port.binding().binding_digest.to_string(),
        "head_generation":port.binding().head_generation.get(),
        "feature_generation":port.binding().feature_generation.get(),
        "feature_space_digest":port.binding().feature_space_digest.to_string(),
        "construction_elapsed_nanos":construction_nanos,
        "source_origin":"operator-authored-structured-input-v1",
        "original_completion_is_historical_description":true,
        "current_source_permission_revalidated":false, "authority":"DENY_ALL"
    }))?)?;
    let mut predictions = Vec::with_capacity(prepared.len());
    for (index, (id, activation, evidence, canonical)) in prepared.into_iter().enumerate() {
        let input = CellActionHeadRequestV1 {
            request_id: id.clone(),
            binding_digest: port.binding().binding_digest,
            source_cell_id: StableId::new("operator-authored-calibrated-input")?,
            source_evidence_digest: evidence,
            source_profile_digest: activation.source_profile_digest(),
            input_digest: activation.input_digest(),
            input_q24: activation.values_q24().to_vec(),
        };
        let digest = input.digest_for(port.binding())?;
        output.write_new(&format!("admitted-{index:02}.json"), &serde_json::to_vec(&json!({
            "request_id":id.as_str(), "canonical_request":canonical,
            "request_digest":digest.to_string(), "source_evidence_digest":evidence.to_string(),
            "input_digest":input.input_digest.to_string(), "input_q24":input.input_q24.as_slice(),
            "attempt":1, "automatic_retry":false, "observed_source_authority":false
        }))?)?;
        *executed += 1;
        let attempt = port.execute(&input);
        let prediction = attempt.outcome.as_ref().ok().map(|value| {
            let maximum = value.action_logits_q24.iter().copied().max();
            let winners: Vec<_> = value
                .action_logits_q24
                .iter()
                .enumerate()
                .filter(|(_, score)| Some(**score) == maximum)
                .map(|(slot, _)| slot)
                .collect();
            let selected = if !value.abstain && winners.len() == 1 {
                Some(binding.spec.candidate_ids[winners[0]].as_str())
            } else {
                None
            };
            json!({
                "cell_id":value.cell_id.as_str(), "head_digest":value.head_digest.to_string(),
                "action_digest":value.action_digest.to_string(),
                "action_logits_q24":value.action_logits_q24.as_ref(), "value_q24":value.value_q24,
                "uncertainty_q24":value.uncertainty_q24, "abstain":value.abstain,
                "unique_argmax_if_not_abstaining":selected, "effect_dispatched":false
            })
        });
        let receipt = json!({
            "request_id":id.as_str(), "binding_digest":attempt.binding_digest.to_string(),
            "request_digest":attempt.request_digest.map(|value| value.to_string()),
            "features":attempt.features.as_ref().map(|value| json!({
                "feature_digest":value.feature_digest.to_string(), "values_q24":value.values_q24.as_ref()
            })),
            "prediction":prediction, "error":attempt.outcome.as_ref().err().map(std::string::ToString::to_string),
            "encoder_owner_attempts":attempt.cost.encoder_owner_attempts,
            "head_attempts":attempt.cost.head_attempts,
            "kernel_elapsed_nanos":attempt.cost.elapsed_nanos.to_string(),
            "actual_authority_debug":format!("{:?}", attempt.authority),
            "authority_is_deny_all":attempt.authority == AuthorityPosture::DENY_ALL,
            "candidate_adopted":false
        });
        output.write_new(
            &format!("attempt-{index:02}.json"),
            &serde_json::to_vec(&receipt)?,
        )?;
        if attempt.authority != AuthorityPosture::DENY_ALL || attempt.request_digest != Some(digest)
        {
            return Err("numerical attempt authority or request binding changed".into());
        }
        attempt
            .outcome
            .map_err(|error| format!("numerical readout refused: {error}"))?;
        predictions.push(receipt);
    }
    if original.read_file("original-config.json", /*maximum*/ 1_048_576)? != config_bytes
        || original.read_file("result.json", /*maximum*/ 1_048_576)? != completed_bytes
        || original.read_file("parent-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?
            != parent_bytes
        || original.read_file("candidate-artifact.json", MAX_CELL_HEAD_ARTIFACT_BYTES_V1)?
            != candidate_bytes
    {
        return Err("original descriptive inputs changed during prediction".into());
    }
    original.check()?;
    output.check()?;
    let predictions_bytes = serde_json::to_vec(&predictions)?;
    output.write_new("predictions.json", &predictions_bytes)?;
    Ok(json!({
        "schema":"hepta.operator.candidate-prediction.result.v1", "status":"completed",
        "candidate_artifact_sha256":expected_candidate.to_string(), "predictions":predictions.len(),
        "predictions_sha256":Digest32::of_bytes(&predictions_bytes).to_string(),
        "executed_readout_attempts":executed, "provider_calls":0, "training_calls":0,
        "original_description_bytes_unchanged":true, "automatic_retry":false,
        "candidate_adopted":false, "independent_usefulness":false, "pouw":false,
        "current_source_permission_revalidated":false, "authority":"DENY_ALL"
    }))
}
