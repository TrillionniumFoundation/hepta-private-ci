use crate::adapter_context::step_receipt;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_intuition::AssignmentModeV1;
use codex_hepta_intuition::CalibratedActionCandidateV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibrationArtifactV1;
use codex_hepta_intuition::CandidateSetCompletenessBindingV1;
use codex_hepta_intuition::OodArtifactV1;
use codex_hepta_intuition::RiskClass;
use codex_hepta_intuition::canonical_candidate_order_digest_v1;
use codex_hepta_intuition::canonical_candidate_set_digest_v1;
use codex_hepta_intuition::decide_calibrated;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(value: u8) -> Digest32 {
    Digest32::of_bytes(&[value])
}

fn context(role: CellRoleV1) -> CellAdapterContextV1 {
    CellAdapterContextV1 {
        cell_id: id("cell.role.1"),
        generation: Generation::new(1).expect("generation"),
        scope_digest: digest(1),
        role,
        capability_digest: digest(2),
        input_frontier_digest: digest(3),
        state_predecessor_digest: digest(4),
        resource_receipt_digest: digest(5),
        evidence_digest: digest(6),
    }
}

#[test]
fn role_schema_and_owner_mappings_are_deterministic() {
    for role in [
        CellRoleV1::Representation,
        CellRoleV1::MemoryRead,
        CellRoleV1::Predictor,
        CellRoleV1::Value,
        CellRoleV1::Evaluator,
    ] {
        assert!(!role_schema_digest(role).is_zero());
        assert!(!default_owner_module(role).as_str().is_empty());
    }
    assert_eq!(
        role_schema_digest(CellRoleV1::Value),
        role_schema_digest(CellRoleV1::Value)
    );
}

#[test]
fn context_rejects_wrong_role_and_missing_evidence() {
    let mut value = context(CellRoleV1::Decision);
    assert!(matches!(
        value.validate(CellRoleV1::Value),
        Err(CellRoleAdapterErrorV1::RoleMismatch { .. })
    ));
    value.role = CellRoleV1::Value;
    value.evidence_digest = Digest32::ZERO;
    assert_eq!(
        value.validate(CellRoleV1::Value),
        Err(CellRoleAdapterErrorV1::EmptyDigest("evidence"))
    );
}

#[test]
fn step_receipt_is_authority_free() {
    let receipt = step_receipt(
        &context(CellRoleV1::Value),
        CellRoleV1::Value,
        digest(7),
        digest(8),
        100,
        200,
        CellStepStatusV1::Accepted,
    )
    .expect("receipt");
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert!(!receipt.content_digest().expect("digest").is_zero());
}

fn calibrated_owner_receipt(risk_class: RiskClass) -> CalibratedIntuitionReceiptV1 {
    let candidates = vec![CalibratedActionCandidateV1 {
        candidate_id: id("candidate:a"),
        legal: true,
        hard_veto: false,
        utility: FixedQ32::from_raw(10),
        calibrated_confidence: ProbabilityQ32::ONE,
        ood_score: ProbabilityQ32::ZERO,
        assignment_probability: ProbabilityQ32::ONE,
        support_digest: digest(11),
    }];
    let request = CalibratedDecisionRequestV1 {
        decision_id: id("decision:adapter-test"),
        objective_digest: digest(12),
        objective_class_digest: digest(13),
        state_digest: digest(14),
        policy_digest: digest(15),
        policy_generation: 7,
        sequence: 10,
        minimum_confidence: ProbabilityQ32::from_raw(1_u64 << 31).expect("probability"),
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest(16),
            generator_digest: digest(17),
            grammar_digest: digest(18),
            hard_filter_digest: digest(19),
            truncation_digest: digest(20),
            candidate_set_digest: canonical_candidate_set_digest_v1(&candidates)
                .expect("candidate set"),
            canonical_order_digest: canonical_candidate_order_digest_v1(&candidates)
                .expect("candidate order"),
            candidate_count: 1,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest(21),
            policy_digest: digest(15),
            objective_class_digest: digest(13),
            generation: 7,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            measured_ece_ppm: 10_000,
            subgroup_audit_digest: digest(22),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest(23),
            policy_digest: digest(15),
            detector_digest: digest(24),
            support_digest: digest(25),
            generation: 7,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            maximum_in_domain_score: ProbabilityQ32::from_raw(1_u64 << 30).expect("probability"),
            measured_false_acceptance_ppm: 1_000,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    decide_calibrated(request).expect("calibrated owner receipt")
}

#[test]
fn evaluator_maps_real_owner_slow_path_without_granting_authority() {
    let receipt = calibrated_owner_receipt(RiskClass::High);
    let step = EvaluatorAdapterV1::adapt(
        &context(CellRoleV1::Evaluator),
        &receipt,
        /*uncertainty_ppm*/ 700_000,
        /*ood_ppm*/ 800_000,
    )
    .expect("evaluator adapter");
    assert_eq!(step.receipt.status, CellStepStatusV1::SlowPath);
    assert!(step.result.slow_path);
    assert!(!step.result.abstained);
    assert_eq!(step.receipt.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn evaluator_maps_real_owner_selection_and_binds_selected_candidate() {
    let receipt = calibrated_owner_receipt(RiskClass::Low);
    let step = EvaluatorAdapterV1::adapt(
        &context(CellRoleV1::Evaluator),
        &receipt,
        /*uncertainty_ppm*/ 0,
        /*ood_ppm*/ 0,
    )
    .expect("evaluator adapter");
    assert_eq!(step.receipt.status, CellStepStatusV1::Accepted);
    assert_eq!(step.result.selected_candidate, Some(id("candidate:a")));
    assert!(!step.result.slow_path);
    assert!(!step.result.abstained);
}
