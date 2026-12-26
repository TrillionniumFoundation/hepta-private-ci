//! Consume actual HIA return frames; the host reference only validates them.

use crate::CellExecutionError;
use crate::cell_mem::*;
use codex_hepta_types::Digest32;
use std::time::Instant;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemNativeReturnV1 {
    pub status: u32,
    pub output: Vec<u8>,
}

/// The host pins the HIA library and supplies independent source/output/command
/// buffers. Each call performs one original f0 invocation, checks input/guard
/// preservation, and returns its actual status and complete output bytes.
pub trait CellMemNativePortV1 {
    fn library_digest(&self) -> Digest32;
    fn transition(
        &mut self,
        source: &[u8; 68],
        command: &[u8; 68],
    ) -> Result<CellMemNativeReturnV1, CellExecutionError>;
}

pub(crate) struct NativeStep {
    pub(crate) slot: usize,
    pub(crate) command: [u8; 68],
}

pub(crate) fn expected_output(
    source: &[u8; 68],
    command: &[u8; 68],
) -> Result<[u8; 88], CellExecutionError> {
    let old = decode_register(source)?;
    let operation = word(command, 1);
    let sequence = word(command, 5);
    let target = word(command, 6);
    let mut raw_value = [0; 4];
    raw_value.copy_from_slice(&command[64..]);
    let value = i32::from_le_bytes(raw_value);
    if word(command, 0) != 1
        || !(1..=4).contains(&operation)
        || word(command, 7) != 0
        || word(command, 2) != old.generation
        || word(command, 3) != old.memory_epoch
        || word(command, 4) != old.revision
        || old.revision == MAX
        || sequence <= old.request_sequence
        || sequence > MAX
        || target != old.memory_epoch + u64::from(operation == 4)
        || target > MAX
        || !(-LIMIT..=LIMIT).contains(&value)
        || (operation != 1 && value != 0)
        || (operation == 1 && old.present)
    {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    let mut next = old;
    next.revision += 1;
    next.request_sequence = sequence;
    next.memory_epoch = target;
    match operation {
        1 => {
            next.present = true;
            next.value_q24 = value;
        }
        2 | 3 => {}
        4 => {
            next.present = false;
            next.value_q24 = 0;
        }
        _ => return Err(CellExecutionError::StateTransitionRejected),
    }
    let mut output = [0; 88];
    output[16..84].copy_from_slice(&encode_register(next));
    if operation == 3 {
        output[..8].copy_from_slice(&u64::from(old.present).to_le_bytes());
        output[8..16].copy_from_slice(&old.memory_epoch.to_le_bytes());
        output[84..88].copy_from_slice(&old.value_q24.to_le_bytes());
    }
    Ok(output)
}

pub(crate) fn plan(
    definition: &CellMemDefinitionV1,
    input: &CellMemStepInputV1,
) -> Result<Vec<NativeStep>, CellExecutionError> {
    let state = &input.snapshot.checkpoint;
    state.validate(definition)?;
    if input.macro_sequence <= state.macro_sequence
        || input.macro_sequence > MAX
        || state.macro_revision == MAX
    {
        return Err(CellExecutionError::InvalidInput);
    }
    let mut schedule = Vec::with_capacity(5);
    match input.action {
        CellMemActionV1::Hold => {}
        CellMemActionV1::Write(value) => {
            if !(-LIMIT..=LIMIT).contains(&value) {
                return Err(CellExecutionError::InvalidInput);
            }
            if !decode_register(&state.frames[0])?.present {
                schedule.push((0, 1, value));
            }
            schedule.extend([(1, 4, 0), (1, 1, value)]);
        }
        CellMemActionV1::Reset => schedule.extend([(0, 4, 0), (1, 4, 0)]),
    }
    schedule.extend([(0, 3, 0), (1, 3, 0)]);
    let mut frames = state.frames;
    let mut steps = Vec::with_capacity(schedule.len());
    // Check the entire macro, including counters in later microsteps, before
    // any native call. These reference frames never become committed results.
    for (slot, operation, value) in schedule {
        let old = decode_register(&frames[slot])?;
        let mut command = [0; 68];
        for (index, word) in [
            1,
            operation,
            old.generation,
            old.memory_epoch,
            old.revision,
            old.revision + 1,
            old.memory_epoch + u64::from(operation == 4),
            0,
        ]
        .into_iter()
        .enumerate()
        {
            command[index * 8..index * 8 + 8].copy_from_slice(&word.to_le_bytes());
        }
        command[64..].copy_from_slice(&value.to_le_bytes());
        let expected = expected_output(&frames[slot], &command)?;
        frames[slot].copy_from_slice(&expected[16..84]);
        steps.push(NativeStep { slot, command });
    }
    Ok(steps)
}

pub(crate) fn validate_returns(
    prepared: &CellMemPreparedV1,
    returns: &[CellMemNativeReturnV1],
) -> Result<CellMemPairStateV1, CellExecutionError> {
    let steps = plan(&prepared.definition, &prepared.input)?;
    if returns.len() != steps.len() {
        return Err(CellExecutionError::StateTransitionRejected);
    }
    let mut next = prepared.input.snapshot.checkpoint.clone();
    for (step, result) in steps.iter().zip(returns) {
        let expected = expected_output(&next.frames[step.slot], &step.command)?;
        if result.status != 88 || result.output.as_slice() != expected {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        // Consume the actual validated native bytes, never the reference bytes.
        next.frames[step.slot].copy_from_slice(&result.output[16..84]);
    }
    next.macro_revision += 1;
    next.macro_sequence = prepared.input.macro_sequence;
    next.validate(&prepared.definition)?;
    Ok(next)
}

/// Consume the one-shot admission. Any failure leaves the owner pending; this
/// function neither commits nor manufactures retry permission or readback.
pub fn run_cell_mem(
    admitted: CellMemAdmittedV1,
    native: &mut impl CellMemNativePortV1,
) -> Result<CellMemProposalV1, CellExecutionError> {
    let prepared = admitted.0;
    if native.library_digest() != prepared.definition.library_digest {
        return Err(CellExecutionError::ModelBindingMismatch);
    }
    let steps = plan(&prepared.definition, &prepared.input)?;
    let mut frames = prepared.input.snapshot.checkpoint.frames;
    let mut returns = Vec::with_capacity(steps.len());
    let started = Instant::now();
    for step in steps {
        let result = native.transition(&frames[step.slot], &step.command)?;
        let expected = expected_output(&frames[step.slot], &step.command)?;
        if result.status != 88 || result.output.as_slice() != expected {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        frames[step.slot].copy_from_slice(&result.output[16..84]);
        returns.push(result);
    }
    let dispatch_wall_nanos = u64::try_from(started.elapsed().as_nanos())
        .map_err(|_| CellExecutionError::CapacityExceeded)?;
    let checkpoint = validate_returns(&prepared, &returns)?;
    Ok(CellMemProposalV1 {
        prepared,
        returns,
        checkpoint,
        dispatch_wall_nanos,
    })
}
