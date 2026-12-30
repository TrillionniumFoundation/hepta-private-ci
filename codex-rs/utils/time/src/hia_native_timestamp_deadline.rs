//! Transfer the complete standard-duration deadline decision to native HIA.
//! Calendar presentation and serialization retain the existing Timestamp type.

use super::Timestamp;

const FRAME_BYTES: usize = 64;
const MINIMUM_SECONDS: i64 = -8_334_601_228_800;
const MAXIMUM_SECONDS: i64 = 8_210_266_876_799;

#[derive(Debug, Eq, PartialEq)]
enum ReplyError {
    Extent,
    Schema,
    RequestEcho,
    Decision,
    Timestamp,
}

pub(super) fn expires_after(value: Timestamp, duration: std::time::Duration) -> Option<Timestamp> {
    let words = [
        1,
        value.seconds as u64,
        u64::from(value.nanoseconds),
        duration.as_secs(),
        u64::from(duration.subsec_nanos()),
        0,
        0,
        0,
    ];
    let mut request = [0_u8; FRAME_BYTES];
    for (slot, word) in request.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut reply = [0_u8; FRAME_BYTES];
    let written = codex_utils_hia_native::timestamp_deadline(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA timestamp deadline ABI failed: {error}"));
    admit(&words, &reply, written)
        .unwrap_or_else(|error| panic!("HIA timestamp deadline reply failed: {error:?}"))
        .map(|(seconds, nanoseconds)| Timestamp {
            seconds,
            nanoseconds,
        })
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("complete timestamp deadline reply word")),
    )
}

fn admit(
    request: &[u64; 8],
    reply: &[u8],
    written: u32,
) -> Result<Option<(i64, u32)>, ReplyError> {
    if written as usize != FRAME_BYTES || reply.len() != FRAME_BYTES {
        return Err(ReplyError::Extent);
    }
    if word(reply, 0) != 1 {
        return Err(ReplyError::Schema);
    }
    for (index, expected) in request[1..5].iter().enumerate() {
        if word(reply, 32 + index * 8) != *expected {
            return Err(ReplyError::RequestEcho);
        }
    }
    let present = word(reply, 8);
    let seconds_bits = word(reply, 16);
    let nanoseconds = word(reply, 24);
    if present == 0 {
        if seconds_bits != 0 || nanoseconds != 0 {
            return Err(ReplyError::Decision);
        }
        return Ok(None);
    }
    if present != 1 {
        return Err(ReplyError::Decision);
    }
    let seconds = seconds_bits as i64;
    if !(MINIMUM_SECONDS..=MAXIMUM_SECONDS).contains(&seconds)
        || nanoseconds >= 2_000_000_000
        || (nanoseconds >= 1_000_000_000 && seconds.rem_euclid(60) != 59)
    {
        return Err(ReplyError::Timestamp);
    }
    let nanoseconds = u32::try_from(nanoseconds).map_err(|_| ReplyError::Timestamp)?;
    Ok(Some((seconds, nanoseconds)))
}

#[cfg(test)]
#[path = "hia_native_timestamp_deadline_tests.rs"]
mod tests;
