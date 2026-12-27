#[cfg(not(feature = "hia-oracle-components"))]
use super::super::validate_assignment as component_validate_assignment;
use super::super::*;
use super::HEADER_BYTES;
use super::REPLY_HEADER_BYTES;
use super::REPLY_OVERHEAD;
use super::decode;
use super::encode;
use super::put;
#[cfg(feature = "hia-oracle-components")]
use super::validate_assignment as component_validate_assignment;
use super::word;

mod original {
    use std::collections::BTreeSet;

    use super::super::super::*;

    include!(
        "../../../hia/tests/fixtures/intuition_assignment/original_validate_assignment.rs.txt"
    );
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

    pub(super) fn admit(
        request: &CalibratedDecisionRequestV1,
        eligible: &[&CalibratedActionCandidateV1],
    ) -> Result<(), CalibratedError> {
        validate_assignment(request, eligible)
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

fn assignment(stream: Digest32, draw: u64, abstain: u64) -> AssignmentModeV1 {
    AssignmentModeV1::CounterBased {
        random_stream_digest: stream,
        draw: probability(draw),
        abstain_probability: probability(abstain),
    }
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

fn compare_assignment(request: &CalibratedDecisionRequestV1) -> Result<(), CalibratedError> {
    let eligible = request
        .candidates
        .iter()
        .filter(|candidate| {
            candidate.legal
                && !candidate.hard_veto
                && candidate.calibrated_confidence >= request.minimum_confidence
                && candidate.ood_score <= request.ood.maximum_in_domain_score
        })
        .collect::<Vec<_>>();
    let expected = original::admit(request, &eligible);
    assert_eq!(component_validate_assignment(request, &eligible), expected);
    expected
}

#[test]
fn original_assignment_cases_preserve_full_receipts_and_every_error_status() {
    let q = ProbabilityQ32::ONE.raw();
    for count in [1, 2, 128] {
        for mass in [0, 1, q / 2, q - 1, q] {
            for draw in [0, q - 1, q] {
                for abstain in [0, q] {
                    for legal in [false, true] {
                        let candidates = (0..count)
                            .map(|index| {
                                let mut value =
                                    candidate(&format!("candidate:{index:03}"), -1, q, 0, mass);
                                value.legal = legal;
                                value
                            })
                            .collect();
                        let value =
                            request_with(candidates, assignment(digest(b"stream"), draw, abstain));
                        let _ = compare_assignment(&value);
                        compare_receipts(value);
                    }
                }
            }
        }
    }
}

#[test]
fn stream_then_draw_then_first_original_candidate_then_total_priority_is_exact() {
    let q = ProbabilityQ32::ONE.raw();
    let mut value = request_with(
        vec![
            candidate("candidate:a._:-", 0, q, 0, q),
            candidate("candidate:b._:-", 0, q, 0, q),
        ],
        assignment(Digest32::ZERO, q, q),
    );
    value.risk_class = RiskClass::High;
    value.candidates[0].legal = false;
    value.candidates[1].hard_veto = true;
    rebind(&mut value);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::EmptyDigest("random stream"))
    );
    compare_receipts(value.clone());
    value.assignment = assignment(digest(b"stream"), q, q);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::RandomDrawOutOfRange)
    );
    compare_receipts(value.clone());
    value.assignment = assignment(digest(b"stream"), q - 1, q);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::ProbabilityForIneligibleCandidate(
            "candidate:a._:-".to_owned()
        ))
    );
    compare_receipts(value.clone());
    value.candidates[0].assignment_probability = ProbabilityQ32::ZERO;
    rebind(&mut value);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::ProbabilityForIneligibleCandidate(
            "candidate:b._:-".to_owned()
        ))
    );
    compare_receipts(value.clone());
    value.candidates[1].hard_veto = false;
    rebind(&mut value);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::ProbabilityNotNormalized)
    );
    compare_receipts(value);
}

