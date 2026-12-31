#[cfg(not(feature = "hia-oracle-components"))]
use super::super::select as component_select;
use super::super::*;
use super::HEADER_BYTES;
use super::REPLY_OVERHEAD;
use super::decode;
use super::encode;
use super::put;
#[cfg(feature = "hia-oracle-components")]
use super::select as component_select;
use super::word;

mod original {
    use super::super::super::*;

    include!("../../../hia/tests/fixtures/intuition_selection/original_select.rs.txt");
    include!(
        "../../../hia/tests/fixtures/intuition_selection/original_decide_calibrated_with_routing.rs.txt"
    );
    include!(
        "../../../hia/tests/fixtures/intuition_selection/original_decide_calibrated_v2.rs.txt"
    );

    pub(super) fn decide_calibrated(
        request: CalibratedDecisionRequestV1,
    ) -> Result<CalibratedIntuitionReceiptV1, CalibratedError> {
        decide_calibrated_with_routing(request, KernelRiskRouting::RequestRisk)
    }

    pub(super) fn select_original(
        request: &CalibratedDecisionRequestV1,
        eligible: &[&CalibratedActionCandidateV1],
    ) -> Result<CalibratedDispositionV1, CalibratedError> {
        select(request, eligible)
    }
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

fn rebind(request: &mut CalibratedDecisionRequestV1) {
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("candidate set");
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates).expect("candidate order");
    request.completeness.candidate_count = request.candidates.len() as u32;
}

fn compare_receipts(request: CalibratedDecisionRequestV1) {
    assert_eq!(
        decide_calibrated(request.clone()),
        original::decide_calibrated(request.clone())
    );
    assert_eq!(
        decide_calibrated_v2(request.clone()),
        original::decide_calibrated_v2(request)
    );
}

#[test]
fn deterministic_full_receipts_preserve_signed_scores_confidence_and_id_ties() {
    for count in [1, 2, 128] {
        for utility in [i64::MIN, -1, 0, 1, i64::MAX] {
            for confidence in [0, 1, ProbabilityQ32::ONE.raw()] {
                let candidates = (0..count)
                    .map(|index| {
                        candidate(&format!("candidate:{index:03}"), utility, confidence, 0, 0)
                    })
                    .collect();
                let mut value = request_with(candidates, AssignmentModeV1::Deterministic);
                value.minimum_confidence = ProbabilityQ32::ZERO;
                let selected = decide_calibrated_v2(value.clone()).expect("full receipt");
                assert_eq!(
                    selected.disposition,
                    CalibratedDispositionV1::Selected(id("candidate:000"))
                );
                compare_receipts(value.clone());
                if count > 1 {
                    value.candidates[0].hard_veto = true;
                    rebind(&mut value);
                    assert_eq!(
                        decide_calibrated_v2(value.clone())
                            .expect("filtered receipt")
                            .disposition,
                        CalibratedDispositionV1::Selected(id("candidate:001"))
                    );
                    compare_receipts(value);
                }
            }
        }
    }
    let q = ProbabilityQ32::ONE.raw();
    for scores in [[i64::MIN, i64::MAX], [i64::MAX, i64::MIN], [-1, 0], [0, -1]] {
        let value = request_with(
            vec![
                candidate("candidate:a", scores[0], q, 0, 0),
                candidate("candidate:b", scores[1], q, 0, 0),
            ],
            AssignmentModeV1::Deterministic,
        );
        compare_receipts(value);
    }
    for confidences in [[0, q], [q, 0], [q, q]] {
        let mut value = request_with(
            vec![
                candidate("candidate:a", -7, confidences[0], 0, 0),
                candidate("candidate:b", -7, confidences[1], 0, 0),
            ],
            AssignmentModeV1::Deterministic,
        );
        value.minimum_confidence = ProbabilityQ32::ZERO;
        compare_receipts(value);
    }
}

