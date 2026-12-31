//! Bounded transport for the original calibrated request admission.
//!
//! Candidate rows retain their original Vec order. Request hashing, ordering,
//! and all domain decisions remain in HIA at the original validator callsite.
use super::CalibratedDecisionRequestV1;
use super::CalibratedError;
use crate::MAX_CANDIDATES;

const HEADER_BYTES: usize = 768;
const CANDIDATE_BYTES: usize = 216;
const REPLY_HEADER_BYTES: usize = 64;
const REPLY_OVERHEAD: usize = 80;
#[cfg(feature = "hia-oracle-components")]
const WORKSPACE_BYTES: usize = 26_048;
const DIGEST_LABELS: [&str; 17] = [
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
    "candidate support",
];

#[cfg(feature = "hia-oracle-components")]
pub(super) fn validate_request(
    request: &CalibratedDecisionRequestV1,
) -> Result<(), CalibratedError> {
    let source = encode(request);
    let mut reply = vec![0xa5; source.len() + REPLY_OVERHEAD];
    let mut workspace = vec![0x6d; WORKSPACE_BYTES];
    let written =
        codex_utils_hia_native::intuition_request_admission(&source, &mut reply, &mut workspace)
            .unwrap_or_else(|error| panic!("HIA intuition request ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(&source, written, &reply)
}

fn encode(request: &CalibratedDecisionRequestV1) -> Vec<u8> {
    let count = request.candidates.len();
    // This only selects the bounded representation. The native validator makes
    // the count decision even when the real Vec contains zero or too many rows.
    let encoded_count = if (1..=MAX_CANDIDATES).contains(&count) {
        count
    } else {
        0
    };
    let mut source = vec![0; HEADER_BYTES + CANDIDATE_BYTES * encoded_count];
    for (index, value) in [
        1,
        count as u64,
        u64::from(request.completeness.candidate_count),
        request.policy_generation,
        request.sequence,
        u64::from(request.maximum_ece_ppm),
        u64::from(request.maximum_ood_false_acceptance_ppm),
        request.calibration.generation,
        request.calibration.valid_from_sequence,
        request.calibration.expires_after_sequence,
        u64::from(request.calibration.measured_ece_ppm),
        request.ood.generation,
        request.ood.valid_from_sequence,
        request.ood.expires_after_sequence,
        u64::from(request.ood.measured_false_acceptance_ppm),
        0,
    ]
    .into_iter()
    .enumerate()
    {
        put(&mut source, index * 8, value);
    }
    for (index, digest) in [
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
    ]
    .into_iter()
    .enumerate()
    {
        let offset = 128 + index * 32;
        source[offset..offset + 32].copy_from_slice(digest.as_array());
    }
    for (index, candidate) in request.candidates.iter().take(encoded_count).enumerate() {
        let offset = HEADER_BYTES + CANDIDATE_BYTES * index;
        let id = candidate.candidate_id.as_str().as_bytes();
        for (word, value) in [
            id.len() as u64,
            u64::from(candidate.legal),
            u64::from(candidate.hard_veto),
            candidate.utility.raw() as u64,
            candidate.calibrated_confidence.raw(),
            candidate.ood_score.raw(),
            candidate.assignment_probability.raw(),
        ]
        .into_iter()
        .enumerate()
        {
            put(&mut source, offset + word * 8, value);
        }
        source[offset + 56..offset + 88].copy_from_slice(candidate.support_digest.as_array());
        source[offset + 88..offset + 88 + id.len()].copy_from_slice(id);
    }
    source
}

fn put(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(
        bytes[index * 8..index * 8 + 8]
            .try_into()
            .unwrap_or_else(|_| panic!("fixed HIA intuition request word")),
    )
}

fn decode(source: &[u8], written: u32, reply: &[u8]) -> Result<(), CalibratedError> {
    assert!(
        reply.len() == source.len() + REPLY_OVERHEAD
            && written as usize == reply.len()
            && word(reply, 0) == 1
            && word(reply, 1) == word(source, 1)
            && word(reply, 4) == source.len() as u64
            && reply[40..64] == [0; 24]
            && reply[REPLY_HEADER_BYTES..REPLY_HEADER_BYTES + source.len()] == *source
            && reply[REPLY_HEADER_BYTES + source.len()..] == [0; 16],
        "HIA intuition request reply framing differs"
    );
    let status = word(reply, 2);
    let detail = word(reply, 3);
    if status == 2 {
        let index =
            usize::try_from(detail).unwrap_or_else(|_| panic!("HIA request digest label index"));
        let label = *DIGEST_LABELS
            .get(index)
            .unwrap_or_else(|| panic!("HIA request digest label is out of range"));
        return Err(CalibratedError::EmptyDigest(label));
    }
    assert_eq!(
        detail,
        u64::MAX,
        "HIA request status must not name a digest label"
    );
    match status {
        0 => Ok(()),
        1 => Err(CalibratedError::CandidateCountOutOfRange),
        3 => Err(CalibratedError::CandidateSetMismatch),
        4 => Err(CalibratedError::CandidateOrderDigestMismatch),
        5 => Err(CalibratedError::CandidateCountMismatch),
        6 => Err(CalibratedError::ArtifactPolicyMismatch),
        7 => Err(CalibratedError::ArtifactObjectiveMismatch),
        8 => Err(CalibratedError::ArtifactGenerationMismatch),
        9 => Err(CalibratedError::ArtifactWindowInvalid),
        10 => Err(CalibratedError::ArtifactExpired),
        11 => Err(CalibratedError::CalibrationQualityInsufficient),
        12 => Err(CalibratedError::OodQualityInsufficient),
        13 => Err(CalibratedError::NonCanonicalCandidateOrder),
        _ => panic!("HIA intuition request returned an unknown status"),
    }
}

#[cfg(test)]
#[path = "calibrated_request_admission_tests.rs"]
mod tests;
