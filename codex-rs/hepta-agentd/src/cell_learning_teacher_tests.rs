//! Executed local deterministic teacher, distinct from the affine student.
//! The finite task asks for Read; the teacher runs the actual calibrated policy
//! kernel and its Generator signs the resulting real durable Decision.

use super::*;
use codex_hepta_intuition::*;
use pretty_assertions::assert_eq;

const TEACHER: &[u8] = b"dev-local-teacher-v1:complete-read-wait;bounded-q32-utilities;actual-decide-calibrated-v2;reference-read";

fn in_domain(request: &CalibratedDecisionRequestV1) -> bool {
    request.candidates.len() == 2
        && request.candidates[0].candidate_id == id("action.read")
        && request.candidates[1].candidate_id == id("action.wait")
        && request
            .candidates
            .iter()
            .all(|c| (0..=(2_i64 << 32)).contains(&c.utility.raw()))
}

fn measurement(request: &CalibratedDecisionRequestV1) -> PipelineResult<Vec<u8>> {
    if !in_domain(request) {
        return Err("teacher domain".into());
    }
    // Qualify the fixed teacher on a separate frozen probe, before any actual
    // task Decision. Never inspect the task label to choose its partition.
    let mut frozen = request.clone();
    frozen.decision_id = id("teacher-independent-frozen-probe");
    frozen.objective_digest = digest("dev-fixed-read-objective");
    frozen.candidates[0].utility = FixedQ32::ONE;
    frozen.candidates[1].utility = FixedQ32::ZERO;
    frozen.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&frozen.candidates)?;
    let actual = decide_calibrated_v2(frozen.clone())?;
    let correct = actual.disposition == CalibratedDispositionV1::Selected(id("action.read"));
    let mut probe = frozen.clone();
    probe.candidates[0].utility = FixedQ32::from_raw(3_i64 << 32);
    if !correct || in_domain(&probe) {
        return Err("actual local teacher qualification failed".into());
    }
    Ok(serde_json::to_vec(&serde_json::json!({
        "scope":"finite-development-teacher-no-external-quality-claim", "model":Digest32::of_bytes(TEACHER).to_string(),
        "decision_id":frozen.decision_id.as_str(), "objective":frozen.objective_digest.to_string(),
        "utilities_q32":frozen.candidates.iter().map(|c|c.utility.raw()).collect::<Vec<_>>(),
        "reference":"action.read", "actual_action":"action.read", "unit_confidence_empirical_error_ppm":0,
        "ood_probe_utility_q32":probe.candidates[0].utility.raw(), "actual_probe_refused":true
    }))?)
}

pub(in super::super) fn prepare(
    mut request: CalibratedDecisionRequestV1,
) -> PipelineResult<CalibratedDecisionRequestV1> {
    let report = measurement(&request)?;
    let digest = Digest32::of_bytes(&report);
    request.calibration.artifact_digest = digest;
    request.calibration.measured_ece_ppm = 0;
    request.calibration.subgroup_audit_digest = digest;
    request.ood.artifact_digest = digest;
    request.ood.measured_false_acceptance_ppm = 0;
    request.ood.detector_digest = Digest32::of_bytes(TEACHER);
    request.ood.support_digest = digest;
    Ok(request)
}

pub(in super::super) fn receipt(
    root: &Path,
    identity: &AgentdIdentity,
    task: &Fresh,
) -> PipelineResult<AgentdIntuitionDecisionReceiptV2> {
    let request = descriptive_calibrated_request_from_bytes_v1(task.input.request_bytes())?;
    let report = measurement(&request)?;
    let report_digest = Digest32::of_bytes(&report);
    if request.calibration.artifact_digest != report_digest
        || request.ood.artifact_digest != report_digest
    {
        return Err("original input differs from actual teacher qualification".into());
    }
    private_dir(root)?;
    let mut evidence = file(root, "actual-teacher-qualification.json");
    evidence.write_all(&report)?;
    evidence.sync_all()?;
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("dev-local-teacher"),
        policy_digest: request.policy_digest,
        objective_class_digest: request.objective_class_digest,
        generation: request.policy_generation,
        valid_from_sequence: 1,
        expires_after_sequence: 10,
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: Digest32::of_bytes(TEACHER),
            feature_schema_digest: digest("original-two-candidate-Q32-input"),
            output_schema_digest: digest("actual-policy-utilities-confidence-ood"),
            score_semantics_digest: Digest32::of_bytes(TEACHER),
            scorer_contract_digest: Digest32::of_bytes(TEACHER),
        },
        calibration_dataset_digest: report_digest,
        ood_dataset_digest: report_digest,
        calibration_artifact_digest: report_digest,
        ood_artifact_digest: report_digest,
    };
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest: Digest32::of_bytes(task.input.request_bytes()),
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)?,
        scored_outputs_digest: canonical_scored_outputs_digest_v2(&request)?,
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation)?,
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(&request)?,
    };
    let result = policy::commit_with_roles(
        root,
        identity,
        &profile,
        &report,
        CellHeadScoredPolicyInputV1 {
            request,
            scoring,
            assignment,
        },
        task,
        |verifier, learning| {
            Ok(AgentdIntuitionPolicyHostV1::new_product(
                identity.agent_id.clone(),
                identity.spawn_generation,
                verifier,
                AgentdIntuitionPolicyPinsV2 {
                    policy_profile_digest: canonical_policy_profile_digest_v1(&profile)?,
                    policy_digest: profile.policy_digest,
                    policy_generation: PolicyGeneration::new(profile.generation)?,
                    objective_class_digest: profile.objective_class_digest,
                    model_artifact_digest: profile.scorer.model_digest,
                    scorer_contract_digest: profile.scorer.scorer_contract_digest,
                    calibration_artifact_digest: profile.calibration_artifact_digest,
                    ood_artifact_digest: profile.ood_artifact_digest,
                    risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
                    rng_owner_digest: None,
                },
                learning,
            )?)
        },
    )?;
    assert_eq!(
        result.production_record_id.as_ref().map(StableId::as_str),
        Some(task.input.expected_decision_record_id())
    );
    Ok(result)
}
