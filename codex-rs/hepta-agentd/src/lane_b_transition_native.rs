use super::AgentRunError;
use super::RunPhase;
use super::RunRecord;

const INPUT_BYTES: usize = 96;
const OUTPUT_BYTES: usize = 160;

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

fn phase(code: u64) -> Result<RunPhase, AgentRunError> {
    match code {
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

pub(super) fn mark_dispatched(
    record: &mut RunRecord,
    now_ms: u64,
    expected_revision: u64,
) -> Result<bool, AgentRunError> {
    let request = [
        1,
        0,
        phase_code(record.phase),
        record.revision,
        expected_revision,
        record.snapshot.deadline_ms,
        now_ms,
        0,
        0,
        0,
        0,
        0,
    ];
    apply(
        record,
        request,
        codex_utils_hia_native::agent_run_transition,
    )
}

pub(super) fn observe_terminal(
    record: &mut RunRecord,
    expected_revision: u64,
    target: RunPhase,
    terminal_observed: bool,
) -> Result<bool, AgentRunError> {
    let request = [
        1,
        1,
        phase_code(record.phase),
        record.revision,
        expected_revision,
        0,
        0,
        phase_code(target),
        u64::from(terminal_observed),
        0,
        0,
        0,
    ];
    apply(
        record,
        request,
        codex_utils_hia_native::agent_run_transition,
    )
}

fn apply(
    record: &mut RunRecord,
    request: [u64; 12],
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<bool, AgentRunError> {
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
    validate_reply(&request, &reply)?;
    let next_phase = phase(reply[2])?;
    // The original methods mutate phase/ack before a checked revision failure.
    record.phase = next_phase;
    record.revision = reply[3];
    if reply[4] == 1 {
        record.cancel_ack_deadline_ms = None;
    }
    match reply[1] {
        0 => Ok(false),
        1 => Ok(true),
        2 => Err(AgentRunError::StaleRevision),
        3 => Err(AgentRunError::DeadlineElapsed),
        4 => Err(AgentRunError::InvalidTransition),
        5 => Err(AgentRunError::ContextRequired),
        6 => Err(AgentRunError::TerminalObservationRequired),
        7 => Err(AgentRunError::ArithmeticOverflow),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn validate_reply(request: &[u64; 12], reply: &[u64; 8]) -> Result<(), AgentRunError> {
    if reply[0] != 1 || reply[1] > 7 || reply[4] > 1 || reply[5..] != [0, 0, 0] {
        return Err(AgentRunError::NativeBoundary);
    }
    phase(reply[2])?;
    if (request[1] == 0 && reply[1] == 6) || (request[1] == 1 && matches!(reply[1], 3 | 5)) {
        return Err(AgentRunError::NativeBoundary);
    }
    if matches!(reply[1], 1..=6) {
        if reply[2..5] != [request[2], request[3], 0] {
            return Err(AgentRunError::NativeBoundary);
        }
        return Ok(());
    }
    let target = if request[1] == 0 { 2 } else { request[7] };
    let allowed_phase = if request[1] == 0 {
        request[2] == 1
    } else {
        matches!(request[2], 2 | 3 | 7)
            && ((request[8] == 1 && matches!(target, 4..=6)) || (request[8] == 0 && target == 7))
    };
    let valid_revision = if reply[1] == 0 {
        request[3].checked_add(1) == Some(reply[3])
    } else {
        request[3] == u64::MAX && reply[3] == request[3]
    };
    if !allowed_phase || reply[2] != target || reply[4] != request[1] || !valid_revision {
        return Err(AgentRunError::NativeBoundary);
    }
    Ok(())
}

#[cfg(test)]
#[path = "lane_b_transition_native_tests.rs"]
mod tests;
