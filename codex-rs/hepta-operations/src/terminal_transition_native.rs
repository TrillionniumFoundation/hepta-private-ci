use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::OperationDecision;
use crate::DurableOperationError;
use crate::DurableOperationRecord;
use crate::DurableOperationState;
use crate::DurableOutboxState;
use crate::OutboxStatusV1;
use crate::ReconciliationOutcome;
use crate::ReconciliationReceiptV1;

const REQUEST_BYTES: usize = 416;
const REPLY_BYTES: usize = 80;
const ID_BYTES: usize = 128;

#[cfg(test)]
#[path = "terminal_transition_native_tests.rs"]
mod tests;

pub(crate) fn operation(
    operation: &DurableOperationRecord,
    receipt: &ReconciliationReceiptV1,
    operation_id: &StableId,
) -> Result<OperationDecision, DurableOperationError> {
    let source = operation_frame(operation, receipt)?;
    let (action, target, counter) = invoke(&source)?;
    match action {
        0 if target == 0 && counter == 0 => Ok(OperationDecision::Replay),
        1 if counter != 0 => {
            let state = match target {
                4 => DurableOperationState::Applied,
                5 => DurableOperationState::NotApplied,
                6 => DurableOperationState::Quarantined,
                _ => return Err(DurableOperationError::NativeBoundary),
            };
            Ok(OperationDecision::Apply {
                state,
                revision: counter,
            })
        }
        2 if target == 0 && counter == 0 => {
            Err(DurableOperationError::Conflict(operation_id.clone()))
        }
        3 if target == 0 && counter == 0 => Err(DurableOperationError::InvalidTransition {
            from: operation.state,
            to: "terminal_observation",
        }),
        4 if target == 0 && counter == 0 => Err(DurableOperationError::Capacity),
        _ => Err(DurableOperationError::NativeBoundary),
    }
}

pub(crate) fn outbox_fence(status: &OutboxStatusV1) -> Result<Option<u64>, DurableOperationError> {
    let mut source = [0_u8; REQUEST_BYTES];
    let state = match status.state {
        DurableOutboxState::Queued => 0,
        DurableOutboxState::Leased => 1,
        DurableOutboxState::Acknowledged => 2,
        DurableOutboxState::Indeterminate => 3,
        DurableOutboxState::Quarantined => 4,
    };
    write_header(
        &mut source,
        [1, 2, state, 0, status.fence, 0, 0, 0, 0, 0, 0, 0],
    );
    match invoke(&source)? {
        (0, 0, 0) => Ok(None),
        (1, 2, fence) if fence != 0 => Ok(Some(fence)),
        (4, 0, 0) => Err(DurableOperationError::Capacity),
        _ => Err(DurableOperationError::NativeBoundary),
    }
}

fn operation_frame(
    operation: &DurableOperationRecord,
    receipt: &ReconciliationReceiptV1,
) -> Result<[u8; REQUEST_BYTES], DurableOperationError> {
    let state = match operation.state {
        DurableOperationState::Prepared => 0,
        DurableOperationState::Dispatching => 1,
        DurableOperationState::Dispatched => 2,
        DurableOperationState::Indeterminate => 3,
        DurableOperationState::Applied => 4,
        DurableOperationState::NotApplied => 5,
        DurableOperationState::Quarantined => 6,
    };
    let outcome = outcome_code(receipt.outcome);
    let stored_outcome = operation
        .terminal_outcome
        .map(outcome_code)
        .map_or(0, |value| value + 1);
    let stored_id = operation
        .terminal_observer_id
        .as_ref()
        .map(|id| id.as_str().as_bytes());
    let incoming_id = receipt.observer_id.as_str().as_bytes();
    let old_id = stored_id.unwrap_or_default();
    if old_id.len() > ID_BYTES || incoming_id.len() > ID_BYTES {
        return Err(DurableOperationError::NativeBoundary);
    }
    let presence = u64::from(operation.terminal_evidence_digest.is_some())
        | (u64::from(stored_id.is_some()) << 1)
        | (u64::from(operation.terminal_observer_generation.is_some()) << 2);
    let generation = operation
        .terminal_observer_generation
        .map_or(0, Generation::get);
    let mut source = [0_u8; REQUEST_BYTES];
    write_header(
        &mut source,
        [
            1,
            1,
            state,
            outcome,
            operation.revision,
            stored_outcome,
            presence,
            generation,
            receipt.observer_generation.get(),
            old_id.len() as u64,
            incoming_id.len() as u64,
            0,
        ],
    );
    if let Some(digest) = operation.terminal_evidence_digest {
        source[96..128].copy_from_slice(digest.as_array());
    }
    source[128..160].copy_from_slice(receipt.evidence_digest.as_array());
    source[160..160 + old_id.len()].copy_from_slice(old_id);
    source[288..288 + incoming_id.len()].copy_from_slice(incoming_id);
    Ok(source)
}

fn outcome_code(outcome: ReconciliationOutcome) -> u64 {
    match outcome {
        ReconciliationOutcome::Applied => 0,
        ReconciliationOutcome::NotApplied => 1,
        ReconciliationOutcome::Quarantined => 2,
    }
}

fn write_header(source: &mut [u8; REQUEST_BYTES], words: [u64; 12]) {
    for (target, word) in source[..96].chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&word.to_le_bytes());
    }
}

fn invoke(source: &[u8; REQUEST_BYTES]) -> Result<(u64, u64, u64), DurableOperationError> {
    let mut output = [0_u8; REPLY_BYTES];
    let written =
        codex_utils_hia_native::operations_terminal_transition(source, &mut output, &mut [])
            .map_err(|_| DurableOperationError::NativeBoundary)?;
    if written != REPLY_BYTES as u32 {
        return Err(DurableOperationError::NativeBoundary);
    }
    let mut words = [0_u64; 10];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| DurableOperationError::NativeBoundary)?,
        );
    }
    // Echoes bind the result to this step and its counter, not another invocation.
    for (reply_index, request_index) in [(0, 0), (1, 1), (5, 2), (6, 4), (7, 3), (8, 6), (9, 11)] {
        if output[reply_index * 8..reply_index * 8 + 8]
            != source[request_index * 8..request_index * 8 + 8]
        {
            return Err(DurableOperationError::NativeBoundary);
        }
    }
    Ok((words[2], words[3], words[4]))
}
