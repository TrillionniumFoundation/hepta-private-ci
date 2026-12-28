use std::fmt::Debug;

use pretty_assertions::assert_eq;

use super::Boundary;
use super::Native;
use super::OperationAction;
use super::OutboxWrite;
use super::REPLY_BYTES;
use super::Step;
use super::decode;
use super::encode;
use super::operation;
use super::outbox;
use crate::DurableOperationError;
use crate::DurableOperationState;
use crate::DurableOutboxState;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

// Original pre-outbox decision statements, in the original order. The complete
// original async method is additionally retained in owner_handoff_reference.rs.
fn original_operation(
    state: DurableOperationState,
    current_generation: Generation,
    owner_generation: Generation,
) -> Result<OperationAction, DurableOperationError> {
    if state.is_terminal() {
        return Err(DurableOperationError::InvalidTransition {
            from: state,
            to: "owner_handoff",
        });
    }
    if owner_generation.get() < current_generation.get() {
        return Err(DurableOperationError::StaleGeneration);
    }
    if owner_generation == current_generation {
        return Ok(OperationAction::Replay);
    }
    if !matches!(
        state,
        DurableOperationState::Dispatching
            | DurableOperationState::Dispatched
            | DurableOperationState::Indeterminate
    ) {
        return Err(DurableOperationError::InvalidTransition {
            from: state,
            to: "owner_handoff",
        });
    }
    Ok(
        if matches!(
            state,
            DurableOperationState::Dispatching | DurableOperationState::Dispatched
        ) {
            OperationAction::HandoffUnknown
        } else {
            OperationAction::HandoffPreserve
        },
    )
}

fn original_outbox(
    state: DurableOutboxState,
    operation_fence: u64,
    outbox_fence: u64,
    operation_id: &StableId,
) -> Result<OutboxWrite, DurableOperationError> {
    if !matches!(
        state,
        DurableOutboxState::Leased
            | DurableOutboxState::Acknowledged
            | DurableOutboxState::Indeterminate
    ) {
        return Err(DurableOperationError::Corrupt(format!(
            "unsettled operation {operation_id} has non-handoff outbox state {state:?}"
        )));
    }
    let next_fence = operation_fence
        .max(outbox_fence)
        .checked_add(1)
        .ok_or(DurableOperationError::Capacity)?;
    Ok(OutboxWrite {
        next_fence,
        mark_outbox_indeterminate: state == DurableOutboxState::Leased,
    })
}

fn result_text<T: Debug>(value: Result<T, DurableOperationError>) -> String {
    match value {
        Ok(value) => format!("Ok({value:?})"),
        Err(error) => format!("Err({error:?}): {error}"),
    }
}

#[test]
fn actual_hia_handoff_matches_original_states_full_width_and_first_errors() {
    let generations = [1, 2, i64::MAX as u64, 1_u64 << 63, u64::MAX - 1, u64::MAX];
    for state in [
        DurableOperationState::Prepared,
        DurableOperationState::Dispatching,
        DurableOperationState::Dispatched,
        DurableOperationState::Indeterminate,
        DurableOperationState::Applied,
        DurableOperationState::NotApplied,
        DurableOperationState::Quarantined,
    ] {
        for current in generations {
            for owner in generations {
                let current = Generation::new(current).expect("nonzero current");
                let owner = Generation::new(owner).expect("nonzero owner");
                assert_eq!(
                    result_text(operation(&mut Native, state, current, owner)),
                    result_text(original_operation(state, current, owner)),
                );
            }
        }
    }
    let fences = [
        0,
        1,
        (i64::MAX - 1) as u64,
        i64::MAX as u64,
        1_u64 << 63,
        u64::MAX - 1,
        u64::MAX,
    ];
    let id = StableId::new("operation:handoff:oracle").expect("operation id");
    for state in [
        DurableOutboxState::Queued,
        DurableOutboxState::Leased,
        DurableOutboxState::Acknowledged,
        DurableOutboxState::Indeterminate,
        DurableOutboxState::Quarantined,
    ] {
        for left in fences {
            for right in fences {
                assert_eq!(
                    result_text(outbox(&mut Native, state, left, right, &id)),
                    result_text(original_outbox(state, left, right, &id)),
                );
            }
        }
    }
}

fn put_word(output: &mut [u8; REPLY_BYTES], index: usize, value: u64) {
    output[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn actual_hia_handoff_reply_admission_rejects_wrong_phase_and_impossible_effect() {
    for (step, fields) in [
        (Step::Operation, [0, 2, 2]),
        (Step::Operation, [4, u64::MAX, 1]),
        (Step::Operation, [3, 1, 2]),
        (Step::Outbox, [0, u64::MAX, u64::MAX]),
        (Step::Outbox, [1, 1, 2]),
    ] {
        let source = encode(step, fields);
        let mut valid = [0_u8; REPLY_BYTES];
        let written = Native.invoke(&source, &mut valid).expect("actual HIA");
        decode(&valid, written, step, fields).expect("admitted actual reply");
        for (index, value) in [
            (0, 2),
            (1, 99),
            (5, 1),
            (6, 99),
            (7, 0),
            (8, 0),
            (9, 1),
            (10, 1),
            (11, 1),
        ] {
            let mut malformed = valid;
            put_word(&mut malformed, index, value);
            assert!(matches!(
                decode(&malformed, written, step, fields),
                Err(DurableOperationError::NativeBoundary)
            ));
        }
        assert!(matches!(
            decode(&valid, /*written*/ 95, step, fields),
            Err(DurableOperationError::NativeBoundary)
        ));
        let mut malformed = valid;
        put_word(&mut malformed, /*index*/ 4, /*value*/ 99);
        assert!(matches!(
            decode(&malformed, written, step, fields),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
    for (step, fields, status, value, action) in [
        (Step::Operation, [4, 2, 1], 2, 0, 0),
        (Step::Operation, [0, 2, 2], 0, 0, 2),
        (Step::Operation, [3, 1, 2], 0, 0, 2),
        (Step::Operation, [1, 1, 2], 1, 0, 0),
        (Step::Outbox, [0, u64::MAX, u64::MAX], 4, 0, 0),
        (Step::Outbox, [1, 1, 2], 0, 3, 5),
        (Step::Outbox, [2, 1, 2], 0, 0, 5),
    ] {
        let source = encode(step, fields);
        let mut output = [0_u8; REPLY_BYTES];
        let written = Native
            .invoke(&source, &mut output)
            .expect("actual reply before alteration");
        put_word(&mut output, /*index*/ 2, status);
        put_word(&mut output, /*index*/ 3, value);
        put_word(&mut output, /*index*/ 4, action);
        assert!(matches!(
            decode(&output, written, step, fields),
            Err(DurableOperationError::NativeBoundary)
        ));
    }
}
