use super::ReplyError;
use super::admit;
use crate::SecondsFormat;
use crate::Timestamp;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn timestamp(value: &str) -> Timestamp {
    value.parse().expect("complete timestamp fixture")
}

fn text(value: Timestamp) -> String {
    value.to_rfc3339_opts(SecondsFormat::AutoSi, true)
}

#[test]
fn zero_deadlines_preserve_exact_timestamp_and_leap_representation() {
    for value in [
        "-262143-01-01T00:00:00Z",
        "1969-12-31T23:59:59.999999999Z",
        "1969-12-31T23:59:60.500Z",
        "1970-01-01T00:00:00Z",
        "2016-12-31T23:59:60.999999999Z",
        "+262142-12-31T23:59:60.999999999Z",
    ] {
        let input = timestamp(value);
        assert_eq!(input.expires_after(Duration::ZERO), Some(input), "{value}");
    }
}

#[test]
fn standard_deadlines_preserve_fractional_carry_and_pre_epoch_values() {
    for (input, duration, expected) in [
        (
            "1969-12-31T23:59:59.999999999Z",
            Duration::from_nanos(1),
            "1970-01-01T00:00:00Z",
        ),
        (
            "1970-01-01T00:00:00.750Z",
            Duration::from_millis(500),
            "1970-01-01T00:00:01.250Z",
        ),
        (
            "2024-02-29T23:59:59Z",
            Duration::from_secs(1),
            "2024-03-01T00:00:00Z",
        ),
        (
            "2026-11-19T12:34:56.123456789Z",
            Duration::from_secs(3600),
            "2026-11-19T13:34:56.123456789Z",
        ),
    ] {
        let result = timestamp(input)
            .expires_after(duration)
            .expect("in-range deadline");
        assert_eq!(text(result), expected, "{input} {duration:?}");
    }
}

#[test]
fn deadlines_keep_the_represented_leap_second_until_its_boundary() {
    let input = timestamp("2016-12-31T23:59:60.500Z");
    for (duration, expected) in [
        (Duration::from_nanos(1), "2016-12-31T23:59:60.500000001Z"),
        (Duration::from_millis(250), "2016-12-31T23:59:60.750Z"),
        (
            Duration::from_nanos(499_999_999),
            "2016-12-31T23:59:60.999999999Z",
        ),
        (Duration::from_millis(500), "2017-01-01T00:00:00Z"),
        (Duration::from_secs(1), "2017-01-01T00:00:00.500Z"),
        (Duration::new(1, 750_000_000), "2017-01-01T00:00:01.250Z"),
    ] {
        assert_eq!(
            text(
                input
                    .expires_after(duration)
                    .expect("in-range leap deadline")
            ),
            expected,
            "{duration:?}"
        );
    }
}

#[test]
fn deadline_date_and_standard_duration_overflow_remain_none() {
    let upper = timestamp("+262142-12-31T23:59:59.999999999Z");
    assert_eq!(upper.expires_after(Duration::from_nanos(1)), None);
    let leap_upper = timestamp("+262142-12-31T23:59:60.500Z");
    assert_eq!(leap_upper.expires_after(Duration::from_millis(500)), None);
    assert_eq!(leap_upper.expires_after(Duration::from_secs(1)), None);
    let signed_millisecond_limit = Duration::from_millis(i64::MAX as u64);
    for duration in [
        signed_millisecond_limit,
        signed_millisecond_limit + Duration::from_nanos(1),
        Duration::from_secs(i64::MAX as u64),
        Duration::MAX,
    ] {
        assert_eq!(
            Timestamp::UNIX_EPOCH.expires_after(duration),
            None,
            "{duration:?}"
        );
    }
}

fn reply(request: &[u64; 8], present: u64, seconds: i64, nanos: u64) -> Vec<u8> {
    [
        1,
        present,
        seconds as u64,
        nanos,
        request[1],
        request[2],
        request[3],
        request[4],
    ]
    .into_iter()
    .flat_map(u64::to_le_bytes)
    .collect()
}

fn replace_word(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn admission_checks_complete_extent_schema_and_each_request_echo() {
    let request = [1, (-1_i64) as u64, 999_999_999, 0, 1, 0, 0, 0];
    let valid = reply(&request, 1, 0, 0);
    assert_eq!(admit(&request, &valid, 64), Ok(Some((0, 0))));
    for written in [0, 63, 65, u32::MAX] {
        assert_eq!(admit(&request, &valid, written), Err(ReplyError::Extent));
    }
    assert_eq!(admit(&request, &valid[..63], 64), Err(ReplyError::Extent));
    let mut extended = valid.clone();
    extended.push(0);
    assert_eq!(admit(&request, &extended, 64), Err(ReplyError::Extent));
    for schema in [0, 2, u64::MAX] {
        let mut malformed = valid.clone();
        replace_word(&mut malformed, 0, schema);
        assert_eq!(admit(&request, &malformed, 64), Err(ReplyError::Schema));
    }
    for index in 4..8 {
        let mut malformed = valid.clone();
        malformed[index * 8] ^= 1;
        assert_eq!(
            admit(&request, &malformed, 64),
            Err(ReplyError::RequestEcho)
        );
    }
}

#[test]
fn admission_rejects_invalid_optional_result_and_timestamp_shapes() {
    let request = [1, 0, 0, 0, 0, 0, 0, 0];
    assert_eq!(admit(&request, &reply(&request, 0, 0, 0), 64), Ok(None));
    for (present, seconds, nanos) in [(0, 1, 0), (0, 0, 1), (2, 0, 0), (u64::MAX, 0, 0)] {
        assert_eq!(
            admit(&request, &reply(&request, present, seconds, nanos), 64),
            Err(ReplyError::Decision)
        );
    }
    for (seconds, nanos) in [
        (super::MINIMUM_SECONDS - 1, 0),
        (super::MAXIMUM_SECONDS + 1, 0),
        (i64::MIN, 0),
        (i64::MAX, 0),
        (0, 1_000_000_000),
        (59, 2_000_000_000),
        (59, u64::MAX),
    ] {
        assert_eq!(
            admit(&request, &reply(&request, 1, seconds, nanos), 64),
            Err(ReplyError::Timestamp)
        );
    }
    assert_eq!(
        admit(&request, &reply(&request, 1, -1, 1_999_999_999), 64),
        Ok(Some((-1, 1_999_999_999)))
    );
}
