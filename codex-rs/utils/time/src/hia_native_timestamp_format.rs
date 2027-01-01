//! Borrow the complete UTC/RFC/Display formatting decision from native HIA.
//!
//! This adapter encodes a fixed request and validates the returned frame and
//! text grammar. It never derives calendar fields or renders a substitute.

use super::SecondsFormat;
use super::Timestamp;
use super::UtcFormat;
use codex_utils_hia_native::NativeAbiError;

const REQUEST_BYTES: usize = 64;
const HEADER_BYTES: usize = 64;
const REPLY_BYTES: usize = 102;
const UNWRITTEN: u8 = 0xa5;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u64)]
enum Operation {
    Date = 1,
    Time = 2,
    DateTime = 3,
    DateTimeUtc = 4,
    DatePath = 5,
    Compact = 6,
    Filename = 7,
    Rfc3339 = 8,
    Display = 9,
}

#[derive(Debug, Eq, PartialEq)]
enum ReplyError {
    Extent,
    Schema,
    Operation,
    RequestEcho,
    Options,
    Tail,
    Ascii,
    Layout,
}

pub(super) fn format_utc(value: Timestamp, layout: UtcFormat) -> String {
    let operation = match layout {
        UtcFormat::Date => Operation::Date,
        UtcFormat::Time => Operation::Time,
        UtcFormat::DateTime => Operation::DateTime,
        UtcFormat::DateTimeUtc => Operation::DateTimeUtc,
        UtcFormat::DatePath => Operation::DatePath,
        UtcFormat::Compact => Operation::Compact,
        UtcFormat::Filename => Operation::Filename,
    };
    invoke(value, operation, 0, false)
}

pub(super) fn rfc3339(value: Timestamp, precision: SecondsFormat, use_z: bool) -> String {
    let precision = match precision {
        SecondsFormat::Secs => 0,
        SecondsFormat::Millis => 1,
        SecondsFormat::Micros => 2,
        SecondsFormat::Nanos => 3,
        SecondsFormat::AutoSi => 4,
    };
    invoke(value, Operation::Rfc3339, precision, use_z)
}

pub(super) fn display(value: Timestamp) -> String {
    invoke(value, Operation::Display, 0, false)
}

fn invoke(value: Timestamp, operation: Operation, precision: u64, use_z: bool) -> String {
    invoke_with(
        value,
        operation,
        precision,
        use_z,
        codex_utils_hia_native::timestamp_format,
    )
}

fn invoke_with(
    value: Timestamp,
    operation: Operation,
    precision: u64,
    use_z: bool,
    entry: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> String {
    let words = [
        1,
        operation as u64,
        value.seconds as u64,
        u64::from(value.nanoseconds),
        precision,
        u64::from(use_z),
        0,
        0,
    ];
    let mut request = [0_u8; REQUEST_BYTES];
    for (slot, word) in request.chunks_exact_mut(8).zip(words) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let mut reply = [UNWRITTEN; REPLY_BYTES];
    let written = entry(&request, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA timestamp formatting ABI failed: {error}"));
    admit(operation, &words, &reply, written)
        .unwrap_or_else(|error| panic!("HIA timestamp formatting reply failed: {error:?}"))
        .to_owned()
}

fn word(bytes: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(
        bytes[at..at + 8]
            .try_into()
            .unwrap_or_else(|_| unreachable!("complete timestamp formatting reply word")),
    )
}

fn admit<'a>(
    operation: Operation,
    request: &[u64; 8],
    reply: &'a [u8],
    written: u32,
) -> Result<&'a str, ReplyError> {
    let written = usize::try_from(written).map_err(|_| ReplyError::Extent)?;
    if reply.len() != REPLY_BYTES || !(HEADER_BYTES..=REPLY_BYTES).contains(&written) {
        return Err(ReplyError::Extent);
    }
    if request[0] != 1 || word(reply, 0) != 1 {
        return Err(ReplyError::Schema);
    }
    if request[1] != operation as u64 || word(reply, 8) != operation as u64 {
        return Err(ReplyError::Operation);
    }
    for (index, expected) in request[2..6].iter().enumerate() {
        if word(reply, 16 + index * 8) != *expected {
            return Err(ReplyError::RequestEcho);
        }
    }
    if request[6..] != [0, 0]
        || request[4] > 4
        || request[5] > 1
        || (operation != Operation::Rfc3339 && request[4..6] != [0, 0])
    {
        return Err(ReplyError::Options);
    }
    let payload_bytes = usize::try_from(word(reply, 48)).map_err(|_| ReplyError::Extent)?;
    let total_bytes = usize::try_from(word(reply, 56)).map_err(|_| ReplyError::Extent)?;
    if HEADER_BYTES.checked_add(payload_bytes) != Some(written) || total_bytes != written {
        return Err(ReplyError::Extent);
    }
    if reply[written..].iter().any(|byte| *byte != UNWRITTEN) {
        return Err(ReplyError::Tail);
    }
    let payload = &reply[HEADER_BYTES..written];
    if !payload.is_ascii() {
        return Err(ReplyError::Ascii);
    }
    admit_layout(operation, request, payload)?;
    std::str::from_utf8(payload).map_err(|_| ReplyError::Ascii)
}

