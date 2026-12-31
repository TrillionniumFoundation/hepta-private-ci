use super::EventBuffer;
use crate::AgentdError;
use crate::EventBatch;

const HEADER_BYTES: usize = 64;
const GUARD_BYTES: usize = 17;
const GUARD: u8 = 0xa5;

pub(super) fn batch(
    buffer: &EventBuffer,
    after_cursor: u64,
    limit: usize,
) -> Result<EventBatch, AgentdError> {
    batch_with(
        buffer,
        after_cursor,
        limit,
        codex_utils_hia_native::event_buffer_batch,
    )
}

fn boundary_error() -> AgentdError {
    AgentdError::Protocol("native event batch returned an invalid frame".to_string())
}

fn batch_with(
    buffer: &EventBuffer,
    after_cursor: u64,
    limit: usize,
    invoke: impl FnOnce(
        &[u8],
        &mut [u8],
        &mut [u8],
    ) -> Result<u32, codex_utils_hia_native::NativeAbiError>,
) -> Result<EventBatch, AgentdError> {
    if buffer.events.len() > 4_096 {
        return Err(boundary_error());
    }
    let request = [
        1,
        buffer.next_cursor,
        after_cursor,
        u64::try_from(limit).map_err(|_| boundary_error())?,
        buffer.events.len() as u64,
        0,
        0,
        0,
    ];
    let mut input = Vec::with_capacity(HEADER_BYTES + buffer.events.len() * 8);
    for word in request {
        input.extend_from_slice(&word.to_le_bytes());
    }
    for event in &buffer.events {
        input.extend_from_slice(&event.cursor.to_le_bytes());
    }
    let capacity = HEADER_BYTES + buffer.events.len() * 8 + input.len() + GUARD_BYTES;
    let mut output = vec![GUARD; capacity];
    let written = invoke(&input, &mut output, &mut [])
        .map_err(|error| AgentdError::Protocol(format!("native event batch: {error}")))?;
    let written = usize::try_from(written).map_err(|_| boundary_error())?;
    if written < HEADER_BYTES + input.len()
        || written > capacity - GUARD_BYTES
        || output[written..].iter().any(|byte| *byte != GUARD)
    {
        return Err(boundary_error());
    }
    let mut reply = [0_u64; 8];
    for (word, chunk) in reply.iter_mut().zip(output[..HEADER_BYTES].chunks_exact(8)) {
        *word = u64::from_le_bytes(chunk.try_into().map_err(|_| boundary_error())?);
    }
    let selected = usize::try_from(reply[5]).map_err(|_| boundary_error())?;
    if reply[0] != 1
        || reply[1] > 1
        || reply[4] != buffer.next_cursor.saturating_sub(1)
        || reply[6..] != [0, 0]
        || selected > buffer.events.len().min(limit)
    {
        return Err(boundary_error());
    }
    let echo_at = HEADER_BYTES + selected * 8;
    if written != echo_at + input.len() || output[echo_at..written] != input {
        return Err(boundary_error());
    }
    let oldest = buffer
        .events
        .front()
        .map_or(buffer.next_cursor, |event| event.cursor);
    let gap = reply[1] == 1;
    if gap != (after_cursor.saturating_add(1) < oldest)
        || reply[2]
            != if gap {
                oldest.saturating_sub(1)
            } else {
                after_cursor
            }
    {
        return Err(boundary_error());
    }
    let mut events = Vec::with_capacity(selected);
    let mut unchecked_from = 0;
    for chunk in output[HEADER_BYTES..echo_at].chunks_exact(8) {
        let word = u64::from_le_bytes(chunk.try_into().map_err(|_| boundary_error())?);
        let index = usize::try_from(word).map_err(|_| boundary_error())?;
        if index >= buffer.events.len()
            || index < unchecked_from
            || buffer.events[index].cursor <= reply[2]
            || buffer
                .events
                .range(unchecked_from..index)
                .any(|event| event.cursor > reply[2])
        {
            return Err(boundary_error());
        }
        events.push(buffer.events[index].clone());
        unchecked_from = index + 1;
    }
    if (selected < limit
        && buffer
            .events
            .range(unchecked_from..)
            .any(|event| event.cursor > reply[2]))
        || reply[3] != events.last().map_or(reply[2], |event| event.cursor)
    {
        return Err(boundary_error());
    }
    Ok(EventBatch {
        events,
        gap,
        next_cursor: reply[3],
        latest_cursor: reply[4],
    })
}

#[cfg(test)]
#[path = "event_buffer_native_tests.rs"]
mod tests;
