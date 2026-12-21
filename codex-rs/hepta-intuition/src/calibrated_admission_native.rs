//! Bounded framing for calibrated request admission. Canonical hashing keeps
//! the original encoding; HIA evaluates the ordered policy checks.
use super::*;

pub(super) fn validate(request: &CalibratedDecisionRequestV1) -> Result<(), CalibratedError> {
    let source = encode(request);
    let mut output = [0xa5; 24];
    let written = codex_utils_hia_native::intuition_admission(&source, &mut output, &mut [])
        .unwrap_or_else(|error| panic!("HIA intuition admission ABI failed: {error}"));
    assert_eq!(written, 24, "HIA intuition admission reply length differs");
    let words = std::array::from_fn(|index| {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(&output[index * 8..(index + 1) * 8]);
        u64::from_le_bytes(bytes)
    });
    decode(request.candidates.len(), words)
}

pub(super) fn encode(request: &CalibratedDecisionRequestV1) -> Vec<u8> {
    let count = request.candidates.len();
    // This bounds serialization. An invalid count is still sent to HIA and
    // receives its original domain error before any digest or candidate read.
    let rows = if (1..=MAX_CANDIDATES).contains(&count) {
        count
    } else {
        0
    };
    let (computed_set, computed_order) = if rows == 0 {
        (Digest32::ZERO, Digest32::ZERO)
    } else {
        (
            canonical_candidate_set_digest_v1(&request.candidates)
                .unwrap_or_else(|error| panic!("bounded candidate encoding failed: {error}")),
            canonical_candidate_order_digest_v1(&request.candidates)
                .unwrap_or_else(|error| panic!("bounded candidate order encoding failed: {error}")),
        )
    };
    let mut source = Vec::with_capacity(800 + 168 * rows);
    for value in [
        1,
        count as u64,
        u64::from(request.completeness.candidate_count),
        request.policy_generation,
        request.sequence,
        request.calibration.generation,
        request.calibration.valid_from_sequence,
        request.calibration.expires_after_sequence,
        u64::from(request.calibration.measured_ece_ppm),
        request.ood.generation,
        request.ood.valid_from_sequence,
        request.ood.expires_after_sequence,
        u64::from(request.ood.measured_false_acceptance_ppm),
        u64::from(request.maximum_ece_ppm),
        u64::from(request.maximum_ood_false_acceptance_ppm),
        0,
    ] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for digest in [
        request.objective_digest,
        request.objective_class_digest,
        request.state_digest,
        request.policy_digest,
        request.completeness.receipt_digest,
        request.completeness.generator_digest,
        request.completeness.grammar_digest,
        request.completeness.hard_filter_digest,
        request.completeness.truncation_digest,
        request.completeness.candidate_set_digest,
        request.completeness.canonical_order_digest,
        request.calibration.artifact_digest,
        request.calibration.subgroup_audit_digest,
        request.ood.artifact_digest,
        request.ood.detector_digest,
        request.ood.support_digest,
        request.calibration.policy_digest,
        request.ood.policy_digest,
        request.calibration.objective_class_digest,
        computed_set,
        computed_order,
    ] {
        source.extend_from_slice(digest.as_array());
    }
    for candidate in request.candidates.iter().take(rows) {
        let name = candidate.candidate_id.as_str().as_bytes();
        assert!(
            (1..=128).contains(&name.len()),
            "typed StableId escaped its bound"
        );
        source.extend_from_slice(&(name.len() as u64).to_le_bytes());
        source.extend_from_slice(name);
        source.resize(source.len() + 128 - name.len(), 0);
        source.extend_from_slice(candidate.support_digest.as_array());
    }
    source
}

pub(super) fn decode(count: usize, words: [u64; 3]) -> Result<(), CalibratedError> {
    assert_eq!(
        (words[0], words[1]),
        (1, count as u64),
        "HIA intuition admission reply framing differs"
    );
    let in_range = (1..=MAX_CANDIDATES).contains(&count);
    assert_eq!(
        words[2] != 1,
        in_range,
        "HIA intuition admission count status differs"
    );
    Err(match words[2] {
        0 => return Ok(()),
        1 => CalibratedError::CandidateCountOutOfRange,
        2 => CalibratedError::CandidateSetMismatch,
        3 => CalibratedError::CandidateOrderDigestMismatch,
        4 => CalibratedError::CandidateCountMismatch,
        5 => CalibratedError::ArtifactPolicyMismatch,
        6 => CalibratedError::ArtifactObjectiveMismatch,
        7 => CalibratedError::ArtifactGenerationMismatch,
        8 => CalibratedError::ArtifactWindowInvalid,
        9 => CalibratedError::ArtifactExpired,
        10 => CalibratedError::CalibrationQualityInsufficient,
        11 => CalibratedError::OodQualityInsufficient,
        code @ 256..=271 => CalibratedError::EmptyDigest(
            [
                "objective",
                "objective class",
                "state",
                "policy",
                "completeness receipt",
                "generator",
                "grammar",
                "hard filter",
                "truncation",
                "candidate set",
                "candidate order",
                "calibration artifact",
                "calibration subgroup audit",
                "ood artifact",
                "ood detector",
                "ood support",
            ][(code - 256) as usize],
        ),
        code @ 513..=639 if code - 512 < count as u64 => {
            CalibratedError::NonCanonicalCandidateOrder
        }
        code @ 768..=895 if code - 768 < count as u64 => {
            CalibratedError::EmptyDigest("candidate support")
        }
        code => panic!("HIA intuition admission returned an invalid status: {code}"),
    })
}