#[test]
fn all_stream_bits_and_full_q32_words_are_transport_preserved() {
    let q = ProbabilityQ32::ONE.raw();
    for byte in 0..32 {
        for bit in 0..8 {
            let mut stream = [0_u8; 32];
            stream[byte] = 1 << bit;
            let value = request_with(
                vec![candidate("candidate:a", i64::MIN, q, 0, q)],
                assignment(Digest32::from_array(stream), q - 1, 0),
            );
            let source = encode(&value, &[&value.candidates[0]]);
            assert_eq!(&source[64..96], &stream);
            assert_eq!(word(&source, 3), q - 1);
            assert_eq!(word(&source, HEADER_BYTES / 8), q);
            assert_eq!(compare_assignment(&value), Ok(()));
            compare_receipts(value);
        }
    }
    let value = request_with(
        vec![candidate("candidate:a", 0, q, 0, q)],
        assignment(Digest32::ZERO, q, q),
    );
    let source = encode(&value, &[]);
    assert_eq!(&source[64..96], &[0; 32]);
    assert_eq!(word(&source, 3), q);
    assert_eq!(word(&source, 4), q);
    assert_eq!(word(&source, 5), 0);
    assert_eq!(word(&source, HEADER_BYTES / 8 + 1), 0);
}

#[test]
fn maximum_original_u128_sum_and_last_candidate_error_are_not_narrowed() {
    let q = ProbabilityQ32::ONE.raw();
    let candidates = (0..128)
        .map(|index| candidate(&format!("candidate:{index:03}"), i64::MAX, q, 0, q))
        .collect();
    let mut value = request_with(candidates, assignment(digest(b"max stream"), 0, q));
    let original_total = value
        .candidates
        .iter()
        .try_fold(u128::from(q), |sum, candidate| {
            sum.checked_add(u128::from(candidate.assignment_probability.raw()))
        })
        .expect("bounded total");
    assert_eq!(original_total, 554_050_781_184);
    assert_eq!(
        u64::try_from(original_total).expect("exact u64 domain"),
        129 * q
    );
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::ProbabilityNotNormalized)
    );
    compare_receipts(value.clone());
    value.candidates[127].legal = false;
    rebind(&mut value);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::ProbabilityForIneligibleCandidate(
            "candidate:127".to_owned()
        ))
    );
    compare_receipts(value);
}

#[test]
fn deterministic_mode_keeps_its_early_ok_and_empty_eligible_semantics() {
    let q = ProbabilityQ32::ONE.raw();
    let mut value = request_with(
        (0..128)
            .map(|index| candidate(&format!("candidate:{index:03}"), 0, q, 0, q))
            .collect(),
        AssignmentModeV1::Deterministic,
    );
    for candidate in &mut value.candidates {
        candidate.legal = false;
    }
    rebind(&mut value);
    assert_eq!(component_validate_assignment(&value, &[]), Ok(()));
    assert_eq!(original::admit(&value, &[]), Ok(()));
    compare_receipts(value.clone());
    value.assignment = assignment(digest(b"empty eligible"), 0, q);
    for candidate in &mut value.candidates {
        candidate.assignment_probability = ProbabilityQ32::ZERO;
    }
    rebind(&mut value);
    assert_eq!(compare_assignment(&value), Ok(()));
    assert_eq!(
        decide_calibrated_v2(value.clone())
            .expect("original empty eligible")
            .disposition,
        CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate)
    );
    compare_receipts(value.clone());
    value.assignment = assignment(Digest32::ZERO, q, q);
    assert_eq!(
        compare_assignment(&value),
        Err(CalibratedError::EmptyDigest("random stream"))
    );
    compare_receipts(value);
}

#[test]
fn request_validation_and_each_risk_route_keep_the_original_call_order() {
    let q = ProbabilityQ32::ONE.raw();
    let base = request_with(
        vec![candidate("candidate:a", 0, q, 0, q)],
        assignment(digest(b"stream"), 0, 0),
    );
    let mut invalid = base.clone();
    invalid.objective_digest = Digest32::ZERO;
    invalid.assignment = assignment(Digest32::ZERO, q, q);
    assert_eq!(
        decide_calibrated_v2(invalid.clone()),
        Err(CalibratedError::EmptyDigest("objective"))
    );
    compare_receipts(invalid);
    let mut empty = base.clone();
    empty.candidates.clear();
    empty.assignment = assignment(Digest32::ZERO, q, q);
    assert_eq!(
        decide_calibrated(empty.clone()),
        Err(CalibratedError::CandidateCountOutOfRange)
    );
    compare_receipts(empty);
    for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
        for routing in [
            KernelRiskRouting::RequestRisk,
            KernelRiskRouting::ProfileSlowPath,
        ] {
            for bad_stream in [false, true] {
                let mut value = base.clone();
                value.risk_class = risk;
                if bad_stream {
                    value.assignment = assignment(Digest32::ZERO, q, q);
                }
                let current = decide_calibrated_with_routing(value.clone(), routing);
                let original = original::decide_calibrated_with_routing(value.clone(), routing);
                assert_eq!(current, original);
                if bad_stream {
                    assert_eq!(current, Err(CalibratedError::EmptyDigest("random stream")));
                }
                compare_receipts(value);
            }
        }
    }
    for excluded_by in 0..4 {
        let mut value = base.clone();
        match excluded_by {
            0 => value.candidates[0].legal = false,
            1 => value.candidates[0].hard_veto = true,
            2 => value.candidates[0].calibrated_confidence = ProbabilityQ32::ZERO,
            3 => value.candidates[0].ood_score = ProbabilityQ32::ONE,
            _ => unreachable!(),
        }
        rebind(&mut value);
        assert_eq!(
            compare_assignment(&value),
            Err(CalibratedError::ProbabilityForIneligibleCandidate(
                "candidate:a".to_owned()
            ))
        );
        compare_receipts(value);
    }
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
    reply[REPLY_HEADER_BYTES..REPLY_HEADER_BYTES + source.len()].copy_from_slice(source);
    reply
}

