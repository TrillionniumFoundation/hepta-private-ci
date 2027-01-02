//! Construct a Timestamp through the locked HIA range and leap-second decision.

use super::Timestamp;

const REQUEST_BYTES: usize = 32;
const RESPONSE_BYTES: usize = 48;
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

pub(super) fn from_timestamp(seconds: i64, nanoseconds: u32) -> Option<Timestamp> {
    let words = [1, seconds as u64, u64::from(nanoseconds), 0];
    let mut request = [0_u8; REQUEST_BYTES];
    for (slot, word) in request.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut reply = [0_u8; RESPONSE_BYTES];
    let written = codex_utils_hia_native::timestamp_validation(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA timestamp construction ABI failed: {error}"));
    admit(&words, &reply, written)
        .unwrap_or_else(|error| panic!("HIA timestamp construction reply failed: {error:?}"))
        .map(|(seconds, nanoseconds)| Timestamp {
            seconds,
            nanoseconds,
        })
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("complete timestamp construction reply word")),
    )
}

fn admit(request: &[u64; 4], reply: &[u8], written: u32) -> Result<Option<(i64, u32)>, ReplyError> {
    if written as usize != RESPONSE_BYTES || reply.len() != RESPONSE_BYTES {
        return Err(ReplyError::Extent);
    }
    if word(reply, 0) != 1 {
        return Err(ReplyError::Schema);
    }
    if word(reply, 32) != request[1] || word(reply, 40) != request[2] {
        return Err(ReplyError::RequestEcho);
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
    if seconds_bits != request[1]
        || nanoseconds != request[2]
        || !(MINIMUM_SECONDS..=MAXIMUM_SECONDS).contains(&seconds)
        || nanoseconds >= 2_000_000_000
        || (nanoseconds >= 1_000_000_000 && seconds.rem_euclid(60) != 59)
    {
        return Err(ReplyError::Timestamp);
    }
    let nanoseconds = u32::try_from(nanoseconds).map_err(|_| ReplyError::Timestamp)?;
    Ok(Some((seconds, nanoseconds)))
}

#[cfg(test)]
#[path = "hia_native_timestamp_validation_tests.rs"]
mod tests;
