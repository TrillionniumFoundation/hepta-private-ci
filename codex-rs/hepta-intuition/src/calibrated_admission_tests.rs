use super::*;

fn base_request() -> CalibratedDecisionRequestV1 {
    request_with(
        vec![
            candidate("candidate:a", 1, ProbabilityQ32::ONE.raw(), 0, 0),
            candidate("candidate:b", 2, ProbabilityQ32::ONE.raw(), 0, 0),
        ],
        AssignmentModeV1::Deterministic,
    )
}

fn compare(request: &CalibratedDecisionRequestV1) -> Result<(), CalibratedError> {
    let original = validate_request(request);
    assert_eq!(admission_native::validate(request), original);
    original
}

fn rebind(request: &mut CalibratedDecisionRequestV1) {
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).unwrap();
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates).unwrap();
    request.completeness.candidate_count = request.candidates.len() as u32;
}

#[test]
fn admission_preserves_count_and_digest_error_order() {
    let fields: [fn(&mut CalibratedDecisionRequestV1) -> &mut Digest32; 16] = [
        |r| &mut r.objective_digest,
        |r| &mut r.objective_class_digest,
        |r| &mut r.state_digest,
        |r| &mut r.policy_digest,
        |r| &mut r.completeness.receipt_digest,
        |r| &mut r.completeness.generator_digest,
        |r| &mut r.completeness.grammar_digest,
        |r| &mut r.completeness.hard_filter_digest,
        |r| &mut r.completeness.truncation_digest,
        |r| &mut r.completeness.candidate_set_digest,
        |r| &mut r.completeness.canonical_order_digest,
        |r| &mut r.calibration.artifact_digest,
        |r| &mut r.calibration.subgroup_audit_digest,
        |r| &mut r.ood.artifact_digest,
        |r| &mut r.ood.detector_digest,
        |r| &mut r.ood.support_digest,
    ];
    for (index, field) in fields.iter().enumerate() {
        for later in index..fields.len() {
            let mut request = base_request();
            *field(&mut request) = Digest32::ZERO;
            *fields[later](&mut request) = Digest32::ZERO;
            request.completeness.candidate_count = 0;
            request.calibration.policy_digest = Digest32::ZERO;
            assert!(matches!(
                compare(&request),
                Err(CalibratedError::EmptyDigest(_))
            ));
        }
    }
    for count in [0, 1, 127, 128, 129] {
        let mut request = base_request();
        request.candidates = (0..count)
            .map(|index| candidate(&format!("candidate:{index:03}"), 0, 0, 0, 0))
            .collect();
        if (1..=128).contains(&count) {
            rebind(&mut request);
            assert_eq!(compare(&request), Ok(()));
        } else {
            request.objective_digest = Digest32::ZERO;
            assert_eq!(
                compare(&request),
                Err(CalibratedError::CandidateCountOutOfRange)
            );
            assert_eq!(admission_native::encode(&request).len(), 800);
        }
    }
}

#[test]
fn admission_preserves_artifact_equality_and_inclusive_windows() {
    let mutations: [fn(&mut CalibratedDecisionRequestV1); 17] = [
        |r| r.completeness.candidate_set_digest = digest(b"wrong set"),
        |r| r.completeness.canonical_order_digest = digest(b"wrong order"),
        |r| r.completeness.candidate_count = 7,
        |r| r.calibration.policy_digest = Digest32::ZERO,
        |r| r.ood.policy_digest = Digest32::ZERO,
        |r| r.calibration.objective_class_digest = Digest32::ZERO,
        |r| r.calibration.generation += 1,
        |r| r.ood.generation += 1,
        |r| r.calibration.valid_from_sequence = 101,
        |r| r.ood.valid_from_sequence = 101,
        |r| r.calibration.valid_from_sequence = 11,
        |r| r.calibration.expires_after_sequence = 9,
        |r| r.ood.valid_from_sequence = 11,
        |r| r.ood.expires_after_sequence = 9,
        |r| r.calibration.measured_ece_ppm = r.maximum_ece_ppm + 1,
        |r| r.ood.measured_false_acceptance_ppm = r.maximum_ood_false_acceptance_ppm + 1,
        |r| r.candidates[0].support_digest = Digest32::ZERO,
    ];
    for first in 0..mutations.len() {
        for later in first..mutations.len() {
            let mut request = base_request();
            mutations[first](&mut request);
            mutations[later](&mut request);
            assert!(compare(&request).is_err());
        }
    }
    for generation in [0, u64::MAX] {
        for sequence in [0, 1, u64::MAX - 1, u64::MAX] {
            for quality in [0, 1_000_001, u32::MAX] {
                let mut request = base_request();
                request.policy_generation = generation;
                request.calibration.generation = generation;
                request.ood.generation = generation;
                request.sequence = sequence;
                request.calibration.valid_from_sequence = sequence;
                request.calibration.expires_after_sequence = sequence;
                request.ood.valid_from_sequence = sequence;
                request.ood.expires_after_sequence = sequence;
                request.maximum_ece_ppm = quality;
                request.calibration.measured_ece_ppm = quality;
                request.maximum_ood_false_acceptance_ppm = quality;
                request.ood.measured_false_acceptance_ppm = quality;
                assert_eq!(compare(&request), Ok(()));
            }
        }
    }
}

#[test]
fn admission_preserves_byte_order_and_per_row_support_precedence() {
    for (left, right) in [
        ("a", "aa"),
        ("aa", "b"),
        ("a", "a"),
        ("b", "aa"),
        ("Z", "a"),
        ("a", "Z"),
    ] {
        let mut request = base_request();
        request.candidates[0].candidate_id = id(left);
        request.candidates[1].candidate_id = id(right);
        rebind(&mut request);
        let expected = if left < right {
            Ok(())
        } else {
            Err(CalibratedError::NonCanonicalCandidateOrder)
        };
        assert_eq!(compare(&request), expected);
        request.candidates[0].support_digest = Digest32::ZERO;
        rebind(&mut request);
        assert_eq!(
            compare(&request),
            Err(CalibratedError::EmptyDigest("candidate support"))
        );
        request.candidates[0].support_digest = digest(b"restored");
        request.candidates[1].support_digest = Digest32::ZERO;
        rebind(&mut request);
        assert_eq!(
            compare(&request),
            if left < right {
                Err(CalibratedError::EmptyDigest("candidate support"))
            } else {
                Err(CalibratedError::NonCanonicalCandidateOrder)
            }
        );
    }
    let mut request = base_request();
    request.candidates[0].candidate_id = id(&"a".repeat(128));
    request.candidates[1].candidate_id = id(&"b".repeat(128));
    rebind(&mut request);
    assert_eq!(compare(&request), Ok(()));
}

#[test]
fn admission_rejects_inconsistent_native_reply_metadata() {
    for (count, words) in [
        (2, [0, 2, 0]),
        (2, [1, 3, 0]),
        (2, [1, 2, 1]),
        (0, [1, 0, 0]),
        (129, [1, 129, 0]),
        (2, [1, 2, 12]),
        (2, [1, 2, 272]),
        (2, [1, 2, 512]),
        (2, [1, 2, 514]),
        (2, [1, 2, 770]),
        (128, [1, 128, 896]),
        (2, [1, 2, u64::MAX]),
    ] {
        assert!(std::panic::catch_unwind(|| admission_native::decode(count, words)).is_err());
    }
}
