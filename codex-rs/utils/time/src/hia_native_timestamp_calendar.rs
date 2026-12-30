//! Construct a UTC timestamp through the locked HIA calendar protocol.

use super::Timestamp;

const REQUEST_BYTES: usize = 80;
const RESPONSE_BYTES: usize = 96;
const OUTPUT_BYTES: usize = RESPONSE_BYTES + 16;
const CANARY: u8 = 0xa5;
const MINIMUM_SECONDS: i64 = -8_334_601_228_800;
const MAXIMUM_SECONDS: i64 = 8_210_266_876_799;

#[derive(Debug, Eq, PartialEq)]
enum ReplyError {
    Extent,
    Tail,
    Schema,
    RequestEcho,
    Decision,
    Timestamp,
}

pub(super) fn from_ymd_hms(
    year: i32,
    month: u32,
    day: u32,
    hour: u32,
    minute: u32,
    second: u32,
) -> Option<Timestamp> {
    let words = [
        1,
        1,
        i64::from(year) as u64,
        u64::from(month),
        u64::from(day),
        u64::from(hour),
        u64::from(minute),
        u64::from(second),
        0,
        0,
    ];
    let mut request = [0_u8; REQUEST_BYTES];
    for (slot, word) in request.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut reply = [CANARY; OUTPUT_BYTES];
    let written = codex_utils_hia_native::timestamp_calendar(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA calendar construction ABI failed: {error}"));
    admit(&words, &reply, written)
        .unwrap_or_else(|error| panic!("HIA calendar construction reply failed: {error:?}"))
        .map(|seconds| Timestamp {
            seconds,
            nanoseconds: 0,
        })
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("complete calendar construction reply word")),
    )
}

fn admit(request: &[u64; 10], reply: &[u8], written: u32) -> Result<Option<i64>, ReplyError> {
    if written as usize != RESPONSE_BYTES || reply.len() != OUTPUT_BYTES {
        return Err(ReplyError::Extent);
    }
    if reply[RESPONSE_BYTES..].iter().any(|byte| *byte != CANARY) {
        return Err(ReplyError::Tail);
    }
    if word(reply, 0) != 1 || word(reply, 8) != 1 || word(reply, 88) != 0 {
        return Err(ReplyError::Schema);
    }
    for (index, expected) in request.iter().enumerate().take(8).skip(2) {
        if word(reply, index * 8) != *expected {
            return Err(ReplyError::RequestEcho);
        }
    }
    let present = word(reply, 64);
    let seconds_bits = word(reply, 72);
    let nanoseconds = word(reply, 80);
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
    if !(MINIMUM_SECONDS..=MAXIMUM_SECONDS).contains(&seconds) || nanoseconds != 0 {
        return Err(ReplyError::Timestamp);
    }
    Ok(Some(seconds))
}

#[cfg(test)]
#[path = "hia_native_timestamp_calendar_tests.rs"]
mod tests;
