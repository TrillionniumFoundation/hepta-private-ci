//! Synthetic qualification material; the actual product owner commits every Decision.
//! Native capture consumers receive the exact acknowledged original signature.

use std::sync::Arc;

use codex_hepta_agentd::AgentdIdentity;
use codex_hepta_agentd::AgentdIntuitionDecisionReceiptV2;
use codex_hepta_agentd::AgentdIntuitionPolicyHostV1;
use codex_hepta_agentd::AgentdIntuitionPolicyPinsV2;
use codex_hepta_agentd::IntuitionPolicyLearningSink;
use codex_hepta_agentd::intuition_risk_rule_digest_v1;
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
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

use super::Signing;
use super::TestResult;
use super::owners;
use super::owners::digest;
use super::owners::id;

const GENERATION: u64 = 1;

pub(super) fn new_host(
    identity: &AgentdIdentity,
    learning: Arc<IntuitionPolicyLearningSink>,
    signing: &Signing,
) -> TestResult<Arc<AgentdIntuitionPolicyHostV1>> {
    let (_, profile) = request_and_profile(signing.verifier.objective_digest())?;
    new_host_for_profile(identity, learning, signing, &profile)
}

pub(super) fn new_host_for_profile(
    identity: &AgentdIdentity,
    learning: Arc<IntuitionPolicyLearningSink>,
    signing: &Signing,
    profile: &CanonicalPolicyProfileV1,
) -> TestResult<Arc<AgentdIntuitionPolicyHostV1>> {
    Ok(Arc::new(AgentdIntuitionPolicyHostV1::new_product(
        identity.agent_id.clone(),
        identity.spawn_generation,
        Arc::clone(&signing.verifier),
        AgentdIntuitionPolicyPinsV2 {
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
        },
        learning,
    )?))
}

pub(super) fn commit(
    host: &AgentdIntuitionPolicyHostV1,
    identity: &AgentdIdentity,
    signing: &Signing,
    name: &str,
    predecessor: Digest32,
) -> TestResult<AgentdIntuitionDecisionReceiptV2> {
    let (mut request, profile) = request_and_profile(signing.verifier.objective_digest())?;
    request.decision_id = id(&format!("decision:{name}"))?;
    let (scoring, assignment) = commitments(&request, &profile)?;
    let completeness = signing.sign(
        LearningEvidenceRoleV1::Generator,
        &canonical_completeness_evidence_payload_v1(&request)?,
    )?;
    let profile_evidence = signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &canonical_profile_qualification_payload_v1(&profile)?,
    )?;
    let runtime_evidence = signing.sign(
        LearningEvidenceRoleV1::Observer,
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)?,
    )?;
    let prepared = host.prepare_v3(
        &identity.agent_id,
        identity.spawn_generation,
        request,
        profile,
        scoring,
        assignment,
        IntuitionQualificationEvidenceV2 {
            completeness: &completeness,
            profile_qualification: &profile_evidence,
            runtime: &runtime_evidence,
        },
        id(&format!("{name}.episode"))?,
        digest("native-run-snapshot"),
        owners::now_ms()?,
    )?;
    let evidence = signing.sign(
        LearningEvidenceRoleV1::Generator,
        &prepared
            .decision_signing_payload()?
            .ok_or("fixture policy did not select")?,
    )?;
    Ok(host.commit_v3(
        &identity.agent_id,
        identity.spawn_generation,
        prepared,
        predecessor,
        Some(evidence),
        owners::now_ms()?,
    )?)
}

