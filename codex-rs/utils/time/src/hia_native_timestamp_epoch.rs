//! Move epoch and clock numeric conversions into the fixed native HIA module.

use super::Timestamp;
use std::time::SystemTime;
use time::Duration;

const REQUEST_BYTES: usize = 64;
const REPLY_BYTES: usize = 72;
const MINIMUM_SECONDS: i64 = -8_334_601_228_800;
const MAXIMUM_SECONDS: i64 = 8_210_266_876_799;
const MAXIMUM_DURATION_SECONDS: u64 = 9_223_372_036_854_775;
const MAXIMUM_DURATION_NANOS: u64 = 807_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum Operation {
    FromMillis = 1,
    Millis = 2,
    Nanos = 3,
    Duration = 4,
    FromClock = 5,
    ToClock = 6,
}

#[derive(Clone, Copy)]
#[repr(u64)]
enum ClockDirection {
    AtOrAfterEpoch = 0,
    BeforeEpoch = 1,
}

#[derive(Debug, Eq, PartialEq)]
enum ReplyError {
    Extent,
    Schema,
    Operation,
    RequestEcho,
    Decision,
    Timestamp,
    Scalar,
    Duration,
    Clock,
}

pub(super) fn from_timestamp_millis(milliseconds: i64) -> Option<Timestamp> {
    invoke(Operation::FromMillis, [milliseconds as u64, 0, 0]).map(timestamp_result)
}

pub(super) fn timestamp_millis(value: Timestamp) -> i64 {
    invoke(
        Operation::Millis,
        [value.seconds as u64, u64::from(value.nanoseconds), 0],
    )
    .unwrap_or_else(|| unreachable!("admitted timestamp millisecond reading is present"))[0]
        as i64
}

pub(super) fn timestamp_nanos_opt(value: Timestamp) -> Option<i64> {
    invoke(
        Operation::Nanos,
        [value.seconds as u64, u64::from(value.nanoseconds), 0],
    )
    .map(|result| result[0] as i64)
}

pub(super) fn duration_from_std(value: std::time::Duration) -> Option<Duration> {
    invoke(
        Operation::Duration,
        [value.as_secs(), u64::from(value.subsec_nanos()), 0],
    )
    .map(|[seconds, nanos, _]| {
        Duration::new(
            i64::try_from(seconds).unwrap_or_else(|_| unreachable!("admitted Duration seconds")),
            i32::try_from(nanos).unwrap_or_else(|_| unreachable!("admitted Duration nanoseconds")),
        )
    })
}

pub(super) fn from_system_time(value: SystemTime) -> Option<Timestamp> {
    let (direction, duration) = match value.duration_since(SystemTime::UNIX_EPOCH) {
        Ok(duration) => (ClockDirection::AtOrAfterEpoch, duration),
        Err(error) => (ClockDirection::BeforeEpoch, error.duration()),
    };
    invoke(
        Operation::FromClock,
        [
            direction as u64,
            duration.as_secs(),
            u64::from(duration.subsec_nanos()),
        ],
    )
    .map(timestamp_result)
}

pub(super) fn to_system_time(value: Timestamp) -> Option<SystemTime> {
    let [direction, seconds, nanos] = invoke(
        Operation::ToClock,
        [value.seconds as u64, u64::from(value.nanoseconds), 0],
    )
    .unwrap_or_else(|| unreachable!("admitted timestamp clock parts are present"));
    let duration = std::time::Duration::new(
        seconds,
        u32::try_from(nanos).unwrap_or_else(|_| unreachable!("admitted clock fraction")),
    );
    if direction == ClockDirection::BeforeEpoch as u64 {
        SystemTime::UNIX_EPOCH.checked_sub(duration)
    } else {
        SystemTime::UNIX_EPOCH.checked_add(duration)
    }
}

fn timestamp_result([seconds, nanos, _]: [u64; 3]) -> Timestamp {
    Timestamp {
        seconds: seconds as i64,
        nanoseconds: u32::try_from(nanos)
            .unwrap_or_else(|_| unreachable!("admitted Timestamp fraction")),
    }
}

fn invoke(operation: Operation, operands: [u64; 3]) -> Option<[u64; 3]> {
    let words = [
        1,
        operation as u64,
        operands[0],
        operands[1],
        operands[2],
        0,
        0,
        0,
    ];
    let mut request = [0_u8; REQUEST_BYTES];
    for (slot, word) in request.chunks_exact_mut(/*chunk_size*/ 8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut reply = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::timestamp_epoch(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA timestamp epoch ABI failed: {error}"));
    admit(operation, &words, &reply, written)
        .unwrap_or_else(|error| panic!("HIA timestamp epoch reply failed: {error:?}"))
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("complete timestamp epoch reply word")),
    )
}

fn admit(
    operation: Operation,
    request: &[u64; 8],
    reply: &[u8],
    written: u32,
) -> Result<Option<[u64; 3]>, ReplyError> {
    if written as usize != REPLY_BYTES || reply.len() != REPLY_BYTES {
        return Err(ReplyError::Extent);
    }
    if word(reply, /*at*/ 0) != 1 {
        return Err(ReplyError::Schema);
    }
    if word(reply, /*at*/ 8) != operation as u64 || request[1] != operation as u64 {
        return Err(ReplyError::Operation);
    }
    for (index, expected) in request[2..5].iter().enumerate() {
        if word(reply, 48 + index * 8) != *expected {
            return Err(ReplyError::RequestEcho);
        }
    }
    let present = word(reply, /*at*/ 16);
    let result = [
        word(reply, /*at*/ 24),
        word(reply, /*at*/ 32),
        word(reply, /*at*/ 40),
    ];
    if present == 0 {
        if matches!(operation, Operation::Millis | Operation::ToClock) || result != [0; 3] {
            return Err(ReplyError::Decision);
        }
        return Ok(None);
    }
    if present != 1 {
        return Err(ReplyError::Decision);
    }
    let [a, b, c] = result;
    match operation {
        Operation::FromMillis | Operation::FromClock => {
            if !(MINIMUM_SECONDS..=MAXIMUM_SECONDS).contains(&(a as i64))
                || b >= 1_000_000_000
                || c != 0
            {
                return Err(ReplyError::Timestamp);
            }
        }
        Operation::Millis | Operation::Nanos => {
            if b != 0 || c != 0 {
                return Err(ReplyError::Scalar);
            }
        }
        Operation::Duration => {
            if a > MAXIMUM_DURATION_SECONDS
                || (a == MAXIMUM_DURATION_SECONDS && b > MAXIMUM_DURATION_NANOS)
                || b >= 1_000_000_000
                || c != 0
            {
                return Err(ReplyError::Duration);
            }
        }
        Operation::ToClock => {
            let valid_magnitude = if a == ClockDirection::AtOrAfterEpoch as u64 {
                b <= (MAXIMUM_SECONDS as u64) + 1
            } else if a == ClockDirection::BeforeEpoch as u64 {
                b < MINIMUM_SECONDS.unsigned_abs()
                    || (b == MINIMUM_SECONDS.unsigned_abs() && c == 0)
            } else {
                false
            };
            if !valid_magnitude
                || c >= 1_000_000_000
                || (a == ClockDirection::BeforeEpoch as u64 && b == 0 && c == 0)
            {
                return Err(ReplyError::Clock);
            }
        }
    }
    Ok(Some(result))
}

#[cfg(test)]
#[path = "hia_native_timestamp_epoch_tests.rs"]
mod tests;