#[test]
fn counter_based_full_receipts_preserve_original_order_and_exact_crossings() {
    let q = ProbabilityQ32::ONE.raw();
    for masses in [
        [0, q / 2, q / 2],
        [q, 0, 0],
        [0, 0, q],
        [0, 0, 0],
        [1, 0, q - 1],
    ] {
        for draw in [0, 1, q / 2 - 1, q / 2, q - 1] {
            let candidates = masses
                .iter()
                .enumerate()
                .map(|(index, mass)| {
                    let mut value =
                        candidate(&format!("candidate:{index:03}"), i64::MIN, q, 0, *mass);
                    // Zero-mass ineligible rows retain their original position.
                    value.hard_veto = *mass == 0 && masses.iter().any(|mass| *mass > 0);
                    value
                })
                .collect();
            let value = request_with(
                candidates,
                AssignmentModeV1::CounterBased {
                    random_stream_digest: digest(b"fixed original draw stream"),
                    draw: probability(draw),
                    abstain_probability: probability(q - masses.iter().sum::<u64>()),
                },
            );
            compare_receipts(value);
        }
    }
}

#[test]
fn original_validation_and_risk_order_precede_the_selector() {
    let q = ProbabilityQ32::ONE.raw();
    let base = request_with(
        vec![candidate("candidate:a", 1, q, 0, q)],
        AssignmentModeV1::CounterBased {
            random_stream_digest: digest(b"stream"),
            draw: ProbabilityQ32::ZERO,
            abstain_probability: ProbabilityQ32::ZERO,
        },
    );
    let mut cases = Vec::new();
    let mut value = base.clone();
    value.completeness.omitted_count_bound = 1;
    value.candidates.clear();
    cases.push(value);
    let mut value = base.clone();
    value.objective_digest = Digest32::ZERO;
    value.calibration.expires_after_sequence = 0;
    cases.push(value);
    let mut value = base.clone();
    value.risk_class = RiskClass::High;
    value.assignment = AssignmentModeV1::CounterBased {
        random_stream_digest: Digest32::ZERO,
        draw: ProbabilityQ32::ONE,
        abstain_probability: ProbabilityQ32::ONE,
    };
    cases.push(value);
    let mut value = base.clone();
    value.risk_class = RiskClass::High;
    value.assignment = AssignmentModeV1::CounterBased {
        random_stream_digest: digest(b"stream"),
        draw: ProbabilityQ32::ONE,
        abstain_probability: ProbabilityQ32::ONE,
    };
    cases.push(value);
    let mut value = base.clone();
    value.candidates[0].legal = false;
    rebind(&mut value);
    cases.push(value);
    let mut value = base.clone();
    value.candidates[0].assignment_probability = ProbabilityQ32::ZERO;
    rebind(&mut value);
    cases.push(value);
    for value in cases {
        assert_eq!(
            decide_calibrated_v2(value.clone()),
            original::decide_calibrated_v2(value.clone())
        );
        for routing in [
            KernelRiskRouting::RequestRisk,
            KernelRiskRouting::ProfileSlowPath,
        ] {
            assert_eq!(
                decide_calibrated_with_routing(value.clone(), routing),
                original::decide_calibrated_with_routing(value.clone(), routing)
            );
        }
    }
    for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
        let mut value = base.clone();
        value.risk_class = risk;
        compare_receipts(value.clone());
        assert_eq!(
            decide_calibrated_with_routing(value.clone(), KernelRiskRouting::ProfileSlowPath),
            original::decide_calibrated_with_routing(value, KernelRiskRouting::ProfileSlowPath)
        );
    }
}

#[test]
fn empty_private_eligible_sequence_preserves_both_original_dispositions() {
    let q = ProbabilityQ32::ONE.raw();
    let mut value = request_with(
        vec![candidate("candidate:a", i64::MIN, q, 0, 0)],
        AssignmentModeV1::Deterministic,
    );
    assert_eq!(
        component_select(&value, &[]),
        original::select_original(&value, &[])
    );
    value.assignment = AssignmentModeV1::CounterBased {
        random_stream_digest: digest(b"empty selection stream"),
        draw: ProbabilityQ32::ZERO,
        abstain_probability: ProbabilityQ32::ONE,
    };
    assert_eq!(
        component_select(&value, &[]),
        original::select_original(&value, &[])
    );
}

