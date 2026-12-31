use super::AgentRunError;
use super::RunPhase;
use super::RunReceipt;
use super::RunRecord;
use super::receipt;
use std::collections::BTreeMap;

const INPUT_BYTES: usize = 96;
const OUTPUT_BYTES: usize = 160;

pub(super) fn remove_closed_run(
    runs: &mut BTreeMap<String, RunRecord>,
    run_id: &str,
    expected_revision: u64,
) -> Result<RunReceipt, AgentRunError> {
    remove_with(
        runs,
        run_id,
        expected_revision,
        codex_utils_hia_native::agent_run_transition,
    )
}

fn remove_with(
    runs: &mut BTreeMap<String, RunRecord>,
    run_id: &str,
    expected_revision: u64,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<RunReceipt, AgentRunError> {
    let current = runs.get(run_id);
    let request = [
        2,
        2,
        current.map_or(0, |record| phase_code(record.phase)),
        current.map_or(0, |record| record.revision),
        expected_revision,
        u64::from(current.is_some()),
        0,
        0,
        0,
        0,
        0,
        0,
    ];
    let mut input = [0_u8; INPUT_BYTES];
    for (chunk, word) in input.chunks_exact_mut(8).zip(request) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; OUTPUT_BYTES];
    let written =
        invoke(&input, &mut output, &mut []).map_err(|_| AgentRunError::NativeBoundary)?;
    if written != OUTPUT_BYTES as u32 || output[64..] != input {
        return Err(AgentRunError::NativeBoundary);
    }
    let mut reply = [0_u64; 8];
    for (word, chunk) in reply.iter_mut().zip(output[..64].chunks_exact(8)) {
        *word = u64::from_le_bytes(
            chunk
                .try_into()
                .map_err(|_| AgentRunError::NativeBoundary)?,
        );
    }
    if reply[0] != 2
        || reply[2..4] != request[2..4]
        || reply[4] != u64::from(reply[1] == 0)
        || reply[5..] != [0, 0, 0]
    {
        return Err(AgentRunError::NativeBoundary);
    }
    let present = request[5] == 1;
    let current_revision = request[3] == request[4];
    let closed = matches!(request[2], 4..=6);
    let valid = match reply[1] {
        0 => present && current_revision && closed,
        2 => present && !current_revision,
        4 => present && current_revision && !closed,
        8 => !present,
        _ => false,
    };
    if !valid {
        return Err(AgentRunError::NativeBoundary);
    }
    match reply[1] {
        0 => {
            // Preserve the original receipt-before-removal order.
            let record = runs.get(run_id).ok_or(AgentRunError::NativeBoundary)?;
            let result = receipt(record, /*idempotent*/ false);
            runs.remove(run_id);
            Ok(result)
        }
        2 => Err(AgentRunError::StaleRevision),
        4 => Err(AgentRunError::InvalidTransition),
        8 => Err(AgentRunError::RunNotFound),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn phase_code(phase: RunPhase) -> u64 {
    match phase {
        RunPhase::Admitted => 0,
        RunPhase::ContextAttached => 1,
        RunPhase::Dispatched => 2,
        RunPhase::Cancelling => 3,
        RunPhase::Cancelled => 4,
        RunPhase::Succeeded => 5,
        RunPhase::Failed => 6,
        RunPhase::Indeterminate => 7,
    }
}

#[cfg(test)]
#[path = "lane_b_remove_closed_native_tests.rs"]
mod tests;