// Determine only the declared fractional width. The digits and calendar
// decision remain the native result; no formatted expected string is built.
fn fractional_width(nanoseconds: u64, precision: u64) -> usize {
    let fraction = nanoseconds % 1_000_000_000;
    match precision {
        0 => 0,
        1 => 3,
        2 => 6,
        3 => 9,
        4 if fraction == 0 => 0,
        4 if fraction.is_multiple_of(1_000_000) => 3,
        4 if fraction.is_multiple_of(1_000) => 6,
        4 => 9,
        _ => unreachable!("admitted formatting precision"),
    }
}

fn admit_layout(
    operation: Operation,
    request: &[u64; 8],
    payload: &[u8],
) -> Result<(), ReplyError> {
    let fraction = match operation {
        Operation::Rfc3339 => fractional_width(request[3], request[4]),
        Operation::Display => fractional_width(request[3], 4),
        _ => 0,
    };
    let fraction_bytes = if fraction == 0 { 0 } else { fraction + 1 };
    let suffix: &[u8] = match operation {
        Operation::Rfc3339 if request[5] == 1 => b"Z",
        Operation::Rfc3339 => b"+00:00",
        Operation::DateTimeUtc | Operation::Display => b" UTC",
        Operation::Compact => b"Z",
        _ => b"",
    };
    if operation == Operation::Time {
        let mut cursor = Cursor::new(payload, 0);
        cursor.clock(Some(b':'), request[3] >= 1_000_000_000)?;
        return cursor.finish();
    }
    let fixed = match operation {
        Operation::Date | Operation::DatePath => 6,
        Operation::Compact => 11,
        Operation::DateTime
        | Operation::DateTimeUtc
        | Operation::Filename
        | Operation::Rfc3339
        | Operation::Display => 15,
        Operation::Time => unreachable!("time-only layout was admitted above"),
    };
    let year_bytes = payload
        .len()
        .checked_sub(fixed + fraction_bytes + suffix.len())
        .ok_or(ReplyError::Layout)?;
    admit_year(&payload[..year_bytes])?;
    let mut cursor = Cursor::new(payload, year_bytes);
    let date_separator = match operation {
        Operation::DatePath => Some(b'/'),
        Operation::Compact => None,
        _ => Some(b'-'),
    };
    if let Some(separator) = date_separator {
        cursor.literal(&[separator])?;
    }
    cursor.range_digits(2, 1, 12)?;
    if let Some(separator) = date_separator {
        cursor.literal(&[separator])?;
    }
    cursor.range_digits(2, 1, 31)?;
    if matches!(operation, Operation::Date | Operation::DatePath) {
        return cursor.finish();
    }
    let joiner = match operation {
        Operation::DateTime | Operation::DateTimeUtc | Operation::Display => b' ',
        _ => b'T',
    };
    cursor.literal(&[joiner])?;
    let clock_separator = match operation {
        Operation::Compact => None,
        Operation::Filename => Some(b'-'),
        _ => Some(b':'),
    };
    cursor.clock(clock_separator, request[3] >= 1_000_000_000)?;
    if fraction != 0 {
        cursor.literal(b".")?;
        cursor.digits(fraction)?;
    }
    cursor.literal(suffix)?;
    cursor.finish()
}