fn valid_reply(source: &[u8], status: u64, index: u64) -> Vec<u8> {
    let mut reply = vec![0; source.len() + REPLY_OVERHEAD];
    for (slot, value) in [
        1,
        word(source, 1),
        status,
        word(source, 2),
        index,
        source.len() as u64,
        0,
        0,
    ]
    .into_iter()
    .enumerate()
    {
        put(&mut reply, slot, value);
    }
    reply[HEADER_BYTES..HEADER_BYTES + source.len()].copy_from_slice(source);
    reply
}

#[test]
fn typed_reply_admission_rejects_bad_framing_indices_echo_and_status() {
    let q = ProbabilityQ32::ONE.raw();
    let request = request_with(
        vec![candidate("candidate:a", -1, q, 0, 0)],
        AssignmentModeV1::Deterministic,
    );
    let source = encode(&request, &[&request.candidates[0]]);
    let reply = valid_reply(&source, 0, 0);
    let written = reply.len() as u32;
    assert_eq!(
        decode(&request, &source, written, &reply),
        Ok(CalibratedDispositionV1::Selected(id("candidate:a")))
    );
    for length in [0, written - 1, written + 1, u32::MAX - 1, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&request, &source, length, &reply)).is_err());
    }
    for offset in (0..16).chain(24..32).chain(40..reply.len()) {
        let mut changed = reply.clone();
        changed[offset] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err(),
            "reply byte {offset}"
        );
    }
    for index in [1, 128, u64::MAX] {
        let changed = valid_reply(&source, 0, index);
        assert!(std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err());
    }
    for status in [1, 2, 3, u64::MAX] {
        let changed = valid_reply(&source, status, u64::MAX);
        assert!(std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err());
    }
}

#[cfg(feature = "hia-oracle-components")]
thread_local! {
    static REPLY_FAULT: std::cell::Cell<Option<usize>> = const { std::cell::Cell::new(None) };
    static NATIVE_CALLS: std::cell::Cell<usize> = const { std::cell::Cell::new(0) };
}

#[cfg(feature = "hia-oracle-components")]
pub(super) fn corrupt_reply(written: u32, reply: &mut [u8]) -> u32 {
    NATIVE_CALLS.with(|calls| calls.set(calls.get() + 1));
    REPLY_FAULT.with(|slot| match slot.take() {
        Some(offset) if offset == reply.len() => u32::MAX,
        Some(offset) => {
            reply[offset] ^= 1;
            written
        }
        None => written,
    })
}

#[cfg(feature = "hia-oracle-components")]
#[test]
fn malformed_native_reply_panics_before_a_receipt_and_validation_never_calls_it() {
    let q = ProbabilityQ32::ONE.raw();
    let request = request_with(
        vec![candidate("candidate:a", -1, q, 0, 0)],
        AssignmentModeV1::Deterministic,
    );
    let size = encode(&request, &[&request.candidates[0]]).len() + REPLY_OVERHEAD;
    for offset in [0, 8, 16, 24, 32, 40, 48, 64, size - 1, size] {
        REPLY_FAULT.with(|slot| slot.set(Some(offset)));
        assert!(
            std::panic::catch_unwind(|| { super::select(&request, &[&request.candidates[0]]) })
                .is_err()
        );
        REPLY_FAULT.with(|slot| assert_eq!(slot.get(), None));
    }
    let calls = NATIVE_CALLS.with(std::cell::Cell::get);
    let mut rejected = request.clone();
    rejected.objective_digest = Digest32::ZERO;
    assert_eq!(
        decide_calibrated_v2(rejected),
        Err(CalibratedError::EmptyDigest("objective"))
    );
    assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get), calls);
    let mut slow = request;
    slow.risk_class = RiskClass::High;
    assert!(matches!(
        decide_calibrated_v2(slow)
            .expect("original high-risk slow path")
            .disposition,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::HighRisk)
    ));
    assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get), calls);
}
