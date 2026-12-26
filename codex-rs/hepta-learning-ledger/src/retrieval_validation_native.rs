//! Borrowed transport for the original retrieval assignment validation decision.

use crate::LedgerError;
use crate::RetrievalAssignmentFact;

pub(crate) fn validate(assignment: &RetrievalAssignmentFact) -> Result<(), LedgerError> {
    let mut source = Vec::new();
    for count in [
        assignment.enumerated_candidate_digests.len(),
        assignment.legal_candidate_indices.len(),
        assignment.selected_candidate_indices.len(),
        assignment.delivered_candidate_indices.len(),
    ] {
        source.extend_from_slice(
            &u64::try_from(count)
                .map_err(|_| LedgerError::InternalInvariant)?
                .to_le_bytes(),
        );
    }
    for value in [
        assignment.assignment_propensity.raw(),
        assignment.delivery_propensity.raw(),
        u64::from(assignment.context_exposed),
        u64::from(assignment.published_context_digest.is_some()),
    ] {
        source.extend_from_slice(&value.to_le_bytes());
    }
    for index in assignment
        .legal_candidate_indices
        .iter()
        .chain(assignment.selected_candidate_indices.iter())
        .chain(assignment.delivered_candidate_indices.iter())
    {
        source.extend_from_slice(&u64::from(*index).to_le_bytes());
    }
    let mut control = [0_u8; 32];
    control[..8].copy_from_slice(&1_u64.to_le_bytes());
    let before = control;
    let mut output = [0_u8; 8];
    #[cfg(test)]
    crate::validation_native_test_support::check_transport()
        .map_err(|_| LedgerError::InternalInvariant)?;
    let written =
        codex_utils_hia_native::learning_ledger_retrieval(&source, &mut output, &mut control)
            .map_err(|_| LedgerError::InternalInvariant)?;
    if written != 8 || control != before {
        return Err(LedgerError::InternalInvariant);
    }
    match u64::from_le_bytes(output) {
        0 => Ok(()),
        1 => Err(LedgerError::RetrievalCandidateLimitExceeded),
        2 => Err(LedgerError::ZeroSelectedPropensity),
        3 => Err(LedgerError::ZeroDeliveryPropensity),
        4 => Err(LedgerError::RetrievalIndexOutOfRange),
        5 => Err(LedgerError::RetrievalSelectionOutsideLegal),
        6 => Err(LedgerError::RetrievalDeliveryOutsideSelection),
        7 => Err(LedgerError::RetrievalExposureStateMismatch),
        _ => Err(LedgerError::InternalInvariant),
    }
}
