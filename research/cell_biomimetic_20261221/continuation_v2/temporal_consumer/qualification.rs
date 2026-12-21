//! Finite fixed-label gate on a task created after both candidate journals close.
//! One task and one out-of-range probe do not estimate deployment calibration.
use super::*;
use codex_hepta_contracts::AuthorityClock;
use temporal_fixture::TemporalCase;

pub(super) struct Qualification {
    pub passed: bool,
    pub bytes: Vec<u8>,
    pub profile: CanonicalPolicyProfileV1,
}

pub(super) fn head_request(
    original: &AgentdObservedInvocationInputV1,
    profile: &CalibratedCellActivationProfileV1,
    binding: &CellActionHeadBindingV1,
) -> PipelineResult<CellActionHeadRequestV1> {
    let request = descriptive_calibrated_request_from_bytes_v1(original.request_bytes())?;
    let input = profile.encode(&request)?;
    Ok(CellActionHeadRequestV1 {
        request_id: request.decision_id,
        binding_digest: binding.binding_digest,
        source_cell_id: binding.head_cell_id.clone(),
        source_evidence_digest: original.anchor().checkpoint_digest,
        source_profile_digest: input.source_profile_digest(),
        input_digest: input.input_digest(),
        input_q24: input.values_q24().to_vec(),
    })
}

pub(super) fn evaluate(
    case: &mut TemporalCase,
    task: &Fresh,
    encoder: &CalibratedCellActivationProfileV1,
    clock: &dyn AuthorityClock,
    frozen_plan: Digest32,
) -> PipelineResult<Qualification> {
    let input = head_request(&task.input, encoder, case.model.binding())?;
    let root = case.root.clone();
    let numerical = case.with_source(|source, owner| {
        source.execute_current(owner, clock, &input, |admission| {
            write_bytes(
                &root,
                "qualification-admission.json",
                &serde_json::to_vec(
                    &serde_json::json!({"request":admission.request_digest.to_string(),
                    "model":admission.artifact_digest.to_string(),
                    "source_use":admission.source_use_digest.to_string(),
                    "original_input_checkpoint":task.input.anchor().checkpoint_digest.to_string(),
                    "frozen_plan":frozen_plan.to_string()}),
                )?,
            )
        })
    })?;
    numerical.source_postcheck?;
    numerical.artifact_postcheck?;
    let output = numerical.numerical.outcome?;
    let baseline_input = head_request(&task.input, encoder, case.baseline.binding())?;
    case.with_source(|source, owner| source.check_current(owner, clock))?;
    let baseline = case.baseline.execute(&baseline_input).outcome?;
    case.with_source(|source, owner| source.check_current(owner, clock))?;
    let request = descriptive_calibrated_request_from_bytes_v1(task.input.request_bytes())?;
    assert_eq!(request.candidates[0].candidate_id, id("action.read"));
    let correct = !output.abstain && output.action_logits_q24[0] > output.action_logits_q24[1];
    let baseline_correct =
        !baseline.abstain && baseline.action_logits_q24[0] > baseline.action_logits_q24[1];
    let measured_ece_ppm = if correct { 0 } else { 1_000_000 };
    let mut outside = request.clone();
    outside.candidates[0].utility = FixedQ32::from_raw(3_i64 << 32);
    let outside_bytes = descriptive_calibrated_request_bytes_v1(&outside)?;
    let refused_outside = encoder.encode(&outside).is_err();
    let passed = correct && !baseline_correct && refused_outside;
    let bytes = serde_json::to_vec(&serde_json::json!({
        "scope":"one-fresh-task-functional-gate-not-population-calibration",
        "frozen_plan":frozen_plan.to_string(), "reference_action":"action.read",
        "model":case.model.binding().spec.artifact_digest.to_string(),
        "source_use":case.model.source_use_digest().to_string(),
        "holdout_run":task.input.run_id(), "original_request":task.input.request_bytes(),
        "baseline_logits_q24":baseline.action_logits_q24.as_ref(),
        "actual_logits_q24":output.action_logits_q24.as_ref(), "abstain":output.abstain,
        "baseline_correct":baseline_correct, "candidate_correct":correct,
        "unit_confidence_empirical_error_ppm":measured_ece_ppm,
        "out_of_range_probe":outside_bytes, "actual_probe_refused":refused_outside,
        "finite_gate":if passed {"PASS"} else {"HOLD"},
        "source_and_artifact_postchecks":true,
        "external_scientific_independence":false,
        "cost":format!("{:?}",numerical.numerical.cost),
    }))?;
    write_bytes(&case.root, "qualification.json", &bytes)?;
    let binding = case.model.binding();
    let digest = Digest32::of_bytes(&bytes);
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("temporal-finite-source-policy"),
        policy_digest: super::digest("temporal-actual-source-policy-v2"),
        objective_class_digest: request.objective_class_digest,
        generation: binding.head_generation.get(),
        valid_from_sequence: 1,
        expires_after_sequence: 10,
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: binding.spec.artifact_digest,
            feature_schema_digest: binding.spec.source_profile_digest,
            output_schema_digest: super::digest("ordered-affinity-utilities-q32"),
            score_semantics_digest: super::digest("finite-read-wait-local-qualification"),
            scorer_contract_digest: Digest32::of_bytes(
                CELL_HEAD_COLD_SCORER_CONTRACT_V1.as_bytes(),
            ),
        },
        calibration_dataset_digest: Digest32::of_bytes(task.input.request_bytes()),
        ood_dataset_digest: Digest32::of_bytes(&outside_bytes),
        calibration_artifact_digest: digest,
        ood_artifact_digest: digest,
    };
    Ok(Qualification {
        passed,
        bytes,
        profile,
    })
}

pub(super) fn request_for(
    profile: &CanonicalPolicyProfileV1,
    original: &CalibratedDecisionRequestV1,
) -> CalibratedDecisionRequestV1 {
    let mut request = original.clone();
    request.policy_digest = profile.policy_digest;
    request.policy_generation = profile.generation;
    request.calibration.artifact_digest = profile.calibration_artifact_digest;
    request.calibration.policy_digest = profile.policy_digest;
    request.calibration.generation = profile.generation;
    request.calibration.measured_ece_ppm = 0;
    request.ood.artifact_digest = profile.ood_artifact_digest;
    request.ood.policy_digest = profile.policy_digest;
    request.ood.generation = profile.generation;
    request.ood.measured_false_acceptance_ppm = 0;
    request
}
