use super::super::AssignmentModeV1;
use super::super::CalibratedActionCandidateV1;
use super::super::CalibratedDecisionRequestV1;
use super::super::CalibratedError;
use super::super::CalibrationArtifactV1;
use super::super::CandidateSetCompletenessBindingV1;
use super::super::OodArtifactV1;
use super::super::RiskClass;
use super::super::canonical_candidate_order_digest_v1;
use super::super::canonical_candidate_set_digest_v1;
#[cfg(not(feature = "hia-oracle-components"))]
use super::super::validate_request as component_validate_request;
use super::CANDIDATE_BYTES;
use super::DIGEST_LABELS;
use super::HEADER_BYTES;
use super::REPLY_OVERHEAD;
use super::decode;
use super::encode;
use super::put;
#[cfg(feature = "hia-oracle-components")]
use super::validate_request as component_validate_request;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

fn candidate(id: &str) -> CalibratedActionCandidateV1 {
    CalibratedActionCandidateV1 {
        candidate_id: StableId::new(id).unwrap_or_else(|error| panic!("{error}")),
        legal: true,
        hard_veto: false,
        utility: FixedQ32::from_raw(-1),
        calibrated_confidence: ProbabilityQ32::ONE,
        ood_score: ProbabilityQ32::ZERO,
        assignment_probability: ProbabilityQ32::ONE,
        support_digest: Digest32::from_array([3; 32]),
    }
}

fn request(ids: &[&str]) -> CalibratedDecisionRequestV1 {
    let policy = Digest32::from_array([4; 32]);
    let objective_class = Digest32::from_array([2; 32]);
    let mut request = CalibratedDecisionRequestV1 {
        decision_id: StableId::new("request-test").unwrap_or_else(|error| panic!("{error}")),
        objective_digest: Digest32::from_array([1; 32]),
        objective_class_digest: objective_class,
        state_digest: Digest32::from_array([3; 32]),
        policy_digest: policy,
        policy_generation: 9,
        sequence: 20,
        minimum_confidence: ProbabilityQ32::ZERO,
        maximum_ece_ppm: 100,
        maximum_ood_false_acceptance_ppm: 100,
        risk_class: RiskClass::Low,
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: Digest32::from_array([5; 32]),
            generator_digest: Digest32::from_array([6; 32]),
            grammar_digest: Digest32::from_array([7; 32]),
            hard_filter_digest: Digest32::from_array([8; 32]),
            truncation_digest: Digest32::from_array([9; 32]),
            candidate_set_digest: Digest32::ZERO,
            canonical_order_digest: Digest32::ZERO,
            candidate_count: ids.len() as u32,
            omitted_count_bound: 0,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: Digest32::from_array([12; 32]),
            policy_digest: policy,
            objective_class_digest: objective_class,
            generation: 9,
            valid_from_sequence: 10,
            expires_after_sequence: 30,
            measured_ece_ppm: 100,
            subgroup_audit_digest: Digest32::from_array([13; 32]),
        },
        ood: OodArtifactV1 {
            artifact_digest: Digest32::from_array([14; 32]),
            policy_digest: policy,
            detector_digest: Digest32::from_array([15; 32]),
            support_digest: Digest32::from_array([16; 32]),
            generation: 9,
            valid_from_sequence: 10,
            expires_after_sequence: 30,
            maximum_in_domain_score: ProbabilityQ32::ONE,
            measured_false_acceptance_ppm: 100,
        },
        assignment: AssignmentModeV1::Deterministic,
        candidates: ids.iter().map(|id| candidate(id)).collect(),
    };
    rebind(&mut request);
    request
}

fn rebind(request: &mut CalibratedDecisionRequestV1) {
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates)
            .unwrap_or_else(|error| panic!("{error}"));
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates)
            .unwrap_or_else(|error| panic!("{error}"));
}

fn reply(source: &[u8], status: u64, detail: u64) -> Vec<u8> {
    let mut output = vec![0; source.len() + REPLY_OVERHEAD];
    for (index, value) in [
        1,
        super::word(source, 1),
        status,
        detail,
        source.len() as u64,
    ]
    .into_iter()
    .enumerate()
    {
        put(&mut output, index * 8, value);
    }
    output[64..64 + source.len()].copy_from_slice(source);
    output
}

