use pretty_assertions::assert_eq;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::ProbabilityQ32;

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
use codex_hepta_intuition::decide_calibrated_v2;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn digest(value: u8) -> Digest32 {
    Digest32::of_bytes(&[value])
}

fn context() -> CellAdapterContextV1 {
    CellAdapterContextV1 {
        cell_id: id("cell.decision.1"),
        generation: Generation::new(1).expect("generation"),
        scope_digest: digest(1),
        role: CellRoleV1::Decision,
        capability_digest: digest(2),
        input_frontier_digest: digest(3),
        state_predecessor_digest: digest(4),
        resource_receipt_digest: digest(5),
        evidence_digest: digest(6),
    }
}

fn fixture() -> (CalibratedIntuitionReceiptV1, DecisionExecutionBindingV1) {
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
        decision_id: id("decision:adapter"),
        objective_digest: digest(12),
        objective_class_digest: digest(13),
        state_digest: digest(14),
        policy_digest: digest(15),
        policy_generation: 7,
        sequence: 10,
        minimum_confidence: ProbabilityQ32::from_raw(1_u64 << 31).expect("probability"),
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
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
            maximum_in_domain_score: ProbabilityQ32::from_raw(1_u64 << 30)
                .expect("probability"),
            measured_false_acceptance_ppm: 1_000,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates,
    };
    let intuition = decide_calibrated_v2(request).expect("calibrated decision");
    let binding = DecisionExecutionBindingV1 {
        policy: DecisionPolicyBindingV1 {
            policy_digest: digest(15),
            policy_profile_digest: digest(26),
            candidate_set_digest: digest(27),
            candidate_order_digest: digest(28),
            policy_generation: 7,
            sequence: 10,
        },
        authentication: None,
        completeness_receipt_digest: intuition.completeness_receipt_digest,
        state_successor_digest: digest(29),
        uncertainty_ppm: 2_000,
        ood_ppm: 3_000,
    };
    (intuition, binding)
}

#[test]
fn decision_adapter_binds_policy_propensity_and_successor_state() {
    let (intuition, binding) = fixture();
    let mut owner = DecisionProjectionOwnerV1;
    let step = owner
        .execute_calibrated(&context(), &intuition, &binding)
        .expect("decision step");
    assert_eq!(step.receipt.role, CellRoleV1::Decision);
    assert_eq!(step.receipt.state_successor_digest, digest(29));
    assert_eq!(step.result.policy_digest, digest(15));
    assert_eq!(step.result.selected_candidate, Some(id("candidate:a")));
    assert_eq!(
        step.result.selected_propensity_raw_q32,
        ProbabilityQ32::ONE.raw()
    );
    assert_eq!(step.receipt.status, CellStepStatusV1::Accepted);
    assert_eq!(step.receipt.authority, AuthorityPosture::DENY_ALL);
    owner
        .replay_calibrated(&context(), &intuition, &binding, &step)
        .expect("replay");
}

#[test]
fn authenticated_path_requires_nonzero_evidence_and_binds_it() {
    let (intuition, mut binding) = fixture();
    let authentication = DecisionAuthenticationBindingV1 {
        trust_digest: digest(30),
        completeness_payload_digest: digest(31),
        qualification_payload_digest: digest(32),
        runtime_payload_digest: Some(digest(33)),
        authentication_digest: digest(34),
    };
    let step = DecisionAdapterV1::adapt_authenticated(
        &context(),
        &intuition,
        binding.clone(),
        authentication.clone(),
    )
    .expect("authenticated decision");
    assert_eq!(step.result.authentication_digest, Some(digest(34)));
    binding.authentication = Some(authentication);
    DecisionAdapterV1::replay(&context(), &intuition, &binding, &step).expect("replay");
}

#[test]
fn stale_completeness_or_state_is_rejected() {
    let (intuition, mut binding) = fixture();
    binding.completeness_receipt_digest = digest(99);
    assert!(matches!(
        DecisionAdapterV1::adapt(&context(), &intuition, &binding),
        Err(DecisionAdapterErrorV1::BindingMismatch(
            "completeness receipt"
        ))
    ));
    binding.completeness_receipt_digest = intuition.completeness_receipt_digest;
    binding.state_successor_digest = Digest32::ZERO;
    assert!(matches!(
        DecisionAdapterV1::adapt(&context(), &intuition, &binding),
        Err(DecisionAdapterErrorV1::EmptyDigest("state successor"))
    ));
}
