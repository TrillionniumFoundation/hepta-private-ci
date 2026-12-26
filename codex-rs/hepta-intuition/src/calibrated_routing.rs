//! Bounded transport for the existing stable eligibility filter and risk route.
//!
//! Assignment is validated by the caller before the returned route is consumed.
//! The existing selector and distribution retain their separate native boundaries.
use super::*;

const HEADER_BYTES: usize = 64;
const CANDIDATE_BYTES: usize = 32;
const REPLY_HEADER_BYTES: usize = 64;
const TRAILER_BYTES: usize = 16;

pub(super) struct Routing<'a> {
    pub(super) eligible: Vec<&'a CalibratedActionCandidateV1>,
    pub(super) disposition: Option<CalibratedDispositionV1>,
}

#[cfg(feature = "hia-native")]
pub(super) fn classify(
    request: &CalibratedDecisionRequestV1,
    routing: KernelRiskRouting,
) -> Routing<'_> {
    let source = encode(request, routing);
    let size = REPLY_HEADER_BYTES + source.len() + 8 * request.candidates.len() + TRAILER_BYTES;
    let mut reply = vec![0xa5; size];
    let written = codex_utils_hia_native::intuition_routing(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA intuition routing ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(request, &source, written, &reply)
}

fn encode(request: &CalibratedDecisionRequestV1, routing: KernelRiskRouting) -> Vec<u8> {
    let count = request.candidates.len();
    assert!((1..=MAX_CANDIDATES).contains(&count));
    let mut source = vec![0; HEADER_BYTES + CANDIDATE_BYTES * count];
    let risk = match request.risk_class {
        RiskClass::Low => 0,
        RiskClass::Elevated => 1,
        RiskClass::High => 2,
    };
    for (index, value) in [
        1,
        count as u64,
        request.minimum_confidence.raw(),
        request.ood.maximum_in_domain_score.raw(),
        risk,
        u64::from(routing == KernelRiskRouting::ProfileSlowPath),
        0,
        0,
    ]
    .into_iter()
    .enumerate()
    {
        put(&mut source, index, value);
    }
    for (index, candidate) in request.candidates.iter().enumerate() {
        let row = HEADER_BYTES / 8 + index * CANDIDATE_BYTES / 8;
        for (column, value) in [
            u64::from(candidate.legal),
            u64::from(candidate.hard_veto),
            candidate.calibrated_confidence.raw(),
            candidate.ood_score.raw(),
        ]
        .into_iter()
        .enumerate()
        {
            put(&mut source, row + column, value);
        }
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
            .unwrap_or_else(|error| panic!("fixed HIA intuition routing word: {error:?}")),
    )
}

fn decode<'a>(
    request: &'a CalibratedDecisionRequestV1,
    source: &[u8],
    written: u32,
    reply: &[u8],
) -> Routing<'a> {
    let count = request.candidates.len();
    let flags_at = REPLY_HEADER_BYTES + source.len();
    let trailer_at = flags_at + 8 * count;
    assert!(
        reply.len() == trailer_at + TRAILER_BYTES
            && written as usize == reply.len()
            && word(reply, 0) == 1
            && word(reply, 1) == count as u64
            && word(reply, 7) == source.len() as u64
            && reply[REPLY_HEADER_BYTES..flags_at] == *source
            && reply[trailer_at..] == [0; TRAILER_BYTES],
        "HIA intuition routing reply framing differs"
    );
    let eligible_count = word(reply, 3);
    let legal_count = word(reply, 4);
    let ood_count = word(reply, 5);
    let low_confidence_count = word(reply, 6);
    assert!(
        eligible_count <= count as u64
            && legal_count <= count as u64
            && ood_count <= count as u64
            && low_confidence_count <= count as u64
            && legal_count == eligible_count + ood_count + low_confidence_count,
        "HIA intuition routing counts differ"
    );
    let mut eligible = Vec::with_capacity(eligible_count as usize);
    for (index, candidate) in request.candidates.iter().enumerate() {
        match word(reply, flags_at / 8 + index) {
            0 => {}
            1 => eligible.push(candidate),
            _ => panic!("HIA intuition routing returned a non-boolean membership"),
        }
    }
    assert_eq!(eligible.len() as u64, eligible_count);
    let disposition = match word(reply, 2) {
        0 => {
            assert!(!eligible.is_empty(), "HIA selector route has no candidate");
            None
        }
        1 => Some(CalibratedDispositionV1::SlowPath(
            SlowPathReasonV1::HighRisk,
        )),
        2 => Some(CalibratedDispositionV1::Abstained(
            AbstentionReasonV1::NoLegalCandidate,
        )),
        3 => Some(CalibratedDispositionV1::SlowPath(
            SlowPathReasonV1::OutOfDistribution,
        )),
        4 => Some(CalibratedDispositionV1::SlowPath(
            SlowPathReasonV1::LowConfidence,
        )),
        5 => panic!("HIA intuition routing returned an unreachable partition route"),
        code => panic!("HIA intuition routing returned an unknown route: {code}"),
    };
    Routing {
        eligible,
        disposition,
    }
}

#[cfg(test)]
#[path = "calibrated_routing_tests.rs"]
mod tests;
