#[cfg(not(feature = "hia-oracle-components"))]
use super::super::output_distribution as component_output_distribution;
use super::super::*;
use super::CANDIDATE_BYTES;
use super::HEADER_BYTES;
use super::REPLY_HEADER_BYTES;
use super::REPLY_OVERHEAD;
use super::decode;
use super::encode;
#[cfg(feature = "hia-oracle-components")]
use super::output_distribution as component_output_distribution;
use super::put;
use super::word;

mod original {
    use std::collections::BTreeSet;

    use super::super::super::*;
    include!(
        "../../../hia/tests/fixtures/intuition_assignment/original_validate_assignment.rs.txt"
    );
    include!("../../../hia/tests/fixtures/intuition_selection/original_select.rs.txt");
    include!(
        "../../../hia/tests/fixtures/intuition_distribution/original_output_distribution.rs.txt"
    );
    include!(
        "../../../hia/tests/fixtures/intuition_distribution/original_decide_calibrated_with_routing.rs.txt"
    );
    include!(
        "../../../hia/tests/fixtures/intuition_selection/original_decide_calibrated_v2.rs.txt"
    );

    pub(super) fn decide_calibrated(
        request: CalibratedDecisionRequestV1,
    ) -> Result<CalibratedIntuitionReceiptV1, CalibratedError> {
        decide_calibrated_with_routing(request, KernelRiskRouting::RequestRisk)
    }

