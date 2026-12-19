//! Frozen Rust predicate bodies from a2d84a2d4cb3a6fdff163596deeb2b73ac7a8ea9.
//! Test-only oracle: no production fallback or native dispatch is defined here.

use std::collections::BTreeSet;

use crate::AuthenticatedOutcomeRecordV2;
use crate::AuthenticatedOutcomeTerminality;
use crate::CreditAllocationBatchRecordV2;
use crate::LedgerError;
use crate::RetrievalAssignmentFact;

const MAX_RETRIEVAL_CANDIDATES: usize = 512;
const MAX_RETRIEVAL_SELECTED: usize = 16;

pub(super) fn outcome_state(outcome: &AuthenticatedOutcomeRecordV2) -> Result<(), LedgerError> {
    if outcome.observer_authority_epoch == 0 {
        return Err(LedgerError::InvalidAuthorityEpoch);
    }
    match outcome.terminality {
        AuthenticatedOutcomeTerminality::Pending => {
            if outcome.observed_at.is_some()
                || outcome.value.is_some()
                || outcome.finalized_at.is_some()
                || outcome.censoring_reason.is_some()
                || outcome.correction_predecessor.is_some()
            {
                return Err(LedgerError::OutcomeStateMismatch);
            }
        }
        AuthenticatedOutcomeTerminality::Censored => {
            let Some(finalized_at) = outcome.finalized_at else {
                return Err(LedgerError::OutcomeStateMismatch);
            };
            if outcome.observed_at.is_some()
                || outcome.value.is_some()
                || outcome.censoring_reason.is_none()
                || finalized_at < outcome.latest_observable_at
            {
                return Err(LedgerError::OutcomeStateMismatch);
            }
        }
        AuthenticatedOutcomeTerminality::Terminal => {
            let (Some(observed_at), Some(_), Some(finalized_at)) =
                (outcome.observed_at, outcome.value, outcome.finalized_at)
            else {
                return Err(LedgerError::OutcomeStateMismatch);
            };
            if outcome.censoring_reason.is_some()
                || observed_at > outcome.latest_observable_at
                || finalized_at < observed_at
            {
                return Err(LedgerError::OutcomeStateMismatch);
            }
        }
    }
    Ok(())
}

pub(super) fn retrieval_assignment(
    assignment: &RetrievalAssignmentFact,
) -> Result<(), LedgerError> {
    if assignment.enumerated_candidate_digests.len() > MAX_RETRIEVAL_CANDIDATES
        || assignment.selected_candidate_indices.len() > MAX_RETRIEVAL_SELECTED
        || assignment.delivered_candidate_indices.len() > MAX_RETRIEVAL_SELECTED
    {
        return Err(LedgerError::RetrievalCandidateLimitExceeded);
    }
    if assignment.assignment_propensity.raw() == 0 {
        return Err(LedgerError::ZeroSelectedPropensity);
    }
    if assignment.delivery_propensity.raw() == 0 {
        return Err(LedgerError::ZeroDeliveryPropensity);
    }
    let candidate_count = assignment.enumerated_candidate_digests.len();
    for index in assignment
        .legal_candidate_indices
        .iter()
        .chain(assignment.selected_candidate_indices.iter())
        .chain(assignment.delivered_candidate_indices.iter())
    {
        if usize::try_from(*index).unwrap_or(usize::MAX) >= candidate_count {
            return Err(LedgerError::RetrievalIndexOutOfRange);
        }
    }
    let legal = assignment
        .legal_candidate_indices
        .iter()
        .copied()
        .collect::<BTreeSet<_>>();
    if assignment
        .selected_candidate_indices
        .iter()
        .any(|index| !legal.contains(index))
    {
        return Err(LedgerError::RetrievalSelectionOutsideLegal);
    }
    let selected = assignment
        .selected_candidate_indices
        .iter()
        .copied()
        .collect::<BTreeSet<_>>();
    if assignment
        .delivered_candidate_indices
        .iter()
        .any(|index| !selected.contains(index))
    {
        return Err(LedgerError::RetrievalDeliveryOutsideSelection);
    }
    if assignment.context_exposed == assignment.delivered_candidate_indices.is_empty()
        || assignment.context_exposed != assignment.published_context_digest.is_some()
    {
        return Err(LedgerError::RetrievalExposureStateMismatch);
    }
    Ok(())
}

pub(super) fn credit_conservation(
    batch: &CreditAllocationBatchRecordV2,
) -> Result<(), LedgerError> {
    let allocated = batch
        .allocations
        .iter()
        .try_fold(0_i128, |sum, allocation| {
            sum.checked_add(i128::from(allocation.credit.raw()))
                .ok_or(LedgerError::Arithmetic)
        })?;
    let conserved = allocated
        .checked_add(i128::from(batch.conservation_residual.raw()))
        .ok_or(LedgerError::Arithmetic)?;
    if conserved != i128::from(batch.terminal_outcome.raw()) {
        return Err(LedgerError::CreditConservation);
    }
    Ok(())
}
