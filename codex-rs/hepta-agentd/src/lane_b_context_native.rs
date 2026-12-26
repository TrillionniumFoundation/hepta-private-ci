use super::AgentRunError;
use super::ContextAttachment;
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

pub(super) fn attach_context(
    record: &mut RunRecord,
    now_ms: u64,
    expected_revision: u64,
    attachment: ContextAttachment,
) -> Result<bool, AgentRunError> {
    apply(
        record,
        now_ms,
        expected_revision,
        attachment,
        codex_utils_hia_native::agent_run_context,
    )
}

fn apply(
    record: &mut RunRecord,
    now_ms: u64,
    expected_revision: u64,
    attachment: ContextAttachment,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<bool, AgentRunError> {
    // These are the original eight field equalities. The owner still validates
    // the attachment and performs run-map lookup before this pure-state seam.
    let comparisons = [
        attachment.request_digest == record.snapshot.request_digest,
        attachment.objective_digest == record.snapshot.objective_digest,
        attachment.body_digest == record.snapshot.body_digest,
        attachment.artifact_set_digest == record.snapshot.artifact_set_digest,
        attachment.authority_epoch == record.snapshot.authority_epoch,
        attachment.generation == record.snapshot.generation,
        attachment.fence_digest == record.snapshot.fence_digest,
        attachment.deadline_ms == record.snapshot.deadline_ms,
    ];
    let mut matches = 0_u64;
    for (index, equal) in comparisons.into_iter().enumerate() {
        matches |= u64::from(equal) << index;
    }
    let request = [
        1,
        phase_code(record.phase),
        record.revision,
        expected_revision,
        record.snapshot.deadline_ms,
        now_ms,
        matches,
        u64::from(record.context_digest.as_deref() == Some(attachment.context_digest.as_str())),
        u64::from(
            record.compilation_receipt_digest.as_deref()
                == Some(attachment.compilation_receipt_digest.as_str()),
        ),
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
    if written != 160 || output[64..] != input {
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
    if reply[4] == 1 {
        // The frozen Rust method writes both context fields and phase before
        // its checked revision increment. Preserve those writes on overflow.
        record.context_digest = Some(attachment.context_digest);
        record.compilation_receipt_digest = Some(attachment.compilation_receipt_digest);
        record.phase = RunPhase::ContextAttached;
        record.revision = reply[3];
    }
    match reply[1] {
        0 => Ok(false),
        1 => Ok(true),
        2 => Err(AgentRunError::MixedSnapshot),
        3 => Err(AgentRunError::StaleRevision),
        4 => Err(AgentRunError::DeadlineElapsed),
        5 => Err(AgentRunError::InvalidTransition),
        6 => Err(AgentRunError::ArithmeticOverflow),
        _ => Err(AgentRunError::NativeBoundary),
    }
}

fn validate_reply(request: &[u64; 12], reply: &[u64; 8]) -> Result<(), AgentRunError> {
    if reply[0] != 1 || reply[1] > 6 || reply[4] > 1 || reply[5..] != [0, 0, 0] {
        return Err(AgentRunError::NativeBoundary);
    }
    let same_snapshot = request[6] == 255;
    let idempotent = request[1] == 1 && request[7] == 1 && request[8] == 1;
    let same_revision = request[2] == request[3];
    let live = request[4] > request[5];
    let admitted = request[1] == 0;
    let changed = matches!(reply[1], 0 | 6);
    let permitted = match reply[1] {
        0 | 6 => same_snapshot && !idempotent && same_revision && live && admitted,
        1 => same_snapshot && idempotent,
        2 => !same_snapshot,
        3 => same_snapshot && !idempotent && !same_revision,
        4 => same_snapshot && !idempotent && same_revision && !live,
        5 => same_snapshot && !idempotent && same_revision && live && !admitted,
        _ => false,
    };
    if !permitted {
        return Err(AgentRunError::NativeBoundary);
    }
    if !changed {
        if reply[2..5] != [request[1], request[2], 0] {
            return Err(AgentRunError::NativeBoundary);
        }
        return Ok(());
    }
    let valid_revision = if reply[1] == 0 {
        request[2].checked_add(1) == Some(reply[3])
    } else {
        request[2] == u64::MAX && reply[3] == request[2]
    };
    if reply[2] != 1 || reply[4] != 1 || !valid_revision {
        return Err(AgentRunError::NativeBoundary);
    }
    Ok(())
}

#[cfg(test)]
#[path = "lane_b_context_native_tests.rs"]
mod tests;
