//! Transfer the complete signed Timestamp arithmetic decisions to native HIA.

use super::Timestamp;
use time::Duration;

const REQUEST_BYTES: usize = 64;
const REPLY_BYTES: usize = 72;
const MINIMUM_SECONDS: i64 = -8_334_601_228_800;
const MAXIMUM_SECONDS: i64 = 8_210_266_876_799;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum Operation {
    Add = 1,
    Subtract = 2,
    Difference = 3,
}

#[derive(Debug, Eq, PartialEq)]
enum ReplyError {
    Extent,
    Schema,
    Operation,
    RequestEcho,
    Decision,
    Timestamp,
    Duration,
}

pub(super) fn checked_add(value: Timestamp, duration: Duration) -> Option<Timestamp> {
    adjust(value, duration, Operation::Add)
}

pub(super) fn checked_sub(value: Timestamp, duration: Duration) -> Option<Timestamp> {
    adjust(value, duration, Operation::Subtract)
}

fn adjust(value: Timestamp, duration: Duration, operation: Operation) -> Option<Timestamp> {
    invoke(
        value,
        duration.whole_seconds(),
        i64::from(duration.subsec_nanoseconds()) as u64,
        operation,
    )
    .map(|(seconds, nanoseconds)| Timestamp {
        seconds,
        nanoseconds: u32::try_from(nanoseconds)
            .unwrap_or_else(|_| unreachable!("admitted Timestamp fraction")),
    })
}

pub(super) fn signed_duration_since(value: Timestamp, earlier: Timestamp) -> Duration {
    let (seconds, fraction) = invoke(
        value,
        earlier.seconds,
        u64::from(earlier.nanoseconds),
        Operation::Difference,
    )
    .unwrap_or_else(|| unreachable!("admitted Timestamp difference is present"));
    Duration::new(
        seconds,
        i32::try_from(fraction)
            .unwrap_or_else(|_| unreachable!("admitted signed Duration fraction")),
    )
}

fn invoke(
    value: Timestamp,
    right_seconds: i64,
    right_fraction: u64,
    operation: Operation,
) -> Option<(i64, i64)> {
    let words = [
        1,
        operation as u64,
        value.seconds as u64,
        u64::from(value.nanoseconds),
        right_seconds as u64,
        right_fraction,
        0,
        0,
    ];
    let mut request = [0_u8; REQUEST_BYTES];
    for (slot, word) in request.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut reply = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::timestamp_arithmetic(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA timestamp arithmetic ABI failed: {error}"));
    admit(operation, &words, &reply, written)
        .unwrap_or_else(|error| panic!("HIA timestamp arithmetic reply failed: {error:?}"))
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("complete timestamp arithmetic reply word")),
    )
}

fn admit(
    operation: Operation,
    request: &[u64; 8],
    reply: &[u8],
    written: u32,
) -> Result<Option<(i64, i64)>, ReplyError> {
    if written as usize != REPLY_BYTES || reply.len() != REPLY_BYTES {
        return Err(ReplyError::Extent);
    }
    if word(reply, 0) != 1 {
        return Err(ReplyError::Schema);
    }
    if word(reply, 8) != operation as u64 || request[1] != operation as u64 {
        return Err(ReplyError::Operation);
    }
    for (index, expected) in request[2..6].iter().enumerate() {
        if word(reply, 40 + index * 8) != *expected {
            return Err(ReplyError::RequestEcho);
        }
    }
    let present = word(reply, 16);
    let seconds = word(reply, 24) as i64;
    let fraction = word(reply, 32) as i64;
    if present == 0 {
        if operation == Operation::Difference || seconds != 0 || fraction != 0 {
            return Err(ReplyError::Decision);
        }
        return Ok(None);
    }
    if present != 1 {
        return Err(ReplyError::Decision);
    }
    match operation {
        Operation::Add | Operation::Subtract => {
            if !(MINIMUM_SECONDS..=MAXIMUM_SECONDS).contains(&seconds)
                || !(0..2_000_000_000).contains(&fraction)
                || (fraction >= 1_000_000_000 && seconds.rem_euclid(60) != 59)
            {
                return Err(ReplyError::Timestamp);
            }
        }
        Operation::Difference => {
            if !(-999_999_999..=999_999_999).contains(&fraction)
                || (seconds > 0 && fraction < 0)
                || (seconds < 0 && fraction > 0)
            {
                return Err(ReplyError::Duration);
            }
        }
    }
    Ok(Some((seconds, fraction)))
}

#[cfg(test)]
#[path = "hia_native_timestamp_arithmetic_tests.rs"]
mod tests;
