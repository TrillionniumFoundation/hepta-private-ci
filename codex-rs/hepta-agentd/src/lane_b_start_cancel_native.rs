use super::AgentRunCoordinator;
use super::AgentRunError;
use super::CancellationDisposition;
use super::DEADLINE_CANCEL_REASON;
use super::RunPhase;
use super::RunRecord;
use super::RunSnapshot;

const INPUT_BYTES: usize = 1_152;
const OUTPUT_BYTES: usize = 1_216;

pub(super) fn start(
    owner: &AgentRunCoordinator,
    snapshot: &RunSnapshot,
) -> Result<bool, AgentRunError> {
    start_with(
        owner,
        snapshot,
        codex_utils_hia_native::agent_run_start_cancel,
    )
}

fn start_with(
    owner: &AgentRunCoordinator,
    snapshot: &RunSnapshot,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<bool, AgentRunError> {
    let current = owner.runs.get(&snapshot.run_id);
    let header = [
        1,
        0,
        u64::from(current.is_some()),
        u64::from(owner.accepting_runs),
        owner.active_run_count() as u64,
        owner.max_active_runs as u64,
        owner.runs.len() as u64,
        0,
    ];
    let mut input = [0_u8; INPUT_BYTES];
    put_words(&mut input[..64], &header);
    encode_snapshot(&mut input[64..544], snapshot)?;
    if let Some(current) = current {
        encode_snapshot(&mut input[544..1_024], &current.snapshot)?;
    }
    let reply = invoke_reply(&input, invoke)?;
    if reply[2..] != [0; 6] {
        return Err(AgentRunError::NativeBoundary);
    }
    // These are response-shape constraints. Snapshot equality and the ordered
    // admission decision are executed by HIA over both complete byte frames.
    let permitted = match reply[1] {
        0 => header[2] == 0 && header[3] == 1 && header[4] < header[5] && header[6] < 1_024,
        1 | 2 => header[2] == 1,
        3 => header[2] == 0 && header[3] == 0,
        4 => header[2] == 0 && header[3] == 1 && (header[4] >= header[5] || header[6] >= 1_024),
        _ => false,
    };
    if !permitted {
        return Err(AgentRunError::NativeBoundary);
    }
    match reply[1] {
        0 => Ok(false),
        1 => Ok(true),
        2 => Err(AgentRunError::Conflict),
        3 => Err(AgentRunError::AdmissionClosed),
        4 => Err(AgentRunError::CapacityExceeded),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn encode_snapshot(output: &mut [u8], snapshot: &RunSnapshot) -> Result<(), AgentRunError> {
    let identity = snapshot.run_id.as_bytes();
    if identity.is_empty() || identity.len() > 128 {
        return Err(AgentRunError::NativeBoundary);
    }
    output[..8].copy_from_slice(&(identity.len() as u64).to_le_bytes());
    output[8..8 + identity.len()].copy_from_slice(identity);
    for (chunk, digest) in output[136..456].chunks_exact_mut(64).zip([
        &snapshot.request_digest,
        &snapshot.objective_digest,
        &snapshot.body_digest,
        &snapshot.artifact_set_digest,
        &snapshot.fence_digest,
    ]) {
        if digest.len() != 64 {
            return Err(AgentRunError::NativeBoundary);
        }
        chunk.copy_from_slice(digest.as_bytes());
    }
    put_words(
        &mut output[456..],
        &[
            snapshot.authority_epoch,
            snapshot.generation,
            snapshot.deadline_ms,
        ],
    );
    Ok(())
}

pub(super) fn cancel(
    record: &mut RunRecord,
    now_ms: u64,
    expected_revision: u64,
    reason: &str,
) -> Result<(CancellationDisposition, bool), AgentRunError> {
    cancel_with(
        record,
        now_ms,
        expected_revision,
        reason,
        codex_utils_hia_native::agent_run_start_cancel,
    )
}

fn cancel_with(
    record: &mut RunRecord,
    now_ms: u64,
    expected_revision: u64,
    reason: &str,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<(CancellationDisposition, bool), AgentRunError> {
    let old_reason = record.cancel_reason.as_deref().unwrap_or_default();
    if old_reason.len() > 512 || reason.is_empty() || reason.len() > 512 {
        return Err(AgentRunError::NativeBoundary);
    }
    let header = [
        1,
        1,
        phase_code(record.phase),
        record.revision,
        expected_revision,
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
    put_words(&mut input[..128], &header);
    input[128..128 + old_reason.len()].copy_from_slice(old_reason.as_bytes());
    input[640..640 + reason.len()].copy_from_slice(reason.as_bytes());
    let reply = invoke_reply(&input, invoke)?;
    validate_cancel_reply(&header, &reply)?;
    let next_phase = phase(reply[2])?;
    let disposition = match reply[7] {
        0 => Some(CancellationDisposition::CancelledBeforeDispatch),
        1 => Some(CancellationDisposition::CancellingAfterDispatch),
        2 => Some(CancellationDisposition::AlreadyTerminal),
        3 => None,
        _ => return Err(AgentRunError::NativeBoundary),
    };
    // Valid domain errors retain the original partial mutations, including an
    // acknowledgement expiry that changes state before InvalidTransition.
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
        0 | 1 => disposition
            .map(|value| (value, reply[1] == 1))
            .ok_or(AgentRunError::NativeBoundary),
        2 => Err(AgentRunError::StaleRevision),
        3 => Err(AgentRunError::Conflict),
        4 => Err(AgentRunError::InvalidTransition),
        5 => Err(AgentRunError::TerminalObservationRequired),
        6 => Err(AgentRunError::ArithmeticOverflow),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn validate_cancel_reply(input: &[u64; 16], reply: &[u64; 8]) -> Result<(), AgentRunError> {
    if reply[1] > 6 || reply[4] > 2 || reply[5] > 2 || (reply[5] != 2 && reply[6] != 0) {
        return Err(AgentRunError::NativeBoundary);
    }
    phase(reply[2])?;
    if (reply[1] == 2) != (input[3] != input[4]) {
        return Err(AgentRunError::NativeBoundary);
    }
    let deadline_reason = if input[5] <= input[6] { 2 } else { 1 };
    let unchanged = reply[2..7] == [input[2], input[3], 0, 0, 0];
    let incremented = input[3].checked_add(1) == Some(reply[3]);
    let ack = input[6].checked_add(super::CANCEL_ACK_TIMEOUT_MS);
    let patch = match (input[2], reply[2], reply[4], reply[5]) {
        (0 | 1, 4, 1 | 2, 0) => reply[4] == deadline_reason,
        (2, 3, 1 | 2, 2) => reply[4] == deadline_reason && ack == Some(reply[6]),
        (2, 3, 1 | 2, 0) => reply[4] == deadline_reason && reply[1] == 6 && ack.is_none(),
        (3, 7, 0, 1) => input[7] == 1 && input[8] <= input[6],
        _ => false,
    };
    let valid = match reply[1] {
        0 => {
            patch
                && incremented
                && matches!(
                    (reply[2], reply[4], reply[7]),
                    (4, 1, 0) | (4, 2, 2) | (3, 1 | 2, 1)
                )
        }
        1 => unchanged && matches!((input[2], reply[7]), (3, 1) | (4..=6, 2)),
        2 => unchanged && reply[7] == 3,
        3 => unchanged && reply[7] == 3 && input[2] == 3,
        5 => unchanged && reply[7] == 3 && input[2] == 7,
        4 => patch && incremented && reply[2] == 7 && reply[7] == 3,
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

fn put_words(output: &mut [u8], words: &[u64]) {
    for (chunk, word) in output.chunks_exact_mut(8).zip(words) {
        chunk.copy_from_slice(&word.to_le_bytes());
    }
}

fn invoke_reply(
    input: &[u8; INPUT_BYTES],
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<[u64; 8], AgentRunError> {
    let mut output = [0_u8; OUTPUT_BYTES];
    let written = invoke(input, &mut output, &mut []).map_err(|_| AgentRunError::NativeBoundary)?;
    if written != OUTPUT_BYTES as u32 || output[64..] != *input {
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
    if reply[0] != 1 {
        return Err(AgentRunError::NativeBoundary);
    }
    Ok(reply)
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
#[path = "lane_b_start_cancel_native_tests.rs"]
mod tests;
