use super::Operation;
use super::ReplyError;
use super::admit;
use super::invoke_with;
use crate::SecondsFormat;
use crate::Timestamp;
use crate::UtcFormat;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

fn timestamp(seconds: i64, nanoseconds: u32) -> Timestamp {
    Timestamp {
        seconds,
        nanoseconds,
    }
}

fn request(value: Timestamp, operation: Operation, precision: u64, use_z: bool) -> [u64; 8] {
    [
        1,
        operation as u64,
        value.seconds as u64,
        u64::from(value.nanoseconds),
        precision,
        u64::from(use_z),
        0,
        0,
    ]
}

fn reply(words: &[u64; 8], payload: &[u8]) -> ([u8; super::REPLY_BYTES], u32) {
    let mut reply = [super::UNWRITTEN; super::REPLY_BYTES];
    let written = super::HEADER_BYTES + payload.len();
    let header = [
        1,
        words[1],
        words[2],
        words[3],
        words[4],
        words[5],
        payload.len() as u64,
        written as u64,
    ];
    for (slot, value) in reply[..super::HEADER_BYTES].chunks_exact_mut(8).zip(header) {
        slot.copy_from_slice(&value.to_le_bytes());
    }
    reply[super::HEADER_BYTES..written].copy_from_slice(payload);
    (reply, written as u32)
}

fn replace_word(reply: &mut [u8], index: usize, value: u64) {
    reply[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn all_utc_layouts_keep_represented_leap_seconds_before_epoch() {
    let value = timestamp(-1, 1_500_000_000);
    for (layout, expected) in [
        (UtcFormat::Date, "1969-12-31"),
        (UtcFormat::Time, "23:59:60"),
        (UtcFormat::DateTime, "1969-12-31 23:59:60"),
        (UtcFormat::DateTimeUtc, "1969-12-31 23:59:60 UTC"),
        (UtcFormat::DatePath, "1969/12/31"),
        (UtcFormat::Compact, "19691231T235960Z"),
        (UtcFormat::Filename, "1969-12-31T23-59-60"),
    ] {
        assert_eq!(value.format_utc(layout), expected, "{layout:?}");
    }
    let ordinary = timestamp(-1, 999_999_999);
    assert_eq!(ordinary.format_utc(UtcFormat::Time), "23:59:59");
    assert_eq!(ordinary.format_utc(UtcFormat::Date), "1969-12-31");
}

#[test]
fn all_rfc_precisions_and_both_utc_suffixes_preserve_truncation() {
    let value = timestamp(-1, 1_123_456_789);
    for (precision, expected_z, expected_offset) in [
        (
            SecondsFormat::Secs,
            "1969-12-31T23:59:60Z",
            "1969-12-31T23:59:60+00:00",
        ),
        (
            SecondsFormat::Millis,
            "1969-12-31T23:59:60.123Z",
            "1969-12-31T23:59:60.123+00:00",
        ),
        (
            SecondsFormat::Micros,
            "1969-12-31T23:59:60.123456Z",
            "1969-12-31T23:59:60.123456+00:00",
        ),
        (
            SecondsFormat::Nanos,
            "1969-12-31T23:59:60.123456789Z",
            "1969-12-31T23:59:60.123456789+00:00",
        ),
        (
            SecondsFormat::AutoSi,
            "1969-12-31T23:59:60.123456789Z",
            "1969-12-31T23:59:60.123456789+00:00",
        ),
    ] {
        assert_eq!(
            value.to_rfc3339_opts(precision, true),
            expected_z,
            "{precision:?}"
        );
        assert_eq!(
            value.to_rfc3339_opts(precision, false),
            expected_offset,
            "{precision:?}"
        );
    }
    for (nanos, expected) in [
        (0, "1970-01-01T00:00:00Z"),
        (1_000_000, "1970-01-01T00:00:00.001Z"),
        (1_000, "1970-01-01T00:00:00.000001Z"),
        (1, "1970-01-01T00:00:00.000000001Z"),
    ] {
        assert_eq!(
            timestamp(0, nanos).to_rfc3339_opts(SecondsFormat::AutoSi, true),
            expected
        );
    }
    assert_eq!(
        timestamp(-1, 1_000_000_000).to_rfc3339_opts(SecondsFormat::AutoSi, true),
        "1969-12-31T23:59:60Z"
    );
    assert_eq!(
        Timestamp::UNIX_EPOCH.to_rfc3339_opts(SecondsFormat::Nanos, false),
        "1970-01-01T00:00:00.000000000+00:00"
    );
}

#[test]
fn display_debug_and_serde_reuse_canonical_fraction_and_extended_year_spelling() {
    for (input, display, rfc) in [
        (
            "0000-01-01T00:00:00Z",
            "0000-01-01 00:00:00 UTC",
            "0000-01-01T00:00:00Z",
        ),
        (
            "-0001-01-01T00:00:00Z",
            "-0001-01-01 00:00:00 UTC",
            "-0001-01-01T00:00:00Z",
        ),
        (
            "+10000-01-01T00:00:00.1234Z",
            "+10000-01-01 00:00:00.123400 UTC",
            "+10000-01-01T00:00:00.123400Z",
        ),
        (
            "-262143-01-01T00:00:00Z",
            "-262143-01-01 00:00:00 UTC",
            "-262143-01-01T00:00:00Z",
        ),
        (
            "+262142-12-31T23:59:60.999999999Z",
            "+262142-12-31 23:59:60.999999999 UTC",
            "+262142-12-31T23:59:60.999999999Z",
        ),
        (
            "1969-12-31T23:59:60.001Z",
            "1969-12-31 23:59:60.001 UTC",
            "1969-12-31T23:59:60.001Z",
        ),
    ] {
        let value: Timestamp = input.parse().expect("original supported Timestamp");
        assert_eq!(value.to_string(), display, "{input}");
        assert_eq!(format!("{value:?}"), rfc, "{input}");
        assert_eq!(
            serde_json::to_value(value).expect("serialization"),
            serde_json::json!(rfc)
        );
    }
    let maximum = timestamp(8_210_266_876_799, 1_999_999_999);
    assert_eq!(
        maximum.to_rfc3339_opts(SecondsFormat::Nanos, false),
        "+262142-12-31T23:59:60.999999999+00:00"
    );
}

#[test]
fn request_encoding_invokes_the_selected_entry_exactly_once_and_has_no_fallback() {
    let value = timestamp(-1, 1_123_456_789);
    let words = request(value, Operation::Rfc3339, 3, false);
    let expected = "1969-12-31T23:59:60.123456789+00:00";
    let calls = std::cell::Cell::new(0);
    let actual = invoke_with(
        value,
        Operation::Rfc3339,
        3,
        false,
        |source, output, workspace| {
            calls.set(calls.get() + 1);
            assert_eq!(source.len(), super::REQUEST_BYTES);
            assert_eq!(output.len(), super::REPLY_BYTES);
            assert!(workspace.is_empty());
            for (index, expected) in words.into_iter().enumerate() {
                assert_eq!(super::word(source, index * 8), expected);
            }
            let (bytes, written) = reply(&words, expected.as_bytes());
            output.copy_from_slice(&bytes);
            Ok(written)
        },
    );
    assert_eq!(calls.get(), 1);
    assert_eq!(actual, expected);
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
    ] {
        let calls = std::cell::Cell::new(0);
        let failed = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            invoke_with(value, Operation::Display, 0, false, |_, _, _| {
                calls.set(calls.get() + 1);
                Err(error)
            })
        }));
        assert!(failed.is_err());
        assert_eq!(calls.get(), 1);
    }
}

