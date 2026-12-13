//! Test-only deterministic scoring inputs and independent fixture signers.
//! The configured Agentd service chooses, signs through the Generator fixture,
//! and commits the exact ledger projection. No production labels are overwritten.
use super::super::support::Fixture;
use super::super::support::digest;
use super::super::support::id;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::intuition_risk_rule_digest_v1;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

const GENERATION: u64 = 1;

fn profile() -> CanonicalPolicyProfileV1 {
    CanonicalPolicyProfileV1 {
        profile_id: id("native-profile"),
        policy_digest: digest("native-policy"),
        objective_class_digest: digest("native-objective-class"),
        generation: GENERATION,
        valid_from_sequence: 1,
        expires_after_sequence: 192,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        maximum_in_domain_score: ProbabilityQ32::ONE,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("model:intuition-product-v3"),
            feature_schema_digest: digest("feature-schema:intuition-product-v3"),
            output_schema_digest: digest("output-schema:intuition-product-v3"),
            score_semantics_digest: digest("score-semantics:intuition-product-v3"),
            scorer_contract_digest: digest("scorer-contract:intuition-product-v3"),
        },
        calibration_dataset_digest: digest("calibration-data:intuition-product-v3"),
        ood_dataset_digest: digest("ood-data:intuition-product-v3"),
        calibration_artifact_digest: digest("native-calibration"),
        ood_artifact_digest: digest("native-ood"),
    }
}

pub(super) fn pins() -> AgentdIntuitionPolicyPinsV2 {
    let profile = profile();
    AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(&profile)
            .expect("profile digest"),
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(GENERATION).expect("generation"),
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    }
}

pub(super) fn commit(
    fixture: &Fixture,
    name: &str,
    sequence: u64,
    predecessor: Digest32,
) -> (ProductionDecisionV2, AppendReceipt) {
    let profile = profile();
    let policy_digest = profile.policy_digest;
    let objective_digest = digest("native-objective");
    let objective_class_digest = profile.objective_class_digest;
    let candidates = ["fast", "read"]
        .into_iter()
        .map(|action| CalibratedActionCandidateV1 {
            candidate_id: id(action),
            legal: true,
            hard_veto: false,
            // Predetermined crossover schedule. No Outcome enters the scorer.
            utility: if (sequence % 2 == 1) == (action == "read") {
                FixedQ32::ONE
            } else {
                FixedQ32::ZERO
            },
            calibrated_confidence: ProbabilityQ32::ONE,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::ZERO,
            support_digest: digest(&format!("support.{name}.{action}")),
        })
        .collect::<Vec<_>>();
    let candidate_set_digest =
        canonical_candidate_set_digest_v1(&candidates).expect("canonical candidates");
    let request = CalibratedDecisionRequestV1 {
        decision_id: id(name),
        objective_digest,
        objective_class_digest,
        state_digest: digest(if name.starts_with("easy") {
            "easy"
        } else {
            "hard"
        }),
        policy_digest,
        policy_generation: GENERATION,
        sequence,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest(&format!("completeness.{name}")),
            generator_digest: digest("generator-code:intuition-product-v3"),
            grammar_digest: digest("grammar:intuition-product-v3"),
            hard_filter_digest: digest("hard-filter:intuition-product-v3"),
            truncation_digest: digest("truncation:intuition-product-v3"),
            candidate_set_digest,
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)
                .expect("canonical candidates"),
            candidate_count: 2,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: profile.calibration_artifact_digest,
            policy_digest,
            objective_class_digest,
            generation: GENERATION,
            valid_from_sequence: 1,
            expires_after_sequence: 192,
            measured_ece_ppm: 1,
            subgroup_audit_digest: digest("subgroup:intuition-product-v3"),
        },
        ood: OodArtifactV1 {
            artifact_digest: profile.ood_artifact_digest,
            policy_digest,
            detector_digest: digest("detector:intuition-product-v3"),
            support_digest: digest("ood-support:intuition-product-v3"),
            generation: GENERATION,
            valid_from_sequence: 1,
            expires_after_sequence: 192,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: 1,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest: digest(&format!("features.{name}")),
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)
            .expect("scoring commitment"),
        scored_outputs_digest: canonical_scored_outputs_digest_v2(&request)
            .expect("scoring commitment"),
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation)
            .expect("scoring commitment"),
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(&request)
            .expect("scoring commitment"),
    };

    let completeness = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &canonical_completeness_evidence_payload_v1(&request).expect("completeness"),
    );
    let qualification = fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &canonical_profile_qualification_payload_v1(&profile).expect("profile"),
    );
    let runtime = fixture.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)
            .expect("runtime"),
    );
    let prepared = fixture
        .state
        .prepare_intuition_policy_v3(
            request,
            profile,
            scoring,
            assignment,
            IntuitionQualificationEvidenceV2 {
                completeness: &completeness,
                profile_qualification: &qualification,
                runtime: &runtime,
            },
            id(&format!("{name}.episode")),
            digest("native-run-snapshot"),
            crate::authbus_ingress::now_ms().expect("clock"),
        )
        .expect("configured Agentd preparation");
    let original = prepared
        .production_decision()
        .expect("Selected decision")
        .clone();
    assert_eq!(
        original.candidate_ids,
        vec![id("fast"), id("read"), id("abstain")]
    );
    assert_eq!(original.selected_propensity, ProbabilityQ32::ONE);
    let evidence = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &prepared
            .decision_signing_payload()
            .expect("payload")
            .expect("Selected payload"),
    );
    let mut incorrect = evidence.clone();
    incorrect.signature[0] ^= 1;
    assert!(
        fixture
            .state
            .commit_intuition_policy_v3(prepared.clone(), predecessor, Some(incorrect))
            .is_err()
    );
    let receipt = fixture
        .state
        .commit_intuition_policy_v3(prepared.clone(), predecessor, Some(evidence.clone()))
        .expect("configured commit")
        .learning
        .expect("durable append");
    assert_eq!(receipt.disposition, AppendDisposition::Appended);
    let replay = fixture
        .state
        .commit_intuition_policy_v3(prepared, predecessor, Some(evidence))
        .expect("configured retry")
        .learning
        .expect("durable replay");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.sequence, receipt.sequence);
    assert_eq!(replay.event_digest, receipt.event_digest);
    assert_eq!(replay.chain_digest, receipt.chain_digest);
    (original, receipt)
}
