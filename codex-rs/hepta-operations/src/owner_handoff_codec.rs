//! Encoding and reply admission only; all handoff policy arithmetic is in HIA.

use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::DurableOperationError;
use crate::DurableOperationState;
use crate::DurableOutboxState;

pub(crate) const REQUEST_BYTES: usize = 64;
pub(crate) const REPLY_BYTES: usize = 96;

/// Executes one borrowed HIA frame. Implementations must return the actual
/// reply length or preserve the native boundary failure without a Rust fallback.
pub(crate) trait Boundary {
    fn invoke(
        &mut self,
        source: &[u8; REQUEST_BYTES],
        output: &mut [u8; REPLY_BYTES],
    ) -> Result<u32, DurableOperationError>;
}

pub(crate) struct Native;

impl Boundary for Native {
    fn invoke(
        &mut self,
        source: &[u8; REQUEST_BYTES],
        output: &mut [u8; REPLY_BYTES],
    ) -> Result<u32, DurableOperationError> {
        codex_utils_hia_native::operations_owner_handoff(source, output, &mut [])
            .map_err(|_| DurableOperationError::NativeBoundary)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum OperationAction {
    Replay,
    HandoffUnknown,
    HandoffPreserve,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct OutboxWrite {
    pub next_fence: u64,
    pub mark_outbox_indeterminate: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum Step {
    Operation = 1,
    Outbox = 2,
}

pub(crate) fn operation<B: Boundary>(
    boundary: &mut B,
    state: DurableOperationState,
    current: Generation,
    owner: Generation,
) -> Result<OperationAction, DurableOperationError> {
    let code = match state {
        DurableOperationState::Prepared => 0,
        DurableOperationState::Dispatching => 1,
        DurableOperationState::Dispatched => 2,
        DurableOperationState::Indeterminate => 3,
        DurableOperationState::Applied => 4,
        DurableOperationState::NotApplied => 5,
        DurableOperationState::Quarantined => 6,
    };
    let (status, _, action) = decide(
        boundary,
        Step::Operation,
        [code, current.get(), owner.get()],
    )?;
    match status {
        0 => match action {
            1 => Ok(OperationAction::Replay),
            2 => Ok(OperationAction::HandoffUnknown),
            3 => Ok(OperationAction::HandoffPreserve),
            _ => Err(DurableOperationError::NativeBoundary),
        },
        1 => Err(DurableOperationError::InvalidTransition {
            from: state,
            to: "owner_handoff",
        }),
        2 => Err(DurableOperationError::StaleGeneration),
        _ => Err(DurableOperationError::NativeBoundary),
    }
}

pub(crate) fn outbox<B: Boundary>(
    boundary: &mut B,
    state: DurableOutboxState,
    operation_fence: u64,
    outbox_fence: u64,
    operation_id: &StableId,
) -> Result<OutboxWrite, DurableOperationError> {
    let code = match state {
        DurableOutboxState::Queued => 0,
        DurableOutboxState::Leased => 1,
        DurableOutboxState::Acknowledged => 2,
        DurableOutboxState::Indeterminate => 3,
        DurableOutboxState::Quarantined => 4,
    };
    let (status, value, action) = decide(
        boundary,
        Step::Outbox,
        [code, operation_fence, outbox_fence],
    )?;
    match status {
        0 => Ok(OutboxWrite {
            next_fence: value,
            mark_outbox_indeterminate: action == 4,
        }),
        3 => Err(DurableOperationError::Corrupt(format!(
            "unsettled operation {operation_id} has non-handoff outbox state {state:?}"
        ))),
        4 => Err(DurableOperationError::Capacity),
        _ => Err(DurableOperationError::NativeBoundary),
    }
}

fn encode(step: Step, fields: [u64; 3]) -> [u8; REQUEST_BYTES] {
    let words = [1, step as u64, fields[0], fields[1], fields[2], 0, 0, 0];
    let mut source = [0_u8; REQUEST_BYTES];
    for (target, value) in source.chunks_exact_mut(8).zip(words) {
        target.copy_from_slice(&value.to_le_bytes());
    }
    source
}

fn decide<B: Boundary>(
    boundary: &mut B,
    step: Step,
    fields: [u64; 3],
) -> Result<(u64, u64, u64), DurableOperationError> {
    let source = encode(step, fields);
    let mut output = [0_u8; REPLY_BYTES];
    let written = boundary.invoke(&source, &mut output)?;
    decode(&output, written, step, fields)
}

fn decode(
    output: &[u8; REPLY_BYTES],
    written: u32,
    step: Step,
    fields: [u64; 3],
) -> Result<(u64, u64, u64), DurableOperationError> {
    if written != REPLY_BYTES as u32 {
        return Err(DurableOperationError::NativeBoundary);
    }
    let mut words = [0_u64; 12];
    for (word, bytes) in words.iter_mut().zip(output.chunks_exact(8)) {
        *word = u64::from_le_bytes(
            bytes
                .try_into()
                .map_err(|_| DurableOperationError::NativeBoundary)?,
        );
    }
    if words[0] != 1
        || words[1] != step as u64
        || words[5] != 0
        || words[6..9] != fields
        || words[9..] != [0, 0, 0]
    {
        return Err(DurableOperationError::NativeBoundary);
    }
    let (status, value, action) = (words[2], words[3], words[4]);
    // Validate discrete response permissions. Do not repeat generation compares,
    // max/fence arithmetic, or select a substitute result in Rust.
    let valid = match step {
        Step::Operation if value == 0 => match fields[0] {
            0 => matches!((status, action), (0, 1) | (1, 0) | (2, 0)),
            1 | 2 => matches!((status, action), (0, 1 | 2) | (2, 0)),
            3 => matches!((status, action), (0, 1 | 3) | (2, 0)),
            4..=6 => status == 1 && action == 0,
            _ => false,
        },
        Step::Outbox => match fields[0] {
            0 | 4 => status == 3 && value == 0 && action == 0,
            1 => {
                (status == 0 && value != 0 && action == 4)
                    || (status == 4 && value == 0 && action == 0)
            }
            2 | 3 => {
                (status == 0 && value != 0 && action == 5)
                    || (status == 4 && value == 0 && action == 0)
            }
            _ => false,
        },
        _ => false,
    };
    if !valid {
        return Err(DurableOperationError::NativeBoundary);
    }
    Ok((status, value, action))
}

#[cfg(test)]
#[path = "owner_handoff_codec_tests.rs"]
mod tests;
