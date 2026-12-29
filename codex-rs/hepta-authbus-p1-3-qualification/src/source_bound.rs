//! Bind the real qualification receipt to caller-declared source metadata.
//!
//! This module does not inspect a checkout, lockfile or compiler target. Its
//! context is supplied by the caller and is not independently verified here.
//! Neither the context nor the resulting receipt grants authority.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::Error;
use crate::QualificationReceipt;
use crate::case_code;
use crate::push_bytes;
use crate::push_id;
use crate::qualify;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QualificationContext {
    pub candidate_source_digest: Digest32,
    pub merge_base_digest: Digest32,
    pub cargo_lock_digest: Digest32,
    /// A bounded caller-supplied label, not a checked rustc target identity.
    pub target_triple: StableId,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SourceBoundQualificationReceipt {
    pub context: QualificationContext,
    pub receipt: QualificationReceipt,
    pub qualification_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum SourceBoundQualificationError {
    InvalidContext,
    Qualification(Error),
    InvalidReceipt,
}

impl fmt::Display for SourceBoundQualificationError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for SourceBoundQualificationError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Qualification(error) => Some(error),
            Self::InvalidContext | Self::InvalidReceipt => None,
        }
    }
}

/// Execute the current real qualification, then bind its complete receipt and
/// the declared context using a distinct, length-delimited encoding.
///
/// The three source digests must be nonzero. The target retains the existing
/// StableId constraints; this function does not validate a platform toolchain.
pub fn qualify_with_context(
    context: QualificationContext,
) -> Result<SourceBoundQualificationReceipt, SourceBoundQualificationError> {
    if context.candidate_source_digest.is_zero()
        || context.merge_base_digest.is_zero()
        || context.cargo_lock_digest.is_zero()
    {
        return Err(SourceBoundQualificationError::InvalidContext);
    }

    let receipt = qualify().map_err(SourceBoundQualificationError::Qualification)?;
    if receipt.authority != AuthorityPosture::DENY_ALL {
        return Err(SourceBoundQualificationError::InvalidReceipt);
    }
    let case_count = u32::try_from(receipt.cases.len())
        .map_err(|_| SourceBoundQualificationError::InvalidReceipt)?;
    let mut bytes = b"hepta.authbus.source-bound-qualification.v1\0".to_vec();
    bytes.extend_from_slice(context.candidate_source_digest.as_array());
    bytes.extend_from_slice(context.merge_base_digest.as_array());
    bytes.extend_from_slice(context.cargo_lock_digest.as_array());
    push_id(&mut bytes, &context.target_triple);
    bytes.extend_from_slice(receipt.positive_envelope_digest.as_array());
    bytes.extend_from_slice(receipt.qualification_digest.as_array());
    bytes.extend_from_slice(&case_count.to_be_bytes());
    for evidence in &receipt.cases {
        bytes.push(case_code(evidence.case));
        push_id(&mut bytes, &evidence.case_id);
        push_bytes(&mut bytes, evidence.observed_error.as_bytes());
        bytes.extend_from_slice(evidence.evidence_digest.as_array());
    }
    // DENY_ALL is the only accepted authority value in this encoding.
    bytes.push(/*value*/ 0);
    Ok(SourceBoundQualificationReceipt {
        context,
        receipt,
        qualification_digest: Digest32::of_bytes(&bytes),
    })
}

#[cfg(test)]
#[path = "source_bound_tests.rs"]
mod tests;
