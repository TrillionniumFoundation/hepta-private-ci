//! Bounded transport for the original calibrated selector.
//!
//! The caller has already validated canonical candidate IDs, built the stable
//! eligible subsequence, and validated CounterBased assignments. HIA compares
//! scores and traverses cumulative mass at exactly the original select site.
use super::AbstentionReasonV1;
use super::AssignmentModeV1;
use super::CalibratedActionCandidateV1;
use super::CalibratedDecisionRequestV1;
use super::CalibratedDispositionV1;
use super::CalibratedError;
use crate::MAX_CANDIDATES;

const HEADER_BYTES: usize = 64;
const CANDIDATE_BYTES: usize = 32;
const REPLY_OVERHEAD: usize = 80;

#[cfg(feature = "hia-oracle-components")]
pub(super) fn select(
    request: &CalibratedDecisionRequestV1,
    eligible: &[&CalibratedActionCandidateV1],
) -> Result<CalibratedDispositionV1, CalibratedError> {
    let source = encode(request, eligible);
    let mut reply = vec![0xa5; source.len() + REPLY_OVERHEAD];
    let written = codex_utils_hia_native::intuition_selection(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA intuition selection ABI failed: {error}"));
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
    let (mode, draw) = match &request.assignment {
        AssignmentModeV1::Deterministic => (0, 0),
        AssignmentModeV1::CounterBased { draw, .. } => (1, draw.raw()),
    };
    put(&mut source, 1, mode);
    put(&mut source, 2, request.candidates.len() as u64);
    put(&mut source, 3, draw);
    put(&mut source, 4, eligible.len() as u64);
    let mut eligible = eligible.iter().copied().peekable();
    for (index, candidate) in request.candidates.iter().enumerate() {
        let included = eligible
            .peek()
            .is_some_and(|next| std::ptr::eq(*next, candidate));
        if included {
            eligible.next();
        }
        let row = HEADER_BYTES / 8 + index * CANDIDATE_BYTES / 8;
        put(
            &mut source,
            row,
            u64::from_le_bytes(candidate.utility.raw().to_le_bytes()),
        );
        put(&mut source, row + 1, candidate.calibrated_confidence.raw());
        put(&mut source, row + 2, candidate.assignment_probability.raw());
        put(&mut source, row + 3, u64::from(included));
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
            .unwrap_or_else(|error| panic!("fixed HIA intuition word: {error:?}")),
    )
}

fn decode(
    request: &CalibratedDecisionRequestV1,
    source: &[u8],
    written: u32,
    reply: &[u8],
) -> Result<CalibratedDispositionV1, CalibratedError> {
    assert!(
        reply.len() == source.len() + REPLY_OVERHEAD
            && written as usize == reply.len()
            && word(reply, 0) == 1
            && word(reply, 1) == word(source, 1)
            && word(reply, 3) == request.candidates.len() as u64
            && word(reply, 5) == source.len() as u64
            && reply[48..64] == [0; 16]
            && reply[64..64 + source.len()] == *source
            && reply[64 + source.len()..] == [0; 16],
        "HIA intuition selection reply framing differs"
    );
    let mode = word(source, 1);
    let index = word(reply, 4);
    match word(reply, 2) {
        0 => {
            let index = usize::try_from(index)
                .unwrap_or_else(|error| panic!("HIA selected index fits usize: {error:?}"));
            assert!(
                index < request.candidates.len(),
                "HIA selected index is out of range"
            );
            assert_eq!(
                word(source, HEADER_BYTES / 8 + index * CANDIDATE_BYTES / 8 + 3),
                1,
                "HIA selected an ineligible candidate"
            );
            Ok(CalibratedDispositionV1::Selected(
                request.candidates[index].candidate_id.clone(),
            ))
        }
        1 => {
            assert!(
                mode == 1 && index == u64::MAX,
                "HIA randomized abstention tag differs"
            );
            Ok(CalibratedDispositionV1::Abstained(
                AbstentionReasonV1::RandomizedAbstain,
            ))
        }
        2 => {
            assert!(
                mode == 0 && index == u64::MAX && word(source, 4) == 0,
                "HIA empty selection tag differs"
            );
            Err(CalibratedError::Arithmetic)
        }
        status => panic!("unexpected HIA intuition selection status: {status}"),
    }
}

#[cfg(test)]
#[path = "calibrated_selection_tests.rs"]
mod tests;