    pub(super) fn distribution(
        request: &CalibratedDecisionRequestV1,
        disposition: &CalibratedDispositionV1,
    ) -> Result<
        (
            Vec<CalibratedCandidatePropensityV1>,
            ProbabilityQ32,
            ProbabilityQ32,
        ),
        CalibratedError,
    > {
        output_distribution(request, disposition)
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

fn compare_distribution(
    request: &CalibratedDecisionRequestV1,
    disposition: &CalibratedDispositionV1,
) {
    assert_eq!(
        component_output_distribution(request, disposition),
        original::distribution(request, disposition)
    );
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
fn private_distribution_preserves_mode_disposition_original_order_and_mass() {
    let q = ProbabilityQ32::ONE.raw();
    for count in [1, 2, 128] {
        for abstain in [0, 1, q / 2, q - 1, q] {
            for counter in [false, true] {
                let candidates = (0..count)
                    .map(|index| {
                        candidate(
                            &format!("candidate:{index:03}"),
                            i64::MIN,
                            q,
                            /* ood */ 0,
                            [0, 1, q / 2, q - 1, q][index % 5],
                        )
                    })
                    .collect();
                let mode = if counter {
                    assignment(Digest32::ZERO, q, abstain)
                } else {
                    AssignmentModeV1::Deterministic
                };
                let request = request_with(candidates, mode);
                let dispositions = [
                    CalibratedDispositionV1::Selected(request.candidates[0].candidate_id.clone()),
                    CalibratedDispositionV1::Selected(id("missing:selected")),
                    CalibratedDispositionV1::SlowPath(SlowPathReasonV1::HighRisk),
                    CalibratedDispositionV1::SlowPath(SlowPathReasonV1::OutOfDistribution),
                    CalibratedDispositionV1::SlowPath(SlowPathReasonV1::LowConfidence),
                    CalibratedDispositionV1::SlowPath(SlowPathReasonV1::Unsupported),
                    CalibratedDispositionV1::Abstained(AbstentionReasonV1::NoLegalCandidate),
                    CalibratedDispositionV1::Abstained(AbstentionReasonV1::RandomizedAbstain),
                ];
                for disposition in dispositions {
                    compare_distribution(&request, &disposition);
                }
            }
        }
    }
    let request = request_with(
        vec![
            candidate("z:._-", /* utility */ 0, q, /* ood */ 0, q),
            candidate(
                "a:._-", /* utility */ 0, q, /* ood */ 0, /* assignment */ 1,
            ),
            candidate("z:._-", /* utility */ 0, q, /* ood */ 0, q),
        ],
        AssignmentModeV1::Deterministic,
    );
    let disposition = CalibratedDispositionV1::Selected(id("z:._-"));
    compare_distribution(&request, &disposition);
    let result = component_output_distribution(&request, &disposition).expect("private domain");
    assert_eq!(
        result,
        (
            vec![
                CalibratedCandidatePropensityV1 {
                    candidate_id: id("z:._-"),
                    probability: ProbabilityQ32::ONE
                },
                CalibratedCandidatePropensityV1 {
                    candidate_id: id("a:._-"),
                    probability: ProbabilityQ32::ZERO
                },
                CalibratedCandidatePropensityV1 {
                    candidate_id: id("z:._-"),
                    probability: ProbabilityQ32::ONE
                },
            ],
            ProbabilityQ32::ZERO,
            ProbabilityQ32::ZERO,
        )
    );
}

#[test]
fn every_selected_index_and_full_128_byte_identifier_is_preserved() {
    let q = ProbabilityQ32::ONE.raw();
    let prefix = "a".repeat(124);
    let request = request_with(
        (0..128)
            .map(|index| {
                candidate(
                    &format!("{prefix}:{index:03}"),
                    i64::MAX,
                    q,
                    /* ood */ 0,
                    q,
                )
            })
            .collect(),
        AssignmentModeV1::Deterministic,
    );
    for candidate in &request.candidates {
        let disposition = CalibratedDispositionV1::Selected(candidate.candidate_id.clone());
        compare_distribution(&request, &disposition);
    }
    for index in 0..128 {
        let mut bytes = vec![b'a'; 128];
        bytes[index] = b'b';
        let selected = id(std::str::from_utf8(&bytes).expect("ASCII id"));
        let request = request_with(
            vec![
                candidate(
                    &"a".repeat(128),
                    /* utility */ 0,
                    q,
                    /* ood */ 0,
                    q,
                ),
                candidate(
                    selected.as_str(),
                    /* utility */ 0,
                    q,
                    /* ood */ 0,
                    q,
                ),
            ],
            AssignmentModeV1::Deterministic,
        );
        compare_distribution(&request, &CalibratedDispositionV1::Selected(selected));
    }
}

#[test]
fn public_full_receipts_and_deny_all_match_original_across_risk_and_exclusion_routes() {
    let q = ProbabilityQ32::ONE.raw();
    for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
        for exclusion in 0..5 {
            for counter in [false, true] {
                for abstain in [0, q] {
                    let mass = if exclusion == 0 && abstain == 0 { q } else { 0 };
                    let mode = if counter {
                        assignment(digest(b"stream"), /* draw */ 0, q - mass)
                    } else {
                        AssignmentModeV1::Deterministic
                    };
                    let mut request = request_with(
                        vec![candidate(
                            "candidate:a",
                            /* utility */ 0,
                            q,
                            /* ood */ 0,
                            mass,
                        )],
                        mode,
                    );
                    request.risk_class = risk;
                    match exclusion {
                        0 => {}
                        1 => request.candidates[0].legal = false,
                        2 => request.candidates[0].hard_veto = true,
                        3 => request.candidates[0].calibrated_confidence = ProbabilityQ32::ZERO,
                        4 => request.candidates[0].ood_score = ProbabilityQ32::ONE,
                        _ => unreachable!(),
                    }
                    rebind(&mut request);
                    compare_receipts(request.clone());
                    for routing in [
                        KernelRiskRouting::RequestRisk,
                        KernelRiskRouting::ProfileSlowPath,
                    ] {
                        let actual = decide_calibrated_with_routing(request.clone(), routing);
                        let expected =
                            original::decide_calibrated_with_routing(request.clone(), routing);
                        assert_eq!(actual, expected);
                        assert_eq!(
                            actual.expect("valid public request").authority,
                            AuthorityPosture::DENY_ALL
                        );
                    }
                }
            }
        }
    }
}

#[test]
fn original_request_and_assignment_error_priority_precedes_distribution() {
    let q = ProbabilityQ32::ONE.raw();
    let mut request = request_with(
        vec![candidate(
            "candidate:a",
            /* utility */ 0,
            q,
            /* ood */ 0,
            q,
        )],
        assignment(Digest32::ZERO, q, q),
    );
    request.objective_digest = Digest32::ZERO;
    assert_eq!(
        decide_calibrated_v2(request.clone()),
        Err(CalibratedError::EmptyDigest("objective"))
    );
    compare_receipts(request.clone());
    request.objective_digest = digest(b"objective");
    assert_eq!(
        decide_calibrated_v2(request.clone()),
        Err(CalibratedError::EmptyDigest("random stream"))
    );
    compare_receipts(request.clone());
    request.assignment = assignment(digest(b"stream"), q, q);
    assert_eq!(
        decide_calibrated_v2(request.clone()),
        Err(CalibratedError::RandomDrawOutOfRange)
    );
    compare_receipts(request.clone());
    request.assignment = assignment(digest(b"stream"), /* draw */ 0, q);
    request.candidates[0].legal = false;
    rebind(&mut request);
    assert_eq!(
        decide_calibrated_v2(request.clone()),
        Err(CalibratedError::ProbabilityForIneligibleCandidate(
            "candidate:a".to_owned()
        ))
    );
    compare_receipts(request.clone());
    request.candidates[0].legal = true;
    rebind(&mut request);
    assert_eq!(
        decide_calibrated_v2(request.clone()),
        Err(CalibratedError::ProbabilityNotNormalized)
    );
    compare_receipts(request);
}

fn valid_reply(
    request: &CalibratedDecisionRequestV1,
    disposition: &CalibratedDispositionV1,
) -> (Vec<u8>, Vec<u8>) {
    let source = encode(request, disposition);
    let (propensities, abstain, slow) =
        original::distribution(request, disposition).expect("original output");
    let mut reply = vec![0; source.len() + propensities.len() * 8 + REPLY_OVERHEAD];
    for (slot, value) in [
        1,
        word(&source, /* index */ 1),
        word(&source, /* index */ 3),
        propensities.len() as u64,
        abstain.raw(),
        slow.raw(),
        source.len() as u64,
        (propensities.len() * 8) as u64,
    ]
    .into_iter()
    .enumerate()
    {
        put(&mut reply, slot, value);
    }
    reply[REPLY_HEADER_BYTES..REPLY_HEADER_BYTES + source.len()].copy_from_slice(&source);
    for (index, value) in propensities.iter().enumerate() {
        put(
            &mut reply,
            (REPLY_HEADER_BYTES + source.len()) / 8 + index,
            value.probability.raw(),
        );
    }
    (source, reply)
}

#[test]
fn reply_admission_rejects_header_echo_tail_length_and_probability_corruption() {
    let q = ProbabilityQ32::ONE.raw();
    let request = request_with(
        vec![candidate(
            "candidate:a",
            /* utility */ 0,
            q,
            /* ood */ 0,
            q,
        )],
        AssignmentModeV1::Deterministic,
    );
    let disposition = CalibratedDispositionV1::Selected(id("candidate:a"));
    let (source, reply) = valid_reply(&request, &disposition);
    let written = reply.len() as u32;
    assert_eq!(
        decode(&request, &source, written, &reply),
        original::distribution(&request, &disposition).expect("original")
    );
    for length in [0, written - 1, written + 1, u32::MAX - 1, u32::MAX] {
        assert!(std::panic::catch_unwind(|| decode(&request, &source, length, &reply)).is_err());
    }
    for length in [0, 63, 64, reply.len() - 1] {
        assert!(
            std::panic::catch_unwind(|| decode(&request, &source, written, &reply[..length]))
                .is_err()
        );
    }
    let probabilities_at = REPLY_HEADER_BYTES + source.len();
    for offset in (0..32)
        .chain(48..probabilities_at)
        .chain(probabilities_at + 8..reply.len())
    {
        let mut changed = reply.clone();
        changed[offset] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err(),
            "reply byte {offset}"
        );
    }
    for slot in [4, 5, probabilities_at / 8] {
        for value in [q + 1, u64::MAX] {
            let mut changed = reply.clone();
            put(&mut changed, slot, value);
            assert!(
                std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err()
            );
        }
    }
    let mut changed = reply;
    put(&mut changed, /* index */ 5, /* value */ 1);
    assert!(std::panic::catch_unwind(|| decode(&request, &source, written, &changed)).is_err());
}

#[test]
fn bounded_transport_preserves_full_ids_and_all_q32_words_without_normalizing() {
    let q = ProbabilityQ32::ONE.raw();
    let request = request_with(
        (0..128)
            .map(|index| {
                candidate(
                    &format!("candidate:{index:03}"),
                    i64::MIN,
                    q,
                    /* ood */ 0,
                    q,
                )
            })
            .collect(),
        assignment(Digest32::ZERO, q, q),
    );
    let disposition = CalibratedDispositionV1::Selected(id(&"z".repeat(128)));
    let source = encode(&request, &disposition);
    assert_eq!(source.len(), 18624);
    assert_eq!(word(&source, /* index */ 5), q);
    assert_eq!(word(&source, /* index */ 6), 128);
    assert_eq!(word(&source, /* index */ 7), 0);
    assert_eq!(&source[64..192], &[b'z'; 128]);
    for (index, candidate) in request.candidates.iter().enumerate() {
        let offset = HEADER_BYTES + CANDIDATE_BYTES * index;
        let id = candidate.candidate_id.as_str().as_bytes();
        assert_eq!(word(&source, offset / 8), id.len() as u64);
        assert_eq!(word(&source, offset / 8 + 1), q);
        assert_eq!(&source[offset + 16..offset + 16 + id.len()], id);
        assert!(
            source[offset + 16 + id.len()..offset + CANDIDATE_BYTES]
                .iter()
                .all(|byte| *byte == 0)
        );
    }
    compare_distribution(&request, &disposition);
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
fn malformed_native_reply_panics_and_earlier_errors_do_not_call_distribution() {
    let q = ProbabilityQ32::ONE.raw();
    let request = request_with(
        vec![candidate(
            "candidate:a",
            /* utility */ 0,
            q,
            /* ood */ 0,
            /* assignment */ 0,
        )],
        AssignmentModeV1::Deterministic,
    );
    let size = encode(
        &request,
        &CalibratedDispositionV1::Selected(id("candidate:a")),
    )
    .len()
        + 8
        + REPLY_OVERHEAD;
    for offset in [0, 8, 16, 24, 40, 48, 56, 64, 96, size - 1, size] {
        REPLY_FAULT.with(|slot| slot.set(Some(offset)));
        assert!(
            std::panic::catch_unwind(|| {
                super::output_distribution(
                    &request,
                    &CalibratedDispositionV1::Selected(id("candidate:a")),
                )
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
    let mut rejected = request.clone();
    rejected.assignment = assignment(Digest32::ZERO, q, q);
    assert_eq!(
        decide_calibrated_v2(rejected),
        Err(CalibratedError::EmptyDigest("random stream"))
    );
    assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get), calls);
    let mut high = request;
    high.risk_class = RiskClass::High;
    let actual = decide_calibrated_v2(high.clone()).expect("high-risk output");
    assert_eq!(
        super::output_distribution(&high, &actual.disposition),
        original::distribution(&high, &actual.disposition),
    );
    assert_eq!(
        actual,
        original::decide_calibrated_v2(high).expect("original high-risk output")
    );
    assert_eq!(NATIVE_CALLS.with(std::cell::Cell::get), calls + 1);
}
