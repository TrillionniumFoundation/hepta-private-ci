//! Numerical handoff controls; synthetic fixture commitments are not signed qualification.
use super::*;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::ProductionPolicyError;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;

fn intuition_stage(value: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: value.request.run_id.clone(),
        snapshot_digest: value.request.snapshot.digest(),
        objective_digest: value.request.snapshot.objective_digest(),
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            value.request.legal_candidates.clone(),
        )
        .expect("original legal set")
        .candidate_set_digest,
        predecessor_digest: digest("test prompt receipt"),
        budget_micros: 10_000_000,
        stage: CanonicalStageV1::IntuitionDecided,
    }
}

fn commitments(
    request: &CalibratedDecisionRequestV1,
) -> (
    CanonicalPolicyProfileV1,
    ScoringCommitmentV2,
    AssignmentCommitmentV2,
) {
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("test:effective-score"),
        policy_digest: request.policy_digest,
        objective_class_digest: request.objective_class_digest,
        generation: request.policy_generation,
        valid_from_sequence: request.calibration.valid_from_sequence,
        expires_after_sequence: request.calibration.expires_after_sequence,
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("test model"),
            feature_schema_digest: digest("test feature schema"),
            output_schema_digest: digest("test original Q32 output schema"),
            score_semantics_digest: digest("test original score semantics"),
            scorer_contract_digest: digest("test scorer contract"),
        },
        calibration_dataset_digest: digest("test calibration dataset"),
        ood_dataset_digest: digest("test OOD dataset"),
        calibration_artifact_digest: request.calibration.artifact_digest,
        ood_artifact_digest: request.ood.artifact_digest,
    };
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest: request.state_digest,
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)
            .expect("candidate identity"),
        scored_outputs_digest: canonical_scored_outputs_digest_v2(request).expect("scored outputs"),
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation).expect("generation"),
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(request)
            .expect("original distribution"),
    };
    (profile, scoring, assignment)
}

#[test]
fn exact_consumed_scores_reject_a_stale_commitment_even_with_the_same_winner() {
    let value = fixture();
    let input = intuition_stage(&value);
    let stale = value.inputs.intuition_request.clone();
    let (profile, old_scoring, assignment) = commitments(&stale);
    let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None);
    let actual = ports
        .intuition_request
        .as_mut()
        .expect("unconsumed original request");
    actual.candidates[0].utility =
        FixedQ32::from_raw(actual.candidates[0].utility.raw() + FixedQ32::ONE.raw() / 4);
    actual.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&actual.candidates).expect("updated complete scores");
    let expected = actual.clone();
    let receipt = ports
        .decide_intuition(&input)
        .expect("real calibrated decision");
    let consumed = ports
        .effective_intuition_request
        .as_ref()
        .expect("actual successful input");
    assert_eq!(consumed, &expected);
    let old_decision = decide_calibrated_v2(stale.clone()).expect("old decision");
    let actual_decision = decide_calibrated_v2(consumed.clone()).expect("actual decision");
    assert_eq!(old_decision.disposition, actual_decision.disposition);
    assert_eq!(receipt.output_digest, actual_decision.receipt_digest);
    assert!(
        canonical_runtime_commitment_payload_v2(&stale, &profile, &old_scoring, &assignment)
            .is_ok()
    );
    assert!(matches!(
        canonical_runtime_commitment_payload_v2(consumed, &profile, &old_scoring, &assignment),
        Err(ProductionPolicyError::ScoringDigestMismatch),
    ));
    let (_, current_scoring, _) = commitments(consumed);
    assert!(
        canonical_runtime_commitment_payload_v2(consumed, &profile, &current_scoring, &assignment)
            .is_ok()
    );
    assert!(ports.intuition_request.is_none());
}

#[test]
fn rejected_intuition_does_not_emit_an_effective_request() {
    for wrong_objective in [false, true] {
        let value = fixture();
        let input = intuition_stage(&value);
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None);
        let request = ports.intuition_request.as_mut().expect("request");
        if wrong_objective {
            request.objective_digest = digest("wrong objective");
        } else {
            request.calibration.policy_digest = digest("wrong calibration policy");
        }
        assert!(ports.decide_intuition(&input).is_err());
        assert!(ports.effective_intuition_request.is_none());
        assert!(ports.intuition_request.is_none());
        assert!(ports.decide_intuition(&input).is_err());
        assert!(ports.effective_intuition_request.is_none());
    }
}

#[test]
fn successful_abstention_and_slow_path_retain_their_actual_numeric_input() {
    for high_risk in [false, true] {
        let value = fixture();
        let input = intuition_stage(&value);
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, /*evaluation_session*/ None);
        let request = ports.intuition_request.as_mut().expect("request");
        if high_risk {
            request.risk_class = RiskClass::High;
        } else {
            request.candidates[0].legal = false;
            request.candidates[0].assignment_probability = ProbabilityQ32::ZERO;
            request.completeness.candidate_set_digest =
                canonical_candidate_set_digest_v1(&request.candidates)
                    .expect("complete ineligible set");
        }
        let expected = request.clone();
        let receipt = ports
            .decide_intuition(&input)
            .expect("successful nonselection stage");
        assert_eq!(ports.effective_intuition_request, Some(expected));
        assert_eq!(
            receipt.decision,
            if high_risk {
                CanonicalPortDecisionV1::SlowPath
            } else {
                CanonicalPortDecisionV1::Abstained
            },
        );
    }
}

#[path = "intelligence_effective_serving_tests.rs"]
mod serving;
