//! Resource and activity plan for an already admitted runtime checkpoint.
//! Framing validation completes before the caller can publish a journal frame.

use super::OutputPlan;
use crate::JournalError;
use crate::NeuronModelOutputV1;
use crate::NeuronRuntimeConfigV1;
use crate::NeuronRuntimeError;
use crate::SparseCheckpoint;
use crate::SparseError;

const HEADER: usize = 128;
const REPLY: usize = 64;
const MAX_WIDTH: usize = 256;
const SOURCE_CAPACITY: usize = HEADER + 8 * MAX_WIDTH;
const OUTPUT_CAPACITY: usize = REPLY + SOURCE_CAPACITY + 8 * MAX_WIDTH;

fn boundary() -> NeuronRuntimeError {
    NeuronRuntimeError::Journal(JournalError::Mechanism(SparseError::NativeBoundary))
}

fn word(bytes: &[u8], index: usize) -> Result<u64, NeuronRuntimeError> {
    bytes
        .get(index * 8..index * 8 + 8)
        .and_then(|raw| raw.try_into().ok())
        .map(u64::from_le_bytes)
        .ok_or_else(boundary)
}

pub(super) fn plan(
    config: &NeuronRuntimeConfigV1,
    model: &NeuronModelOutputV1,
    checkpoint: &SparseCheckpoint,
    execution_micros: u64,
    calibrated_abstain: bool,
) -> Result<OutputPlan, NeuronRuntimeError> {
    #[cfg(not(test))]
    let invoke = codex_utils_hia_native::neuron_output_plan;
    #[cfg(test)]
    let invoke = tests::invoke;
    let activation = checkpoint.activation_q24();
    let width = config.state_width;
    // SparseConfig::digest and sparse_tick already enforce this domain.
    // This private entry adds no limit to any public runtime constructor.
    if !(5..=MAX_WIDTH).contains(&width) || activation.len() != width {
        return Err(boundary());
    }
    let checkpoint_bytes = checkpoint.bounded_encoded_bytes() as u64;
    let envelope = &config.resource_envelope;
    let values = [
        1,
        width as u64,
        checkpoint_bytes,
        execution_micros,
        model.transient_allocation_bytes,
        envelope.p99_latency_micros,
        envelope.transient_allocation_bytes,
        envelope.checkpoint_bytes,
        u64::from(envelope.write_amplification_ppm),
        u64::from(calibrated_abstain),
        0,
        0,
        0,
        0,
        0,
        0,
    ];
    let mut source = [0; SOURCE_CAPACITY];
    for (bytes, value) in source[..HEADER].chunks_exact_mut(8).zip(values) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    for (bytes, value) in source[HEADER..].chunks_exact_mut(8).zip(activation) {
        bytes.copy_from_slice(&value.to_le_bytes());
    }
    let source = &source[..HEADER + width * 8];
    let mut output = [0xa5; OUTPUT_CAPACITY];
    let written = invoke(source, &mut output, &mut []).map_err(|_| boundary())? as usize;
    let prefix = REPLY + source.len();
    if !(prefix..=output.len()).contains(&written)
        || word(&output, /*index*/ 0)? != 1
        || word(&output, /*index*/ 6)? != source.len() as u64
        || word(&output, /*index*/ 7)? != 0
        || output.get(REPLY..prefix) != Some(source)
        || output[written..].iter().any(|value| *value != 0xa5)
    {
        return Err(boundary());
    }
    let status = word(&output, /*index*/ 1)?;
    let journal_bytes_written = word(&output, /*index*/ 2)?;
    let amplification = word(&output, /*index*/ 3)?;
    let abstain = word(&output, /*index*/ 4)?;
    let count = word(&output, /*index*/ 5)?;
    if status != 0 {
        if written != prefix || [journal_bytes_written, amplification, abstain, count] != [0; 4] {
            return Err(boundary());
        }
        return match status {
            1 => Err(NeuronRuntimeError::Arithmetic),
            // The original private expression panics on a zero denominator.
            // Every real SparseCheckpoint has a positive encoded size.
            2 if checkpoint_bytes == 0 => panic!("attempt to divide by zero"),
            _ => Err(boundary()),
        };
    }
    if !(384..=4400).contains(&journal_bytes_written)
        || amplification > u64::from(u32::MAX)
        || abstain > 1
        || (calibrated_abstain && abstain == 0)
        || count > width as u64
        || written != prefix + count as usize * 8
    {
        return Err(boundary());
    }
    let mut active_indices = Vec::with_capacity(count as usize);
    for raw in output[prefix..written].chunks_exact(8) {
        let index = u64::from_le_bytes(raw.try_into().map_err(|_| boundary())?);
        if index >= width as u64
            || activation[index as usize] <= 0
            || active_indices
                .last()
                .is_some_and(|last| u64::from(*last) >= index)
        {
            return Err(boundary());
        }
        active_indices.push(index as u32);
    }
    Ok(OutputPlan {
        checkpoint_bytes,
        journal_bytes_written,
        write_amplification_ppm: amplification as u32,
        abstain: abstain == 1,
        active_indices,
    })
}

#[cfg(test)]
#[path = "runtime_output_native_tests.rs"]
pub(crate) mod tests;
