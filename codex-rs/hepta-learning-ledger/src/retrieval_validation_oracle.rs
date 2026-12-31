//! Original retrieval validator retained verbatim for typed comparison only.

use std::collections::BTreeSet;

use crate::LedgerError;
use crate::RetrievalAssignmentFact;

const MAX_RETRIEVAL_CANDIDATES: usize = 512;
const MAX_RETRIEVAL_SELECTED: usize = 16;

struct Original;

impl Original {
    fn validate_retrieval_assignment(
        &self,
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
}

pub(super) fn evaluate(assignment: &RetrievalAssignmentFact) -> Result<(), LedgerError> {
    Original.validate_retrieval_assignment(assignment)
}
