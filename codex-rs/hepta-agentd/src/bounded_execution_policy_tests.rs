//! Eligibility protocol tests, not model measurements or execution permission.

use super::*;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibratedDispositionV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::SlowPathReasonV1;
use codex_hepta_intuition::decide_calibrated_v2;
use pretty_assertions::assert_eq;

fn fixture() -> (SelectedSoftwarePolicyInputV1, CalibratedDecisionRequestV1) {
    let digest = Digest32::of_bytes(b"eligibility-protocol-only; no actual model qualification");
    let rows = [("program.left", 0.5), ("program.right", 0.95)].map(|(name, estimate)| {
        SelectedSoftwareCandidateV1 {
            candidate_id: StableId::new(name).unwrap(),
            evidence: Digest32::of_bytes(name.as_bytes()),
            raw_goal_error: 0.3,
            source_estimated_success: estimate,
            calibration: SoftwareCandidateCalibrationV1::UnqualifiedNotSelectedByFrozenRawRule,
        }
    });
    let mut typed = SelectedSoftwarePolicyInputV1 {
        candidates: rows,
        winner: 0,
        policy_digest: digest,
        filter_digest: Digest32::of_bytes(b"typed eligibility filter"),
        decision_id: StableId::new("eligibility-protocol-only").unwrap(),
    };
    typed.candidates[0].calibration = SoftwareCandidateCalibrationV1::QualifiedSelectedPolicy {
        confidence: ProbabilityQ32::from_raw(1 << 31).unwrap(),
        qualification: digest,
        selector: digest,
    };
    let candidates = typed
        .candidates
        .iter()
        .map(|row| CalibratedActionCandidateV1 {
            candidate_id: row.candidate_id.clone(),
            legal: true,
            hard_veto: false,
            utility: FixedQ32::ZERO,
            calibrated_confidence: ProbabilityQ32::ZERO,
            ood_score: ProbabilityQ32::ZERO,
            assignment_probability: ProbabilityQ32::ZERO,
            support_digest: row.evidence,
        })
        .collect::<Vec<_>>();
    let request = CalibratedDecisionRequestV1 {
        decision_id: typed.decision_id.clone(),
        objective_digest: digest,
        objective_class_digest: digest,
        state_digest: digest,
        policy_digest: digest,
        policy_generation: 1,
        sequence: 1,
        minimum_confidence: ProbabilityQ32::from_raw(3 << 30).unwrap(),
        maximum_ece_ppm: 100000,
        maximum_ood_false_acceptance_ppm: 0,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest,
            generator_digest: digest,
            grammar_digest: digest,
            hard_filter_digest: digest,
            truncation_digest: digest,
            candidate_set_digest: canonical_candidate_set_digest_v1(&candidates).unwrap(),
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates).unwrap(),
            candidate_count: 2,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest,
            policy_digest: digest,
            objective_class_digest: digest,
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            measured_ece_ppm: 1000,
            subgroup_audit_digest: digest,
        },
        ood: OodArtifactV1 {
            artifact_digest: digest,
            policy_digest: digest,
            detector_digest: digest,
            support_digest: digest,
            generation: 1,
            valid_from_sequence: 1,
            expires_after_sequence: 10,
            maximum_in_domain_score: ProbabilityQ32::ZERO,
            measured_false_acceptance_ppm: 0,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    (typed, request)
}

#[test]
fn winner_below_original_threshold_never_falls_back_to_unqualified_program() {
    let (typed, mut request) = fixture();
    let original_threshold = request.minimum_confidence;
    typed.project_before_owner_signatures(&mut request).unwrap();
    assert_eq!(request.minimum_confidence, original_threshold);
    assert_eq!(
        typed.candidates()[1].calibration(),
        &SoftwareCandidateCalibrationV1::UnqualifiedNotSelectedByFrozenRawRule
    );
    assert!(request.candidates[1].calibrated_confidence > original_threshold);
    let result = decide_calibrated_v2(request).unwrap();
    assert_eq!(
        result.disposition,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence)
    );
    assert!(!result.authority.grants_any());
}

#[test]
fn changed_adopted_utility_policy_or_eligibility_cannot_reuse_selected_scope() {
    let (typed, mut request) = fixture();
    typed.project_before_owner_signatures(&mut request).unwrap();
    let mut altered = request.clone();
    altered.candidates[1].hard_veto = false;
    assert!(typed.require_request(&altered).is_err());
    altered = request.clone();
    altered.candidates[0].utility = FixedQ32::ONE;
    assert!(typed.require_request(&altered).is_err());
    altered = request;
    altered.policy_digest = Digest32::of_bytes(b"actually adopted different policy");
    assert!(typed.require_request(&altered).is_err());
}

#[test]
fn selected_projection_cannot_erase_an_existing_program_veto() {
    let (typed, mut request) = fixture();
    request.candidates[0].hard_veto = true;
    let before = request.clone();
    assert!(typed.project_before_owner_signatures(&mut request).is_err());
    assert_eq!(request, before);
}