#[test]
fn reply_admission_checks_every_echo_length_and_declared_option() {
    let words = request(timestamp(-1, 1_123_456_789), Operation::Rfc3339, 3, false);
    let text = b"1969-12-31T23:59:60.123456789+00:00";
    let (good, written) = reply(&words, text);
    assert_eq!(
        admit(Operation::Rfc3339, &words, &good, written),
        std::str::from_utf8(text).map_err(|_| ReplyError::Ascii)
    );
    for (index, expected_error) in [
        (0, ReplyError::Schema),
        (1, ReplyError::Operation),
        (2, ReplyError::RequestEcho),
        (3, ReplyError::RequestEcho),
        (4, ReplyError::RequestEcho),
        (5, ReplyError::RequestEcho),
    ] {
        let mut bad = good;
        replace_word(&mut bad, index, super::word(&good, index * 8) ^ 1);
        assert_eq!(
            admit(Operation::Rfc3339, &words, &bad, written),
            Err(expected_error)
        );
    }
    for index in [6, 7] {
        for length in [0, 1, u64::MAX, u64::from(written) + 1] {
            let mut bad = good;
            replace_word(&mut bad, index, length);
            assert_eq!(
                admit(Operation::Rfc3339, &words, &bad, written),
                Err(ReplyError::Extent)
            );
        }
    }
    for count in [0, 63, written - 1, written + 1, 103, u32::MAX] {
        assert_eq!(
            admit(Operation::Rfc3339, &words, &good, count),
            Err(ReplyError::Extent)
        );
    }
    for length in 0..super::REPLY_BYTES {
        assert_eq!(
            admit(Operation::Rfc3339, &words, &good[..length], written),
            Err(ReplyError::Extent)
        );
    }
    let mut extended = good.to_vec();
    extended.push(super::UNWRITTEN);
    assert_eq!(
        admit(Operation::Rfc3339, &words, &extended, written),
        Err(ReplyError::Extent)
    );
    for (index, value) in [(4, 5), (5, 2), (6, 1), (7, 1)] {
        let mut bad_request = words;
        bad_request[index] = value;
        let (bad_reply, count) = reply(&bad_request, text);
        assert_eq!(
            admit(Operation::Rfc3339, &bad_request, &bad_reply, count),
            Err(ReplyError::Options)
        );
    }
    let mut non_rfc = request(Timestamp::UNIX_EPOCH, Operation::Date, 0, false);
    non_rfc[4] = 4;
    let (bytes, count) = reply(&non_rfc, b"1970-01-01");
    assert_eq!(
        admit(Operation::Date, &non_rfc, &bytes, count),
        Err(ReplyError::Options)
    );
}

