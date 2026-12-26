//! Typed boundary for the pure ledger predicates. The ledger remains the sole
//! state owner; normalization, authority, lineage, CAS and durable append stay
//! in their existing order. A failed native call never invokes a Rust fallback.

use codex_utils_hia_native::NativeAbiError;

use crate::AuthenticatedOutcomeRecordV2;
use crate::CreditAllocationBatchRecordV2;
use crate::LedgerError;
#[cfg(test)]
use crate::RetrievalAssignmentFact;

#[derive(Clone, Copy)]
enum Domain {
    Outcome,
    #[cfg(test)]
    Retrieval,
    Credit,
}

pub(crate) fn outcome_state(value: &AuthenticatedOutcomeRecordV2) -> Result<(), LedgerError> {
    let mut source = Vec::with_capacity(96);
    for word in [
        1,
        0,
        value.observer_authority_epoch,
        u64::from(value.terminality.tag()),
        u64::from(value.observed_at.is_some()),
        u64::from(value.value.is_some()),
        u64::from(value.finalized_at.is_some()),
        u64::from(value.censoring_reason.is_some()),
        u64::from(value.correction_predecessor.is_some()),
        value.observed_at.unwrap_or_default(),
        value.finalized_at.unwrap_or_default(),
        value.latest_observable_at,
    ] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    execute(Domain::Outcome, &source)
}

// Retained original ABI oracle; production retrieval stays with its 97 owner.
#[cfg(test)]
pub(crate) fn retrieval_assignment(value: &RetrievalAssignmentFact) -> Result<(), LedgerError> {
    let sets = [
        &value.legal_candidate_indices,
        &value.selected_candidate_indices,
        &value.delivered_candidate_indices,
    ];
    // normalize_event already rejects duplicate/out-of-range indices in the
    // at-most-512 candidate set. Bound the transport independently as well.
    if sets.iter().any(|indices| indices.len() > 512) {
        return Err(LedgerError::NativeBoundary);
    }
    let count = sets.iter().map(|indices| indices.len()).sum::<usize>();
    let mut source = Vec::with_capacity(80 + 8 * count);
    for word in [
        1,
        1,
        u64::try_from(value.enumerated_candidate_digests.len())
            .map_err(|_| LedgerError::NativeBoundary)?,
        value.legal_candidate_indices.len() as u64,
        value.selected_candidate_indices.len() as u64,
        value.delivered_candidate_indices.len() as u64,
        value.assignment_propensity.raw(),
        value.delivery_propensity.raw(),
        u64::from(value.context_exposed),
        u64::from(value.published_context_digest.is_some()),
    ] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for indices in sets {
        for index in indices {
            source.extend_from_slice(&u64::from(*index).to_le_bytes());
        }
    }
    execute(Domain::Retrieval, &source)
}

pub(crate) fn credit_conservation(
    value: &CreditAllocationBatchRecordV2,
) -> Result<(), LedgerError> {
    // The owner has already checked non-empty, the 256-row limit, uniqueness
    // and independent authority. The kernel sums signed i64 values as i128.
    if value.allocations.len() > 256 {
        return Err(LedgerError::NativeBoundary);
    }
    let mut source = Vec::with_capacity(48 + 8 * value.allocations.len());
    for word in [1, 2, value.allocations.len() as u64] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    source.extend_from_slice(&value.conservation_residual.raw().to_le_bytes());
    source.extend_from_slice(&value.terminal_outcome.raw().to_le_bytes());
    source.extend_from_slice(&0_u64.to_le_bytes());
    for allocation in &value.allocations {
        source.extend_from_slice(&allocation.credit.raw().to_le_bytes());
    }
    execute(Domain::Credit, &source)
}

fn execute(domain: Domain, source: &[u8]) -> Result<(), LedgerError> {
    #[cfg(test)]
    crate::validation_native_test_support::check_transport()?;
    execute_with(domain, source, codex_utils_hia_native::ledger_validation)
}

fn execute_with(
    domain: Domain,
    source: &[u8],
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(), LedgerError> {
    let mut output = [0xA5_u8; 16];
    let mut workspace = [];
    let written =
        invoke(source, &mut output, &mut workspace).map_err(|_| LedgerError::NativeBoundary)?;
    if written != 16 || output[..8] != 1_u64.to_le_bytes() {
        return Err(LedgerError::NativeBoundary);
    }
    let status = u64::from_le_bytes(
        output[8..]
            .try_into()
            .map_err(|_| LedgerError::NativeBoundary)?,
    );
    // A valid error in another operation is still an invalid reply here.
    match (domain, status) {
        (_, 0) => Ok(()),
        (Domain::Outcome, 1) => Err(LedgerError::InvalidAuthorityEpoch),
        (Domain::Outcome, 2) => Err(LedgerError::OutcomeStateMismatch),
        #[cfg(test)]
        (Domain::Retrieval, 3) => Err(LedgerError::RetrievalCandidateLimitExceeded),
        #[cfg(test)]
        (Domain::Retrieval, 4) => Err(LedgerError::ZeroSelectedPropensity),
        #[cfg(test)]
        (Domain::Retrieval, 5) => Err(LedgerError::ZeroDeliveryPropensity),
        #[cfg(test)]
        (Domain::Retrieval, 6) => Err(LedgerError::RetrievalIndexOutOfRange),
        #[cfg(test)]
        (Domain::Retrieval, 7) => Err(LedgerError::RetrievalSelectionOutsideLegal),
        #[cfg(test)]
        (Domain::Retrieval, 8) => Err(LedgerError::RetrievalDeliveryOutsideSelection),
        #[cfg(test)]
        (Domain::Retrieval, 9) => Err(LedgerError::RetrievalExposureStateMismatch),
        (Domain::Credit, 10) => Err(LedgerError::CreditConservation),
        _ => Err(LedgerError::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "validation_native_tests.rs"]
mod tests;