fn admit_year(bytes: &[u8]) -> Result<(), ReplyError> {
    let (sign, digits) = match bytes.first() {
        Some(b'-') => (-1, &bytes[1..]),
        Some(b'+') => (1, &bytes[1..]),
        _ => (0, bytes),
    };
    if !(4..=6).contains(&digits.len()) {
        return Err(ReplyError::Layout);
    }
    let mut cursor = Cursor::new(digits, 0);
    let magnitude = cursor.digits(digits.len())?;
    cursor.finish()?;
    let width = if magnitude < 10_000 {
        4
    } else if magnitude < 100_000 {
        5
    } else {
        6
    };
    let canonical = digits.len() == width
        && match sign {
            -1 => (1..=262_143).contains(&magnitude),
            0 => magnitude <= 9_999 && digits.len() == 4,
            1 => (10_000..=262_142).contains(&magnitude),
            _ => false,
        };
    if canonical {
        Ok(())
    } else {
        Err(ReplyError::Layout)
    }
}

struct Cursor<'a> {
    bytes: &'a [u8],
    position: usize,
}

impl<'a> Cursor<'a> {
    fn new(bytes: &'a [u8], position: usize) -> Self {
        Self { bytes, position }
    }

    fn take(&mut self, count: usize) -> Result<&'a [u8], ReplyError> {
        let end = self.position.checked_add(count).ok_or(ReplyError::Layout)?;
        let result = self
            .bytes
            .get(self.position..end)
            .ok_or(ReplyError::Layout)?;
        self.position = end;
        Ok(result)
    }

    fn literal(&mut self, expected: &[u8]) -> Result<(), ReplyError> {
        if self.take(expected.len())? == expected {
            Ok(())
        } else {
            Err(ReplyError::Layout)
        }
    }

    fn digits(&mut self, count: usize) -> Result<u32, ReplyError> {
        let bytes = self.take(count)?;
        let mut value = 0_u32;
        for byte in bytes {
            if !byte.is_ascii_digit() {
                return Err(ReplyError::Layout);
            }
            value = value
                .checked_mul(10)
                .and_then(|value| value.checked_add(u32::from(*byte - b'0')))
                .ok_or(ReplyError::Layout)?;
        }
        Ok(value)
    }

    fn range_digits(&mut self, count: usize, low: u32, high: u32) -> Result<u32, ReplyError> {
        let value = self.digits(count)?;
        if (low..=high).contains(&value) {
            Ok(value)
        } else {
            Err(ReplyError::Layout)
        }
    }

    fn clock(&mut self, separator: Option<u8>, represented_leap: bool) -> Result<(), ReplyError> {
        self.range_digits(2, 0, 23)?;
        if let Some(separator) = separator {
            self.literal(&[separator])?;
        }
        self.range_digits(2, 0, 59)?;
        if let Some(separator) = separator {
            self.literal(&[separator])?;
        }
        let second = self.range_digits(2, 0, 60)?;
        if (second == 60) != represented_leap {
            return Err(ReplyError::Layout);
        }
        Ok(())
    }

    fn finish(self) -> Result<(), ReplyError> {
        if self.position == self.bytes.len() {
            Ok(())
        } else {
            Err(ReplyError::Layout)
        }
    }
}

#[cfg(test)]
#[path = "hia_native_timestamp_format_tests.rs"]
mod tests;
