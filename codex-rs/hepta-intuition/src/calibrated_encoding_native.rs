//! HIA canonical encodings on the real calibrated/production decision paths.
//!
//! Original typed admission, routing, RNG ownership and authority are unchanged.
//! Raw fields use a separate little-endian transport; HIA selects the canonical
//! domains, field order, length prefixes, big-endian scalars and variant bytes.

use codex_hepta_types::Digest32;

use super::CalibratedActionCandidateV1;
use super::CalibratedError;
use super::RiskClass;
use super::validate_candidate_count;

#[path = "calibrated_encoding_receipt.rs"]
mod receipt;
#[path = "calibrated_encoding_request.rs"]
mod request;
#[path = "calibrated_encoding_transport.rs"]
mod transport;

pub(crate) use receipt::production_receipt;
pub(super) use receipt::receipt;
pub(super) use request::request;

use transport::Frame;
use transport::count;

pub(super) fn candidates(
    candidates: &[CalibratedActionCandidateV1],
    include_values: bool,
) -> Result<Digest32, CalibratedError> {
    validate_candidate_count(candidates.len())?;
    let operation = u64::from(!include_values);
    let mut frame = Frame::new(operation, count(candidates.len())?, 0);
    for candidate in candidates {
        frame.identifier(Some(&candidate.candidate_id));
        if include_values {
            frame.words(&[
                u64::from(candidate.legal),
                u64::from(candidate.hard_veto),
                candidate.utility.raw() as u64,
                candidate.calibrated_confidence.raw(),
                candidate.ood_score.raw(),
                candidate.assignment_probability.raw(),
            ]);
            frame.digests(&[candidate.support_digest]);
        }
    }
    Ok(Digest32::of_bytes(&frame.encode()))
}

pub(crate) fn receipt_v2(request: Digest32, historical: Digest32) -> Digest32 {
    let mut frame = Frame::new(6, 0, 0);
    frame.digests(&[request, historical]);
    Digest32::of_bytes(&frame.encode())
}

pub(crate) fn receipt_v3(
    request: Digest32,
    profile: Digest32,
    historical: Digest32,
    forced: bool,
) -> Digest32 {
    let mut frame = Frame::new(7, 0, 0);
    frame.digests(&[request, profile, historical]);
    frame.words(&[u64::from(forced)]);
    Digest32::of_bytes(&frame.encode())
}

const fn risk_tag(risk: RiskClass) -> u64 {
    match risk {
        RiskClass::Low => 1001,
        RiskClass::Elevated => 1002,
        RiskClass::High => 1003,
    }
}

#[cfg(test)]
#[path = "calibrated_encoding_tests.rs"]
mod tests;
