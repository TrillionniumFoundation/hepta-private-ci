//! Bounded transport for the original calibrated output distribution.
//!
//! HIA decides probability values at the existing output_distribution callsite.
//! Rust transports complete original IDs and admits the complete bounded reply.
use super::AbstentionReasonV1;
use super::AssignmentModeV1;
use super::CalibratedCandidatePropensityV1;
use super::CalibratedDecisionRequestV1;
use super::CalibratedDispositionV1;
#[cfg(feature = "hia-oracle-components")]
use super::CalibratedError;
use super::SlowPathReasonV1;
use crate::MAX_CANDIDATES;
use codex_hepta_types::ProbabilityQ32;

const HEADER_BYTES: usize = 192;
const CANDIDATE_BYTES: usize = 144;
const REPLY_HEADER_BYTES: usize = 64;
const REPLY_OVERHEAD: usize = 80;

#[cfg(feature = "hia-oracle-components")]
pub(super) fn output_distribution(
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
    let source = encode(request, disposition);
    let mut reply = vec![0xa5; source.len() + request.candidates.len() * 8 + REPLY_OVERHEAD];
    let written = codex_utils_hia_native::intuition_distribution(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA intuition distribution ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    Ok(decode(request, &source, written, &reply))
}

fn encode(request: &CalibratedDecisionRequestV1, disposition: &CalibratedDispositionV1) -> Vec<u8> {
    assert!((1..=MAX_CANDIDATES).contains(&request.candidates.len()));
    let mut source = vec![0; HEADER_BYTES + CANDIDATE_BYTES * request.candidates.len()];
    put(&mut source, /* index */ 0, /* value */ 1);
    put(
        &mut source,
        /* index */ 2,
        request.candidates.len() as u64,
    );
    if let AssignmentModeV1::CounterBased {
        abstain_probability,
        ..
    } = &request.assignment
    {
        put(&mut source, /* index */ 1, /* value */ 1);
        put(&mut source, /* index */ 5, abstain_probability.raw());
    }
    let (tag, reason) = match disposition {
        CalibratedDispositionV1::Selected(id) => {
            let id = id.as_str().as_bytes();
            put(&mut source, /* index */ 6, id.len() as u64);
            source[64..64 + id.len()].copy_from_slice(id);
            (0, 0)
        }
        CalibratedDispositionV1::SlowPath(reason) => (
            1,
            match reason {
                SlowPathReasonV1::HighRisk => 0,
                SlowPathReasonV1::OutOfDistribution => 1,
                SlowPathReasonV1::LowConfidence => 2,
                SlowPathReasonV1::Unsupported => 3,
            },
        ),
        CalibratedDispositionV1::Abstained(reason) => (
            2,
            match reason {
                AbstentionReasonV1::NoLegalCandidate => 0,
                AbstentionReasonV1::RandomizedAbstain => 1,
            },
        ),
    };
    put(&mut source, /* index */ 3, tag);
    put(&mut source, /* index */ 4, reason);
    for (index, candidate) in request.candidates.iter().enumerate() {
        let offset = HEADER_BYTES + CANDIDATE_BYTES * index;
        let id = candidate.candidate_id.as_str().as_bytes();
        put(&mut source, offset / 8, id.len() as u64);
        put(
            &mut source,
            offset / 8 + 1,
            candidate.assignment_probability.raw(),
        );
        source[offset + 16..offset + 16 + id.len()].copy_from_slice(id);
    }
    source
}

fn put(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

fn word(bytes: &[u8], index: usize) -> u64 {
    u64::from_le_bytes(
        bytes[index * 8..index * 8 + 8]
            .try_into()
            .unwrap_or_else(|error| panic!("fixed HIA intuition distribution word: {error:?}")),
    )
}

fn probability(value: u64) -> ProbabilityQ32 {
    ProbabilityQ32::from_raw(value)
        .unwrap_or_else(|error| panic!("HIA distribution probability is out of range: {error:?}"))
}

fn decode(
    request: &CalibratedDecisionRequestV1,
    source: &[u8],
    written: u32,
    reply: &[u8],
) -> (
    Vec<CalibratedCandidatePropensityV1>,
    ProbabilityQ32,
    ProbabilityQ32,
) {
    let count = request.candidates.len();
    let expected = source.len() + count * 8 + REPLY_OVERHEAD;
    let probabilities_at = REPLY_HEADER_BYTES + source.len();
    assert!(
        reply.len() == expected
            && written as usize == expected
            && word(reply, /* index */ 0) == 1
            && word(reply, /* index */ 1) == word(source, /* index */ 1)
            && word(reply, /* index */ 2) == word(source, /* index */ 3)
            && word(reply, /* index */ 3) == count as u64
            && word(reply, /* index */ 6) == source.len() as u64
            && word(reply, /* index */ 7) == (count * 8) as u64
            && reply[REPLY_HEADER_BYTES..probabilities_at] == *source
            && reply[probabilities_at + count * 8..] == [0; 16],
        "HIA intuition distribution reply framing differs"
    );
    let abstain = probability(word(reply, /* index */ 4));
    let slow = probability(word(reply, /* index */ 5));
    assert!(
        slow == ProbabilityQ32::ZERO || slow == ProbabilityQ32::ONE,
        "HIA distribution slow-path probability is noncanonical"
    );
    let propensities = request
        .candidates
        .iter()
        .enumerate()
        .map(|(index, candidate)| CalibratedCandidatePropensityV1 {
            candidate_id: candidate.candidate_id.clone(),
            probability: probability(word(reply, probabilities_at / 8 + index)),
        })
        .collect();
    (propensities, abstain, slow)
}

#[cfg(test)]
#[path = "calibrated_distribution_tests.rs"]
mod tests;
