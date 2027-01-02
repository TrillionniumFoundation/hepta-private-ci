use super::AgentRunError;
use super::DEADLINE_CANCEL_REASON;
use super::RunPhase;
use super::RunRecord;

const INPUT_BYTES: usize = 1_152;
const OUTPUT_BYTES: usize = 1_216;

#[derive(Clone, Copy)]
enum ControlOperation {
    Drain { now_ms: u64 },
    MarkIndeterminate,
}

pub(super) fn drain(
    record: &mut RunRecord,
    now_ms: u64,
    reason: &str,
) -> Result<(), AgentRunError> {
    drain_with(
        record,
        now_ms,
        reason,
        codex_utils_hia_native::agent_run_start_cancel,
    )
}

fn drain_with(
    record: &mut RunRecord,
    now_ms: u64,
    reason: &str,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<(), AgentRunError> {
    control_with(record, ControlOperation::Drain { now_ms }, reason, invoke).map(|_| ())
}

pub(super) fn mark_indeterminate(
    record: &mut RunRecord,
    reason: &str,
) -> Result<bool, AgentRunError> {
    mark_indeterminate_with(
        record,
        reason,
        codex_utils_hia_native::agent_run_start_cancel,
    )
}

fn mark_indeterminate_with(
    record: &mut RunRecord,
    reason: &str,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<bool, AgentRunError> {
    control_with(record, ControlOperation::MarkIndeterminate, reason, invoke)
}

fn control_with(
    record: &mut RunRecord,
    operation: ControlOperation,
    reason: &str,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<bool, AgentRunError> {
    let old_reason = record.cancel_reason.as_deref().unwrap_or_default();
    if old_reason.len() > 512 || reason.is_empty() || reason.len() > 512 {
        return Err(AgentRunError::NativeBoundary);
    }
    let (version, operation_code, now_ms) = match operation {
        ControlOperation::Drain { now_ms } => (2, 2, now_ms),
        ControlOperation::MarkIndeterminate => (3, 3, 0),
    };
    let header = [
        version,
        operation_code,
        phase_code(record.phase),
        record.revision,
        record.revision,
        record.snapshot.deadline_ms,
        now_ms,
        u64::from(record.cancel_ack_deadline_ms.is_some()),
        record.cancel_ack_deadline_ms.unwrap_or_default(),
        u64::from(record.cancel_reason.is_some()),
        old_reason.len() as u64,
        reason.len() as u64,
        0,
        0,
        0,
        0,
    ];
    let mut input = [0_u8; INPUT_BYTES];
    for (chunk, word) in input[..128].chunks_exact_mut(8).zip(header) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
    input[128..128 + old_reason.len()].copy_from_slice(old_reason.as_bytes());
    input[640..640 + reason.len()].copy_from_slice(reason.as_bytes());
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
    let next_phase = phase(reply[2])?;
    match operation {
        ControlOperation::Drain { .. } => validate_reply(&header, &reply)?,
        ControlOperation::MarkIndeterminate => validate_indeterminate_reply(&header, &reply)?,
    }
    // The original writer mutates phase/reason before checked increments.
    // A fully validated domain overflow must preserve those partial effects.
    record.phase = next_phase;
    match reply[4] {
        1 => record.cancel_reason = Some(reason.to_string()),
        2 => record.cancel_reason = Some(DEADLINE_CANCEL_REASON.to_string()),
        _ => {}
    }
    match reply[5] {
        1 => record.cancel_ack_deadline_ms = None,
        2 => record.cancel_ack_deadline_ms = Some(reply[6]),
        _ => {}
    }
    record.revision = reply[3];
    match reply[1] {
        0 => Ok(true),
        1 => Ok(false),
        6 => Err(AgentRunError::ArithmeticOverflow),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn validate_indeterminate_reply(input: &[u64; 16], reply: &[u64; 8]) -> Result<(), AgentRunError> {
    if reply[0] != 3 {
        return Err(AgentRunError::NativeBoundary);
    }
    let valid = if matches!(input[2], 2 | 3) {
        let expected_reason = u64::from(input[9] == 0);
        let patch = reply[2] == 7 && reply[4..7] == [expected_reason, 1, 0];
        match reply[1] {
            0 => patch && input[3].checked_add(1) == Some(reply[3]) && reply[7] == 1,
            6 => patch && input[3] == u64::MAX && reply[3] == input[3] && reply[7] == 3,
            _ => false,
        }
    } else {
        reply[1] == 1 && reply[2..8] == [input[2], input[3], 0, 0, 0, 0]
    };
    if !valid {
        return Err(AgentRunError::NativeBoundary);
    }
    Ok(())
}

fn validate_reply(input: &[u64; 16], reply: &[u64; 8]) -> Result<(), AgentRunError> {
    if reply[0] != 2 || reply[4] > 2 || reply[5] > 2 || (reply[5] != 2 && reply[6] != 0) {
        return Err(AgentRunError::NativeBoundary);
    }
    let deadline_reason = if input[5] <= input[6] { 2 } else { 1 };
    let unchanged = reply[2..7] == [input[2], input[3], 0, 0, 0];
    let incremented = input[3].checked_add(1) == Some(reply[3]);
    let ack = input[6].checked_add(super::CANCEL_ACK_TIMEOUT_MS);
    let ack_expired = input[2] == 3 && input[7] == 1 && input[8] <= input[6];
    let patch = match (input[2], reply[2], reply[4], reply[5]) {
        (0 | 1, 4, 1 | 2, 0) => reply[4] == deadline_reason,
        (2, 3, 1 | 2, 2) => reply[4] == deadline_reason && ack == Some(reply[6]),
        (2, 3, 1 | 2, 0) => reply[4] == deadline_reason && reply[1] == 6 && ack.is_none(),
        (3, 7, 0, 1) => ack_expired,
        _ => false,
    };
    let valid = match reply[1] {
        0 => {
            patch
                && incremented
                && matches!(
                    (reply[2], reply[4], reply[7]),
                    (4, 1, 0) | (4, 2, 2) | (3, 1 | 2, 1) | (7, 0, 2)
                )
        }
        1 => unchanged && !ack_expired && matches!((input[2], reply[7]), (3, 1) | (4..=7, 2)),
        6 => {
            patch
                && reply[3] == input[3]
                && reply[7] == 3
                && (input[3] == u64::MAX || (input[2] == 2 && ack.is_none()))
        }
        _ => false,
    };
    if !valid {
        return Err(AgentRunError::NativeBoundary);
    }
    Ok(())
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

#[cfg(test)]
#[path = "lane_b_drain_native_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "lane_b_indeterminate_native_tests.rs"]
mod indeterminate_tests;
