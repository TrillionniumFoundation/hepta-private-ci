//! Host pins and signed commitments consumed by the existing V3 policy owner.
use codex_hepta_agentd::AgentdIntuitionPolicyPinsV2;
use codex_hepta_agentd::intuition_risk_rule_digest_v1;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use super::TestResult;
use super::owners::digest;

pub(super) fn profile() -> TestResult<CanonicalPolicyProfileV1> {
    Ok(CanonicalPolicyProfileV1 {
        profile_id: StableId::new("objective-native-policy-profile")?,
        policy_digest: digest("intuition-policy"),
        objective_class_digest: digest("objective-class"),
        generation: 7,
        valid_from_sequence: 1,
        expires_after_sequence: 10,
        minimum_confidence: ProbabilityQ32::from_raw(ProbabilityQ32::ONE.raw() / 2)?,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        maximum_in_domain_score: ProbabilityQ32::from_raw(ProbabilityQ32::ONE.raw() / 4)?,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("objective-native-model"),
            feature_schema_digest: digest("objective-memory-features"),
            output_schema_digest: digest("objective-action-scores"),
            score_semantics_digest: digest("objective-verified-support-score"),
            scorer_contract_digest: digest("objective-native-scorer"),
        },
        calibration_dataset_digest: digest("objective-native-calibration-data"),
        ood_dataset_digest: digest("objective-native-ood-data"),
        calibration_artifact_digest: digest("calibration-artifact"),
        ood_artifact_digest: digest("ood-artifact"),
    })
}

pub(super) fn pins(profile: &CanonicalPolicyProfileV1) -> TestResult<AgentdIntuitionPolicyPinsV2> {
    Ok(AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(profile)?,
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(profile.generation)?,
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    })
}

pub(super) fn commitments(
    request: &CalibratedDecisionRequestV1,
    profile: &CanonicalPolicyProfileV1,
    actual_memory_snapshot: Digest32,
) -> TestResult<(ScoringCommitmentV2, AssignmentCommitmentV2)> {
    Ok((
        ScoringCommitmentV2 {
            model_artifact_digest: profile.scorer.model_digest,
            feature_snapshot_digest: actual_memory_snapshot,
            feature_schema_digest: profile.scorer.feature_schema_digest,
            scorer_contract_digest: profile.scorer.scorer_contract_digest,
            candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)?,
            scored_outputs_digest: canonical_scored_outputs_digest_v2(request)?,
            policy_digest: request.policy_digest,
            policy_generation: PolicyGeneration::new(request.policy_generation)?,
        },
        AssignmentCommitmentV2::Deterministic {
            distribution_digest: canonical_assignment_distribution_digest_v2(request)?,
        },
    ))
}