#[test]
fn typed_reply_admission_rejects_corruption_unknown_status_and_forged_error_indices() {
    let q = ProbabilityQ32::ONE.raw();
    let value = request_with(
        vec![
            candidate("candidate:a", 0, q, 0, q),
            candidate("candidate:b", 0, q, 0, 1),
            candidate("candidate:c", 0, q, 0, 0),
        ],
        assignment(digest(b"stream"), 0, 0),
    );
    let source = encode(&value, &[&value.candidates[0]]);
    let reply = valid_reply(&source, 3, 1);
    let written = reply.len() as u32;
    assert_eq!(
        decode(&value, &source, written, &reply),
        Err(CalibratedError::ProbabilityForIneligibleCandidate(
            "candidate:b".to_owned()
        ))
    );
    for length in [0, written - 1, written + 1, u32::MAX - 1, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&value, &source, length, &reply)).is_err());
    }
    for length in [0, 63, 64, reply.len() - 1] {
        assert!(
            std::panic::catch_unwind(|| decode(&value, &source, written, &reply[..length]))
                .is_err()
        );
    }
    for offset in (0..16).chain(24..32).chain(40..reply.len()) {
        let mut changed = reply.clone();
        changed[offset] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&value, &source, written, &changed)).is_err(),
            "reply byte {offset}"
        );
    }
    for index in [0, 2, 3, 128, u64::MAX] {
        let changed = valid_reply(&source, 3, index);
        assert!(std::panic::catch_unwind(|| decode(&value, &source, written, &changed)).is_err());
    }
    for status in [5, 6, 128, u64::MAX] {
        let changed = valid_reply(&source, status, u64::MAX);
        assert!(std::panic::catch_unwind(|| decode(&value, &source, written, &changed)).is_err());
    }
    for status in [0, 1, 2, 4] {
        let changed = valid_reply(&source, status, 0);
        assert!(std::panic::catch_unwind(|| decode(&value, &source, written, &changed)).is_err());
    }
    let mut deterministic = value.clone();
    deterministic.assignment = AssignmentModeV1::Deterministic;
    let source = encode(&deterministic, &[]);
    for status in [1, 2, 3, 4] {
        let changed = valid_reply(&source, status, u64::MAX);
        assert!(
            std::panic::catch_unwind(|| decode(
                &deterministic,
                &source,
                changed.len() as u32,
                &changed
            ))
            .is_err()
        );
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
fn malformed_native_reply_panics_and_request_errors_precede_the_assignment_call() {
    let q = ProbabilityQ32::ONE.raw();
    let request = request_with(
        vec![candidate("candidate:a", 0, q, 0, 0)],
        AssignmentModeV1::Deterministic,
    );
    let size = encode(&request, &[&request.candidates[0]]).len() + REPLY_OVERHEAD;
    for offset in [0, 8, 16, 24, 32, 40, 48, 64, 96, size - 1, size] {
        REPLY_FAULT.with(|slot| slot.set(Some(offset)));
        assert!(
            std::panic::catch_unwind(|| {
                super::validate_assignment(&request, &[&request.candidates[0]])
            })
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
    let mut high = request;
    high.risk_class = RiskClass::High;
    super::validate_assignment(&high, &[&high.candidates[0]])
        .expect("retained component accepts the original deterministic assignment");
    assert!(matches!(
        decide_calibrated_v2(high)
            .expect("original high risk")
            .disposition,
        CalibratedDispositionV1::SlowPath(SlowPathReasonV1::HighRisk)
    ));
    assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get), calls + 1);
}
