//! Bounded transport for the original calibrated assignment admission.
//!
//! The original caller validates the request and creates the eligible subsequence
//! before this function. HIA checks the full stream and the original-order
//! probability rules at that same callsite; the Rust owner and receipts are unchanged.
use super::AssignmentModeV1;
use super::CalibratedActionCandidateV1;
use super::CalibratedDecisionRequestV1;
use super::CalibratedError;
use crate::MAX_CANDIDATES;

const HEADER_BYTES: usize = 96;
const CANDIDATE_BYTES: usize = 16;
const REPLY_HEADER_BYTES: usize = 64;
const REPLY_OVERHEAD: usize = 80;

#[cfg(feature = "hia-oracle-components")]
pub(super) fn validate_assignment(
    request: &CalibratedDecisionRequestV1,
    eligible: &[&CalibratedActionCandidateV1],
) -> Result<(), CalibratedError> {
    let source = encode(request, eligible);
    let mut reply = vec![0xa5; source.len() + REPLY_OVERHEAD];
    let written = codex_utils_hia_native::intuition_assignment(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA intuition assignment ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(request, &source, written, &reply)
}

fn encode(
    request: &CalibratedDecisionRequestV1,
    eligible: &[&CalibratedActionCandidateV1],
) -> Vec<u8> {
    assert!((1..=MAX_CANDIDATES).contains(&request.candidates.len()));
    let mut source = vec![0; HEADER_BYTES + CANDIDATE_BYTES * request.candidates.len()];
    put(&mut source, 0, 1);
    put(&mut source, 2, request.candidates.len() as u64);
    put(&mut source, 5, eligible.len() as u64);
    if let AssignmentModeV1::CounterBased {
        random_stream_digest,
        draw,
        abstain_probability,
    } = &request.assignment
    {
        put(&mut source, 1, 1);
        put(&mut source, 3, draw.raw());
        put(&mut source, 4, abstain_probability.raw());
        source[64..96].copy_from_slice(random_stream_digest.as_array());
    }
    let mut eligible = eligible.iter().copied().peekable();
    for (index, candidate) in request.candidates.iter().enumerate() {
        let included = eligible
            .peek()
            .is_some_and(|next| std::ptr::eq(*next, candidate));
        if included {
            eligible.next();
        }
        let row = HEADER_BYTES / 8 + index * CANDIDATE_BYTES / 8;
        put(&mut source, row, candidate.assignment_probability.raw());
        put(&mut source, row + 1, u64::from(included));
    }
    assert!(
        eligible.next().is_none(),
        "eligible candidates are not the original stable subsequence"
    );
    source
}

fn put(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(
        bytes[index * 8..index * 8 + 8]
            .try_into()
            .unwrap_or_else(|error| panic!("fixed HIA intuition assignment word: {error:?}")),
    )
}

fn decode(
    request: &CalibratedDecisionRequestV1,
    source: &[u8],
    written: u32,
    reply: &[u8],
) -> Result<(), CalibratedError> {
    assert!(
        reply.len() == source.len() + REPLY_OVERHEAD
            && written as usize == reply.len()
            && word(reply, 0) == 1
            && word(reply, 1) == word(source, 1)
            && word(reply, 3) == request.candidates.len() as u64
            && word(reply, 5) == source.len() as u64
            && reply[48..64] == [0; 16]
            && reply[REPLY_HEADER_BYTES..REPLY_HEADER_BYTES + source.len()] == *source
            && reply[REPLY_HEADER_BYTES + source.len()..] == [0; 16],
        "HIA intuition assignment reply framing differs"
    );
    let mode = word(source, 1);
    let status = word(reply, 2);
    let index = word(reply, 4);
    assert!(
        (mode == 0 && status == 0) || (mode == 1 && status <= 4),
        "HIA intuition assignment status is not valid for this mode"
    );
    if status == 3 {
        let index = usize::try_from(index)
            .unwrap_or_else(|error| panic!("HIA assignment index fits usize: {error:?}"));
        assert!(
            index < request.candidates.len(),
            "HIA assignment index is out of range"
        );
        let row = HEADER_BYTES / 8 + index * CANDIDATE_BYTES / 8;
        assert!(
            word(source, row + 1) == 0 && word(source, row) != 0,
            "HIA assignment error does not name an ineligible positive-mass candidate"
        );
        return Err(CalibratedError::ProbabilityForIneligibleCandidate(
            request.candidates[index].candidate_id.to_string(),
        ));
    }
    assert_eq!(
        index,
        u64::MAX,
        "HIA assignment status must not name a candidate"
    );
    match status {
        0 => Ok(()),
        1 => Err(CalibratedError::EmptyDigest("random stream")),
        2 => Err(CalibratedError::RandomDrawOutOfRange),
        4 => Err(CalibratedError::ProbabilityNotNormalized),
        _ => unreachable!("admitted HIA assignment status"),
    }
}

#[cfg(test)]
#[path = "calibrated_assignment_tests.rs"]
mod tests;
