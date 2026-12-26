use super::*;
use std::assert_eq;

mod original {
    use super::super::super::*;
    use std::collections::BTreeSet;

    include!(
        "../../../hia/tests/fixtures/intuition_assignment/original_validate_assignment.rs.txt"
    );
    include!("../../../hia/tests/fixtures/intuition_selection/original_select.rs.txt");
    include!(
        "../../../hia/tests/fixtures/intuition_distribution/original_output_distribution.rs.txt"
    );
    include!(
        "../../../hia/tests/fixtures/intuition_selection/original_decide_calibrated_with_routing.rs.txt"
    );
}

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid test id: {error:?}"))
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn probability(raw: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(raw).unwrap_or_else(|error| panic!("valid probability: {error:?}"))
}

fn candidate(
    name: &str,
    utility: i64,
    confidence: u64,
    ood: u64,
    assignment: u64,
) -> CalibratedActionCandidateV1 {
    CalibratedActionCandidateV1 {
        candidate_id: id(name),
        legal: true,
        hard_veto: false,
        utility: FixedQ32::from_raw(utility),
        calibrated_confidence: probability(confidence),
        ood_score: probability(ood),
        assignment_probability: probability(assignment),
        support_digest: digest(name.as_bytes()),
    }
}

fn request_with(
    candidates: Vec<CalibratedActionCandidateV1>,
    assignment: AssignmentModeV1,
) -> CalibratedDecisionRequestV1 {
    let candidate_set_digest = canonical_candidate_set_digest_v1(&candidates)
        .unwrap_or_else(|error| panic!("candidate digest: {error:?}"));
    let canonical_order_digest = canonical_candidate_order_digest_v1(&candidates)
        .unwrap_or_else(|error| panic!("candidate order digest: {error:?}"));
    CalibratedDecisionRequestV1 {
        decision_id: id("decision:calibrated"),
        objective_digest: digest(b"objective"),
        objective_class_digest: digest(b"objective-class"),
        state_digest: digest(b"state"),
        policy_digest: digest(b"policy"),
        policy_generation: 7,
        sequence: 10,
        minimum_confidence: probability(ProbabilityQ32::ONE.raw() / 2),
        maximum_ece_ppm: 50_000,
        maximum_ood_false_acceptance_ppm: 5_000,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: digest(b"complete-receipt"),
            generator_digest: digest(b"generator"),
            grammar_digest: digest(b"grammar"),
            hard_filter_digest: digest(b"hard-filter"),
            truncation_digest: digest(b"truncation"),
            candidate_set_digest,
            canonical_order_digest,
            candidate_count: candidates.len() as u32,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: digest(b"calibration"),
            policy_digest: digest(b"policy"),
            objective_class_digest: digest(b"objective-class"),
            generation: 7,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            measured_ece_ppm: 10_000,
            subgroup_audit_digest: digest(b"subgroup-audit"),
        },
        ood: OodArtifactV1 {
            artifact_digest: digest(b"ood"),
            policy_digest: digest(b"policy"),
            detector_digest: digest(b"ood-detector"),
            support_digest: digest(b"ood-support"),
            generation: 7,
            valid_from_sequence: 1,
            expires_after_sequence: 100,
            maximum_in_domain_score: probability(ProbabilityQ32::ONE.raw() / 4),
            measured_false_acceptance_ppm: 1_000,
        },
        assignment,
        candidates,
    }
}

#[test]
fn complete_original_receipts_keep_mask_threshold_and_risk_precedence() {
    let one = ProbabilityQ32::ONE.raw();
    for mask in 0..16 {
        for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
            for routing in [
                KernelRiskRouting::RequestRisk,
                KernelRiskRouting::ProfileSlowPath,
            ] {
                for boundary in [0, one / 2, one] {
                    for assignment in [
                        AssignmentModeV1::Deterministic,
                        AssignmentModeV1::CounterBased {
                            random_stream_digest: digest(b"routing stream"),
                            draw: ProbabilityQ32::ZERO,
                            abstain_probability: ProbabilityQ32::ONE,
                        },
                        AssignmentModeV1::CounterBased {
                            random_stream_digest: Digest32::ZERO,
                            draw: ProbabilityQ32::ONE,
                            abstain_probability: ProbabilityQ32::ZERO,
                        },
                    ] {
                        let mut a = candidate("candidate:a", -7, boundary, boundary, 0);
                        let mut b = candidate("candidate:b", 7, one - boundary, one - boundary, 0);
                        a.legal = mask & 1 == 0;
                        a.hard_veto = mask & 2 != 0;
                        b.legal = mask & 4 == 0;
                        b.hard_veto = mask & 8 != 0;
                        let mut request = request_with(vec![a, b], assignment);
                        request.minimum_confidence = probability(boundary);
                        request.ood.maximum_in_domain_score = probability(boundary);
                        request.risk_class = risk;
                        assert_eq!(
                            decide_calibrated_with_routing(request.clone(), routing),
                            original::decide_calibrated_with_routing(request, routing)
                        );
                    }
                }
            }
        }
    }
}