pub(super) fn request_and_profile(
    objective_digest: Digest32,
) -> TestResult<(CalibratedDecisionRequestV1, CanonicalPolicyProfileV1)> {
    let policy_digest = digest("policy:native-capture-policy");
    let objective_class_digest = digest("objective-class:native-capture-policy");
    let candidates = vec![CalibratedActionCandidateV1 {
        candidate_id: id("read")?,
        legal: true,
        hard_veto: false,
        utility: FixedQ32::from_raw(/*raw*/ 17),
        calibrated_confidence: ProbabilityQ32::ONE,
        ood_score: ProbabilityQ32::ZERO,
        assignment_probability: ProbabilityQ32::ZERO,
        support_digest: digest("support:candidate:ship"),
    }];
    let candidate_set_digest = canonical_candidate_set_digest_v1(&candidates)?;
    let request = CalibratedDecisionRequestV1 {
        decision_id: id("decision:native-capture-policy")?,
        objective_digest,
        objective_class_digest,
        state_digest: digest("state:native-capture-policy"),
        policy_digest,
        policy_generation: GENERATION,
        sequence: 12,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest("completeness:native-capture-policy"),
            generator_digest: digest("generator-code:native-capture-policy"),
            grammar_digest: digest("grammar:native-capture-policy"),
            hard_filter_digest: digest("hard-filter:native-capture-policy"),
            truncation_digest: digest("truncation:native-capture-policy"),
            candidate_set_digest,
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)?,
            candidate_count: 1,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest("calibration:native-capture-policy"),
            policy_digest,
            objective_class_digest,
            generation: GENERATION,
            valid_from_sequence: 1,
            expires_after_sequence: 20,
            measured_ece_ppm: 1,
            subgroup_audit_digest: digest("subgroup:native-capture-policy"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest("ood:native-capture-policy"),
            policy_digest,
            detector_digest: digest("detector:native-capture-policy"),
            support_digest: digest("ood-support:native-capture-policy"),
            generation: GENERATION,
            valid_from_sequence: 1,
            expires_after_sequence: 20,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: 1,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("profile:native-capture-policy")?,
        policy_digest,
        objective_class_digest,
        generation: GENERATION,
        valid_from_sequence: 1,
        expires_after_sequence: 20,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        maximum_in_domain_score: ProbabilityQ32::ONE,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("model:native-capture-policy"),
            feature_schema_digest: digest("feature-schema:native-capture-policy"),
            output_schema_digest: digest("output-schema:native-capture-policy"),
            score_semantics_digest: digest("score-semantics:native-capture-policy"),
            scorer_contract_digest: digest("scorer-contract:native-capture-policy"),
        },
        calibration_dataset_digest: digest("calibration-data:native-capture-policy"),
        ood_dataset_digest: digest("ood-data:native-capture-policy"),
        calibration_artifact_digest: request.calibration.artifact_digest,
        ood_artifact_digest: request.ood.artifact_digest,
    };
    Ok((request, profile))
}

pub(super) fn commitments(
    request: &CalibratedDecisionRequestV1,
    profile: &CanonicalPolicyProfileV1,
) -> TestResult<(ScoringCommitmentV2, AssignmentCommitmentV2)> {
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: profile.scorer.model_digest,
        feature_snapshot_digest: digest("feature-snapshot:native-capture-policy"),
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)?,
        scored_outputs_digest: canonical_scored_outputs_digest_v2(request)?,
        policy_digest: request.policy_digest,
        policy_generation: PolicyGeneration::new(request.policy_generation)?,
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(request)?,
    };
    Ok((scoring, assignment))
}

pub(super) fn request_for_version(
    objective_digest: Digest32,
    generation: u64,
    model: Digest32,
    value: FixedQ32,
) -> TestResult<(CalibratedDecisionRequestV1, CanonicalPolicyProfileV1)> {
    let (mut request, mut profile) = request_and_profile(objective_digest)?;
    if generation != profile.generation || model != profile.scorer.model_digest {
        request.calibration.artifact_digest =
            digest(&format!("calibration:native-model:{generation}:{model}"));
        request.ood.artifact_digest = digest(&format!("ood:native-model:{generation}:{model}"));
        profile.calibration_artifact_digest = request.calibration.artifact_digest;
        profile.ood_artifact_digest = request.ood.artifact_digest;
    }
    request.policy_generation = generation;
    request.calibration.generation = generation;
    request.ood.generation = generation;
    request.candidates[0].utility = value;
    // Construct fresh commitments before any evidence is signed for this request.
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates)?;
    profile.generation = generation;
    profile.scorer.model_digest = model;
    Ok((request, profile))
}