#[test]
fn transport_preserves_the_original_candidate_order_and_complete_id_slots() {
    let value = request(&["z", "a"]);
    let source = encode(&value);
    let mut expected = vec![0; HEADER_BYTES + 2 * CANDIDATE_BYTES];
    for (index, value) in [1, 2, 2, 9, 20, 100, 100, 9, 10, 30, 100, 9, 10, 30, 100, 0]
        .into_iter()
        .enumerate()
    {
        put(&mut expected, index * 8, value);
    }
    for (index, digest) in [
        value.objective_digest,
        value.objective_class_digest,
        value.state_digest,
        value.policy_digest,
        value.completeness.receipt_digest,
        value.completeness.generator_digest,
        value.completeness.grammar_digest,
        value.completeness.hard_filter_digest,
        value.completeness.truncation_digest,
        value.completeness.candidate_set_digest,
        value.completeness.canonical_order_digest,
        value.calibration.artifact_digest,
        value.calibration.subgroup_audit_digest,
        value.ood.artifact_digest,
        value.ood.detector_digest,
        value.ood.support_digest,
        value.calibration.policy_digest,
        value.ood.policy_digest,
        value.calibration.objective_class_digest,
    ]
    .into_iter()
    .enumerate()
    {
        expected[128 + index * 32..160 + index * 32].copy_from_slice(digest.as_array());
    }
    for (index, id) in [b'z', b'a'].into_iter().enumerate() {
        let row = HEADER_BYTES + index * CANDIDATE_BYTES;
        for (word, value) in [1, 1, 0, u64::MAX, 1 << 32, 0, 1 << 32]
            .into_iter()
            .enumerate()
        {
            put(&mut expected, row + word * 8, value);
        }
        expected[row + 56..row + 88].copy_from_slice(&[3; 32]);
        expected[row + 88] = id;
    }
    assert_eq!(source, expected);
}

#[test]
fn out_of_range_real_vectors_encode_only_the_header() {
    let original = request(&["a"]);
    for count in [0, 129] {
        let mut value = original.clone();
        value.candidates = vec![candidate("duplicate"); count];
        let mut expected = encode(&original)[..HEADER_BYTES].to_vec();
        put(&mut expected, 8, count as u64);
        assert_eq!(encode(&value), expected);
    }
}

#[test]
fn ignored_original_fields_do_not_enter_the_admission_transport() {
    let value = request(&["a", "b"]);
    let expected = encode(&value);
    let mut changed = value;
    changed.decision_id = StableId::new("Z".repeat(128)).unwrap_or_else(|error| panic!("{error}"));
    changed.minimum_confidence = ProbabilityQ32::ONE;
    changed.risk_class = RiskClass::High;
    changed.completeness.omitted_count_bound = u32::MAX;
    changed.ood.maximum_in_domain_score = ProbabilityQ32::ZERO;
    changed.assignment = AssignmentModeV1::CounterBased {
        random_stream_digest: Digest32::ZERO,
        draw: ProbabilityQ32::ONE,
        abstain_probability: ProbabilityQ32::ONE,
    };
    assert_eq!(encode(&changed), expected);
}

#[test]
fn decoder_preserves_complete_original_errors() {
    let source = encode(&request(&["a"]));
    for (status, expected) in [
        (0, Ok(())),
        (1, Err(CalibratedError::CandidateCountOutOfRange)),
        (3, Err(CalibratedError::CandidateSetMismatch)),
        (4, Err(CalibratedError::CandidateOrderDigestMismatch)),
        (5, Err(CalibratedError::CandidateCountMismatch)),
        (6, Err(CalibratedError::ArtifactPolicyMismatch)),
        (7, Err(CalibratedError::ArtifactObjectiveMismatch)),
        (8, Err(CalibratedError::ArtifactGenerationMismatch)),
        (9, Err(CalibratedError::ArtifactWindowInvalid)),
        (10, Err(CalibratedError::ArtifactExpired)),
        (11, Err(CalibratedError::CalibrationQualityInsufficient)),
        (12, Err(CalibratedError::OodQualityInsufficient)),
        (13, Err(CalibratedError::NonCanonicalCandidateOrder)),
    ] {
        let output = reply(&source, status, u64::MAX);
        assert_eq!(decode(&source, output.len() as u32, &output), expected);
    }
    for (index, label) in DIGEST_LABELS.into_iter().enumerate() {
        let output = reply(&source, 2, index as u64);
        assert_eq!(
            decode(&source, output.len() as u32, &output),
            Err(CalibratedError::EmptyDigest(label))
        );
    }
}