#[test]
fn complete_original_receipts_keep_maximum_stable_subsequences() {
    let one = ProbabilityQ32::ONE.raw();
    for count in [1, MAX_CANDIDATES] {
        for offset in 0..5 {
            for routing in [
                KernelRiskRouting::RequestRisk,
                KernelRiskRouting::ProfileSlowPath,
            ] {
                let candidates = (0..count)
                    .map(|index| {
                        let mut value =
                            candidate(&format!("candidate:{index:03}"), index as i64, one, 0, 0);
                        match (index + offset) % 5 {
                            0 => value.legal = false,
                            1 => value.hard_veto = true,
                            2 => value.ood_score = ProbabilityQ32::ONE,
                            3 => value.calibrated_confidence = ProbabilityQ32::ZERO,
                            4 => {}
                            _ => unreachable!(),
                        }
                        value
                    })
                    .collect::<Vec<_>>();
                let request = request_with(candidates, AssignmentModeV1::Deterministic);
                assert_eq!(
                    decide_calibrated_with_routing(request.clone(), routing),
                    original::decide_calibrated_with_routing(request, routing)
                );
            }
        }
    }
}

fn valid_reply(source: &[u8]) -> Vec<u8> {
    let count = word(source, 1) as usize;
    let mut reply = vec![0; REPLY_HEADER_BYTES + source.len() + 8 * count + TRAILER_BYTES];
    for (index, value) in [
        1,
        count as u64,
        0,
        count as u64,
        count as u64,
        0,
        0,
        source.len() as u64,
    ]
    .into_iter()
    .enumerate()
    {
        put(&mut reply, index, value);
    }
    reply[REPLY_HEADER_BYTES..REPLY_HEADER_BYTES + source.len()].copy_from_slice(source);
    for index in 0..count {
        put(
            &mut reply,
            (REPLY_HEADER_BYTES + source.len()) / 8 + index,
            1,
        );
    }
    reply
}

#[test]
fn typed_transport_preserves_fields_and_original_reference_order() {
    let one = ProbabilityQ32::ONE.raw();
    let mut request = request_with(
        vec![
            candidate("candidate:a", -7, one, 0, 0),
            candidate("candidate:b", 7, one, 0, 0),
        ],
        AssignmentModeV1::Deterministic,
    );
    request.risk_class = RiskClass::Elevated;
    let source = encode(&request, KernelRiskRouting::RequestRisk);
    let expected = [
        1,
        2,
        one / 2,
        one / 4,
        1,
        0,
        0,
        0,
        1,
        0,
        one,
        0,
        1,
        0,
        one,
        0,
    ]
    .into_iter()
    .flat_map(u64::to_le_bytes)
    .collect::<Vec<_>>();
    assert_eq!(source, expected);
    let reply = valid_reply(&source);
    let routing = decode(&request, &source, reply.len() as u32, &reply);
    assert_eq!(routing.disposition, None);
    assert_eq!(
        routing.eligible,
        request.candidates.iter().collect::<Vec<_>>()
    );
    for (index, candidate) in routing.eligible.into_iter().enumerate() {
        assert!(std::ptr::eq(candidate, &request.candidates[index]));
    }
}

#[test]
fn typed_reply_admission_rejects_bad_framing_counts_echo_flags_and_route() {
    let request = request_with(
        vec![candidate("candidate:a", 0, ProbabilityQ32::ONE.raw(), 0, 0)],
        AssignmentModeV1::Deterministic,
    );
    let source = encode(&request, KernelRiskRouting::RequestRisk);
    let reply = valid_reply(&source);
    let written = reply.len() as u32;
    for length in [0, written - 1, written + 1, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&request, &source, length, &reply)).is_err());
    }
    for (slot, value) in [
        (0, 2),
        (1, 2),
        (2, 5),
        (2, 6),
        (3, 2),
        (4, 0),
        (5, 1),
        (6, 1),
        (7, 0),
    ] {
        let mut changed = reply.clone();
        put(&mut changed, slot, value);
        assert!(
            std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err(),
            "reply slot {slot}"
        );
    }
    for offset in REPLY_HEADER_BYTES..REPLY_HEADER_BYTES + source.len() {
        let mut changed = reply.clone();
        changed[offset] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err(),
            "echo byte {offset}"
        );
    }
    let mut changed = reply.clone();
    put(&mut changed, (REPLY_HEADER_BYTES + source.len()) / 8, 2);
    assert!(std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err());
    for offset in reply.len() - TRAILER_BYTES..reply.len() {
        let mut changed = reply.clone();
        changed[offset] = 1;
        assert!(std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err());
    }
}

#[cfg(feature = "hia-native")]
thread_local! {
    static CORRUPT: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

#[cfg(feature = "hia-native")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8]) -> u32 {
    if CORRUPT.with(|flag| flag.replace(false)) {
        reply[0] ^= 1;
    }
    written
}

#[cfg(feature = "hia-native")]
#[test]
fn native_reply_fault_never_falls_back_and_request_errors_stay_first() {
    let request = request_with(
        vec![candidate("candidate:a", 0, ProbabilityQ32::ONE.raw(), 0, 0)],
        AssignmentModeV1::Deterministic,
    );
    CORRUPT.with(|flag| flag.set(true));
    assert!(
        std::panic::catch_unwind(|| decide_calibrated_with_routing(
            request.clone(),
            KernelRiskRouting::RequestRisk
        ))
        .is_err()
    );
    let mut invalid = request;
    invalid.objective_digest = Digest32::ZERO;
    CORRUPT.with(|flag| flag.set(true));
    assert_eq!(
        decide_calibrated_with_routing(invalid.clone(), KernelRiskRouting::RequestRisk),
        original::decide_calibrated_with_routing(invalid, KernelRiskRouting::RequestRisk)
    );
    assert!(CORRUPT.with(|flag| flag.replace(false)));
}
