//! Original `observe_terminal` expressions from fixed 2f52184.

use codex_hepta_types::StableId;

use super::OperationDecision;
use crate::DurableOperationError;
use crate::DurableOperationRecord;
use crate::DurableOperationState;
use crate::DurableOutboxState;
use crate::OutboxStatusV1;
use crate::ReconciliationOutcome;
use crate::ReconciliationReceiptV1;

pub(crate) fn operation(
    operation: &DurableOperationRecord,
    receipt: &ReconciliationReceiptV1,
    operation_id: &StableId,
) -> Result<OperationDecision, DurableOperationError> {
    if operation.state.is_terminal() {
        if operation.terminal_outcome == Some(receipt.outcome)
            && operation.terminal_evidence_digest == Some(receipt.evidence_digest)
            && operation.terminal_observer_id.as_ref() == Some(&receipt.observer_id)
            && operation.terminal_observer_generation == Some(receipt.observer_generation)
        {
            return Ok(OperationDecision::Replay);
        }
        return Err(DurableOperationError::Conflict(operation_id.clone()));
    }
    if !matches!(
        operation.state,
        DurableOperationState::Dispatching
            | DurableOperationState::Dispatched
            | DurableOperationState::Indeterminate
    ) {
        return Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "terminal_observation",
        });
    }
    let state = match receipt.outcome {
        ReconciliationOutcome::Applied => DurableOperationState::Applied,
        ReconciliationOutcome::NotApplied => DurableOperationState::NotApplied,
        ReconciliationOutcome::Quarantined => DurableOperationState::Quarantined,
    };
    let revision = operation
        .revision
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    Ok(OperationDecision::Apply { state, revision })
}

pub(crate) fn outbox_fence(status: &OutboxStatusV1) -> Result<Option<u64>, DurableOperationError> {
    if status.state == DurableOutboxState::Acknowledged {
        return Ok(None);
    }
    let fence = status
        .fence
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    Ok(Some(fence))
}
