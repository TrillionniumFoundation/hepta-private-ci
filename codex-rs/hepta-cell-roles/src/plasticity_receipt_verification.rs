//! Read-only verification of a supplied plasticity qualification receipt.
//!
//! This checks the retained receipt encoding, successor generation and denied
//! authority. It does not produce qualification evidence, authenticate the
//! external evaluator, publish artifacts or install a candidate.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::PlasticityCandidateQualificationReceiptV1;

/// Errors returned by receipt verification alone. This is not the broader
/// proposal qualification producer's error API.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PlasticityCandidateQualificationVerificationErrorV1 {
    QualificationDigestMismatch,
    GenerationMismatch,
    AuthorityGranted,
}

impl fmt::Display for PlasticityCandidateQualificationVerificationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for PlasticityCandidateQualificationVerificationErrorV1 {}

pub fn verify_plasticity_candidate_qualification_v1(
    receipt: &PlasticityCandidateQualificationReceiptV1,
) -> Result<(), PlasticityCandidateQualificationVerificationErrorV1> {
    if receipt.schema != "hepta.cell-role.plasticity-candidate-qualification.v1"
        || receipt.qualification_digest.is_zero()
        || receipt.qualification_digest != digest_qualification(receipt)
    {
        return Err(
            PlasticityCandidateQualificationVerificationErrorV1::QualificationDigestMismatch,
        );
    }
    if receipt.candidate_snapshot_digest == receipt.selected_snapshot_digest
        || receipt.rollback_predecessor_digest != receipt.selected_snapshot_digest
        || receipt
            .baseline_generation
            .next()
            .map_err(|_| PlasticityCandidateQualificationVerificationErrorV1::GenerationMismatch)?
            != receipt.candidate_generation
    {
        return Err(PlasticityCandidateQualificationVerificationErrorV1::GenerationMismatch);
    }
    if receipt.authority.grants_any() {
        return Err(PlasticityCandidateQualificationVerificationErrorV1::AuthorityGranted);
    }
    Ok(())
}

fn digest_qualification(value: &PlasticityCandidateQualificationReceiptV1) -> Digest32 {
    let mut bytes = b"hepta.cell-role.plasticity-candidate-qualification.v1".to_vec();
    bytes.extend_from_slice(value.schema.as_bytes());
    push_id(&mut bytes, &value.candidate_id);
    push_id(&mut bytes, &value.cell_id);
    bytes.extend_from_slice(&value.baseline_generation.get().to_be_bytes());
    bytes.extend_from_slice(&value.candidate_generation.get().to_be_bytes());
    for digest in [
        value.selected_snapshot_digest,
        value.candidate_snapshot_digest,
        value.candidate_artifact_receipt_digest,
        value.trust_region_digest,
        value.rollback_predecessor_digest,
        value.no_change_baseline_digest,
        value.retention_receipt_digest,
        value.forgetting_receipt_digest,
        value.rollback_receipt_digest,
        value.resource_receipt_digest,
        value.future_window_digest,
        value.metric_profile_digest,
        value.metric_receipt_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    push_id(&mut bytes, &value.proposer_id);
    push_id(&mut bytes, &value.evaluator_id);
    bytes.push(value.authority.flags().wire_mask());
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}