#[test]
fn reply_admission_rejects_non_ascii_noncanonical_layouts_and_unwritten_tail_changes() {
    let words = request(Timestamp::UNIX_EPOCH, Operation::Rfc3339, 0, true);
    for text in [
        &b"1970-01-01T00:00:00Z"[..],
        &b"-0001-01-01T00:00:00Z"[..],
        &b"+10000-01-01T00:00:00Z"[..],
    ] {
        let (good, written) = reply(&words, text);
        assert!(admit(Operation::Rfc3339, &words, &good, written).is_ok());
    }
    for text in [
        &b"1970-00-01T00:00:00Z"[..],
        &b"1970-13-01T00:00:00Z"[..],
        &b"1970-01-00T00:00:00Z"[..],
        &b"1970-01-32T00:00:00Z"[..],
        &b"1970-01-01T24:00:00Z"[..],
        &b"1970-01-01T00:60:00Z"[..],
        &b"1970-01-01T00:00:60Z"[..],
        &b"1970-01-01T00:00:61Z"[..],
        &b"1970/01/01T00:00:00Z"[..],
        &b"1970-01-01 00:00:00Z"[..],
        &b"1970-01-01T00:00:00z"[..],
        &b"1970-01-01T00:00:00+00:00"[..],
        &b"1970-01-01T00:00:00.000Z"[..],
        &b"1970-01-01T00:00:00Z\n"[..],
        &b"+1970-01-01T00:00:00Z"[..],
        &b"-0000-01-01T00:00:00Z"[..],
        &b"+010000-01-01T00:00:00Z"[..],
        &b"-0262143-01-01T00:00:00Z"[..],
        &b"10000-01-01T00:00:00Z"[..],
        &b"+262143-01-01T00:00:00Z"[..],
        &b"-262144-01-01T00:00:00Z"[..],
    ] {
        let (bad, written) = reply(&words, text);
        assert_eq!(
            admit(Operation::Rfc3339, &words, &bad, written),
            Err(ReplyError::Layout),
            "{text:?}"
        );
    }
    let (mut bad, written) = reply(&words, b"1970-01-01T00:00:00Z");
    bad[super::HEADER_BYTES] = 0x80;
    assert_eq!(
        admit(Operation::Rfc3339, &words, &bad, written),
        Err(ReplyError::Ascii)
    );
    let (mut bad, written) = reply(&words, b"1970-01-01T00:00:00Z");
    bad[written as usize] ^= 1;
    assert_eq!(
        admit(Operation::Rfc3339, &words, &bad, written),
        Err(ReplyError::Tail)
    );
    let leap = request(timestamp(-1, 1_000_000_000), Operation::Time, 0, false);
    let (bad, written) = reply(&leap, b"23:59:59");
    assert_eq!(
        admit(Operation::Time, &leap, &bad, written),
        Err(ReplyError::Layout)
    );
}

#[test]
fn fraction_layout_admission_is_bound_to_the_requested_precision() {
    let value = timestamp(0, 123_000_000);
    for (precision, valid, invalid) in [
        (0, "1970-01-01T00:00:00Z", "1970-01-01T00:00:00.123Z"),
        (1, "1970-01-01T00:00:00.123Z", "1970-01-01T00:00:00.12Z"),
        (2, "1970-01-01T00:00:00.123000Z", "1970-01-01T00:00:00.123Z"),
        (
            3,
            "1970-01-01T00:00:00.123000000Z",
            "1970-01-01T00:00:00.123000Z",
        ),
        (4, "1970-01-01T00:00:00.123Z", "1970-01-01T00:00:00.123000Z"),
    ] {
        let words = request(value, Operation::Rfc3339, precision, true);
        let (good, written) = reply(&words, valid.as_bytes());
        assert_eq!(admit(Operation::Rfc3339, &words, &good, written), Ok(valid));
        let (bad, written) = reply(&words, invalid.as_bytes());
        assert_eq!(
            admit(Operation::Rfc3339, &words, &bad, written),
            Err(ReplyError::Layout)
        );
    }
}