#[test]
fn malformed_native_replies_fail_closed() {
    let source = encode(&request(&["a"]));
    let output = reply(&source, 0, u64::MAX);
    for offset in [0, 8, 32, 40, 48, 56, 64, output.len() - 1] {
        let mut damaged = output.clone();
        damaged[offset] ^= 1;
        assert!(
            std::panic::catch_unwind(|| decode(&source, damaged.len() as u32, &damaged)).is_err()
        );
    }
    for (status, detail) in [
        (14, u64::MAX),
        (u64::MAX, u64::MAX),
        (0, 0),
        (2, 17),
        (2, u64::MAX),
    ] {
        let damaged = reply(&source, status, detail);
        assert!(
            std::panic::catch_unwind(|| decode(&source, damaged.len() as u32, &damaged)).is_err()
        );
    }
    for written in [0, output.len() as u32 - 1, output.len() as u32 + 1] {
        assert!(std::panic::catch_unwind(|| decode(&source, written, &output)).is_err());
    }
}

#[cfg(feature = "hia-oracle-components")]
std::thread_local! {
    static REPLY_FAULT: std::cell::Cell<u8> = const { std::cell::Cell::new(0) };
}

#[cfg(feature = "hia-oracle-components")]
pub(super) fn corrupt_reply(written: u32, output: &mut [u8]) -> u32 {
    match REPLY_FAULT.get() {
        0 => written,
        1 => written.saturating_sub(1),
        2 => {
            put(output, 16, 14);
            written
        }
        3 => {
            output[64] ^= 1;
            written
        }
        _ => panic!("unknown request reply test fault"),
    }
}

#[test]
fn validator_preserves_interleaved_order_and_support_errors() {
    let mut earlier_support = request(&["a", "c", "b"]);
    earlier_support.candidates[0].support_digest = Digest32::ZERO;
    rebind(&mut earlier_support);
    assert_eq!(
        component_validate_request(&earlier_support),
        Err(CalibratedError::EmptyDigest("candidate support"))
    );

    let mut same_row = request(&["a", "c", "b"]);
    same_row.candidates[2].support_digest = Digest32::ZERO;
    rebind(&mut same_row);
    assert_eq!(
        component_validate_request(&same_row),
        Err(CalibratedError::NonCanonicalCandidateOrder)
    );
}

#[test]
fn validator_keeps_actual_vector_count_ahead_of_all_other_errors() {
    for count in [0, 129] {
        let mut value = request(&["a"]);
        value.candidates = vec![candidate("duplicate"); count];
        value.objective_digest = Digest32::ZERO;
        value.calibration.policy_digest = Digest32::ZERO;
        value.completeness.candidate_count = u32::MAX;
        assert_eq!(
            component_validate_request(&value),
            Err(CalibratedError::CandidateCountOutOfRange)
        );
    }
}

#[test]
fn validator_preserves_the_order_of_all_sixteen_required_header_digests() {
    for index in 0..16 {
        let mut value = request(&["a"]);
        let fields = [
            &mut value.objective_digest,
            &mut value.objective_class_digest,
            &mut value.state_digest,
            &mut value.policy_digest,
            &mut value.completeness.receipt_digest,
            &mut value.completeness.generator_digest,
            &mut value.completeness.grammar_digest,
            &mut value.completeness.hard_filter_digest,
            &mut value.completeness.truncation_digest,
            &mut value.completeness.candidate_set_digest,
            &mut value.completeness.canonical_order_digest,
            &mut value.calibration.artifact_digest,
            &mut value.calibration.subgroup_audit_digest,
            &mut value.ood.artifact_digest,
            &mut value.ood.detector_digest,
            &mut value.ood.support_digest,
        ];
        for field in fields.into_iter().skip(index) {
            *field = Digest32::ZERO;
        }
        assert_eq!(
            component_validate_request(&value),
            Err(CalibratedError::EmptyDigest(DIGEST_LABELS[index]))
        );
    }
}

