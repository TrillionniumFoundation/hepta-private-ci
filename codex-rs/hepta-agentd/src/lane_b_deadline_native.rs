use super::AgentRunError;
use super::DEADLINE_CANCEL_REASON;
use super::RunPhase;
use super::RunRecord;

const INPUT_BYTES: usize = 64;
const OUTPUT_BYTES: usize = 128;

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

fn phase(value: u64) -> Result<RunPhase, AgentRunError> {
    match value {
        0 => Ok(RunPhase::Admitted),
        1 => Ok(RunPhase::ContextAttached),
        2 => Ok(RunPhase::Dispatched),
        3 => Ok(RunPhase::Cancelling),
        4 => Ok(RunPhase::Cancelled),
        5 => Ok(RunPhase::Succeeded),
        6 => Ok(RunPhase::Failed),
        7 => Ok(RunPhase::Indeterminate),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

pub(super) fn expire(record: &mut RunRecord, now_ms: u64) -> Result<bool, AgentRunError> {
    expire_with(record, now_ms, codex_utils_hia_native::agent_run_deadline)
}

fn expire_with(
    record: &mut RunRecord,
    now_ms: u64,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<bool, AgentRunError> {
    let request = [
        1,
        phase_code(record.phase),
        record.revision,
        record.snapshot.deadline_ms,
        now_ms,
        u64::from(record.cancel_ack_deadline_ms.is_some()),
        record.cancel_ack_deadline_ms.unwrap_or_default(),
        0,
    ];
    let mut input = [0_u8; INPUT_BYTES];
    for (chunk, word) in input.chunks_exact_mut(8).zip(request) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    let mut output = [0_u8; OUTPUT_BYTES];
    let written =
        invoke(&input, &mut output, &mut []).map_err(|_| AgentRunError::NativeBoundary)?;
    if written != OUTPUT_BYTES as u32 || output[INPUT_BYTES..] != input {
        return Err(AgentRunError::NativeBoundary);
    }
    let mut reply = [0_u64; 8];
    for (word, chunk) in reply.iter_mut().zip(output[..INPUT_BYTES].chunks_exact(8)) {
        *word = u64::from_le_bytes(
            chunk
                .try_into()
                .map_err(|_| AgentRunError::NativeBoundary)?,
        );
    }
    validate_reply(&request, &reply)?;
    let next_phase = phase(reply[2])?;
    // The original owner can change phase/reason/ack before returning overflow.
    // Apply a valid domain reply before returning that same domain error.
    record.phase = next_phase;
    record.revision = reply[3];
    if reply[4] == 1 {
        record.cancel_reason = Some(DEADLINE_CANCEL_REASON.to_string());
    }
    match reply[5] {
        0 => {}
        1 => record.cancel_ack_deadline_ms = None,
        2 => record.cancel_ack_deadline_ms = Some(reply[6]),
        _ => return Err(AgentRunError::NativeBoundary),
    }
    match reply[1] {
        0 => Ok(false),
        1 => Ok(true),
        2 => Err(AgentRunError::ArithmeticOverflow),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn validate_reply(request: &[u64; 8], reply: &[u64; 8]) -> Result<(), AgentRunError> {
    if reply[0] != 1
        || reply[7] != 0
        || reply[1] > 2
        || reply[4] > 1
        || reply[5] > 2
        || (reply[5] != 2 && reply[6] != 0)
    {
        return Err(AgentRunError::NativeBoundary);
    }
    phase(reply[2])?;
    if reply[1] == 0 {
        if reply[2..7] != [request[1], request[2], 0, 0, 0] {
            return Err(AgentRunError::NativeBoundary);
        }
        return Ok(());
    }
    let patch = match (request[1], reply[2], reply[4], reply[5]) {
        (0 | 1, 4, 1, 0) => true,
        (2, 3, 1, 2) => request[4].checked_add(super::CANCEL_ACK_TIMEOUT_MS) == Some(reply[6]),
        (2, 3, 1, 0) => {
            reply[1] == 2
                && request[4]
                    .checked_add(super::CANCEL_ACK_TIMEOUT_MS)
                    .is_none()
        }
        (3, 7, 0, 1) => request[5] == 1,
        _ => false,
    };
    if !patch {
        return Err(AgentRunError::NativeBoundary);
    }
    let valid_revision = if reply[1] == 1 {
        request[2].checked_add(1) == Some(reply[3])
    } else {
        reply[3] == request[2]
            && (request[2] == u64::MAX
                || (request[1] == 2
                    && reply[5] == 0
                    && request[4]
                        .checked_add(super::CANCEL_ACK_TIMEOUT_MS)
                        .is_none()))
    };
    if !valid_revision {
        return Err(AgentRunError::NativeBoundary);
    }
    Ok(())
}

#[cfg(test)]
#[path = "lane_b_deadline_native_tests.rs"]
mod tests;