#[test]
fn validator_preserves_candidate_hash_and_declared_count_priority() {
    let original = request(&["a", "b"]);
    let mut value = original.clone();
    value.completeness.candidate_set_digest = Digest32::from_array([0x71; 32]);
    value.completeness.canonical_order_digest = Digest32::from_array([0x72; 32]);
    value.completeness.candidate_count = u32::MAX;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::CandidateSetMismatch)
    );
    value.completeness.candidate_set_digest = original.completeness.candidate_set_digest;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::CandidateOrderDigestMismatch)
    );
    value.completeness.canonical_order_digest = original.completeness.canonical_order_digest;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::CandidateCountMismatch)
    );
}

#[test]
fn validator_preserves_artifact_errors_and_inclusive_integer_boundaries() {
    let mut value = request(&["a"]);
    value.calibration.policy_digest = Digest32::ZERO;
    value.calibration.objective_class_digest = Digest32::ZERO;
    value.calibration.generation = u64::MAX;
    value.calibration.valid_from_sequence = 30;
    value.calibration.expires_after_sequence = 10;
    value.calibration.measured_ece_ppm = u32::MAX;
    value.ood.measured_false_acceptance_ppm = u32::MAX;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::ArtifactPolicyMismatch)
    );
    value.calibration.policy_digest = value.policy_digest;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::ArtifactObjectiveMismatch)
    );
    value.calibration.objective_class_digest = value.objective_class_digest;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::ArtifactGenerationMismatch)
    );
    value.calibration.generation = value.policy_generation;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::ArtifactWindowInvalid)
    );
    value.calibration.valid_from_sequence = 0;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::ArtifactExpired)
    );
    value.calibration.expires_after_sequence = value.sequence;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::CalibrationQualityInsufficient)
    );
    value.maximum_ece_ppm = u32::MAX;
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::OodQualityInsufficient)
    );
    value.maximum_ood_false_acceptance_ppm = u32::MAX;
    assert_eq!(component_validate_request(&value), Ok(()));
    for sequence in [0, u64::MAX] {
        value.sequence = sequence;
        value.policy_generation = u64::MAX;
        value.calibration.generation = u64::MAX;
        value.ood.generation = u64::MAX;
        value.calibration.valid_from_sequence = 0;
        value.calibration.expires_after_sequence = u64::MAX;
        value.ood.valid_from_sequence = 0;
        value.ood.expires_after_sequence = u64::MAX;
        assert_eq!(component_validate_request(&value), Ok(()));
    }
}

#[test]
fn validator_preserves_complete_digest_tails_and_the_maximum_typed_candidate_vector() {
    let mut value = request(&["a"]);
    let mut sparse = [0; 32];
    sparse[31] = 1;
    value.objective_digest = Digest32::from_array(sparse);
    value.candidates = (0..128)
        .map(|index| candidate(&format!("{}:{index:03}", "x".repeat(124))))
        .collect();
    value.completeness.candidate_count = 128;
    value.candidates[127].support_digest = Digest32::from_array(sparse);
    rebind(&mut value);
    assert_eq!(component_validate_request(&value), Ok(()));
    let mut shifted = value.policy_digest.into_array();
    shifted[31] ^= 1;
    value.calibration.policy_digest = Digest32::from_array(shifted);
    assert_eq!(
        component_validate_request(&value),
        Err(CalibratedError::ArtifactPolicyMismatch)
    );
}

#[cfg(feature = "hia-oracle-components")]
#[test]
fn native_errors_and_corrupted_replies_never_fall_back_to_rust() {
    struct Reset;
    impl Drop for Reset {
        fn drop(&mut self) {
            REPLY_FAULT.set(0);
        }
    }
    let value = request(&["a"]);
    assert_eq!(component_validate_request(&value), Ok(()));
    for fault in [1, 2, 3] {
        let _reset = Reset;
        REPLY_FAULT.set(fault);
        assert!(std::panic::catch_unwind(|| component_validate_request(&value)).is_err());
    }
}
