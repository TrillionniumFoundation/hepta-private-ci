use super::Timestamp;
use super::duration_from_std;
use pretty_assertions::assert_eq;
use std::time::SystemTime;
use time::Duration;

#[test]
fn milliseconds_preserve_floor_before_epoch_and_full_constructor_boundaries() {
    for (millis, seconds, nanos) in [
        (-1_001, -2, 999_000_000),
        (-1_000, -1, 0),
        (-999, -1, 1_000_000),
        (-1, -1, 999_000_000),
        (0, 0, 0),
        (1, 0, 1_000_000),
        (-8_334_601_228_800_000, -8_334_601_228_800, 0),
        (8_210_266_876_799_999, 8_210_266_876_799, 999_000_000),
    ] {
        assert_eq!(
            Timestamp::from_timestamp_millis(millis),
            Timestamp::from_timestamp(seconds, nanos)
        );
    }
    for millis in [
        i64::MIN,
        -8_334_601_228_800_001,
        8_210_266_876_800_000,
        i64::MAX,
    ] {
        assert_eq!(Timestamp::from_timestamp_millis(millis), None);
    }
}

#[test]
fn optional_nanoseconds_include_both_signed_i64_endpoints() {
    for (seconds, nanos, expected) in [
        (-9_223_372_037, 145_224_191, None),
        (-9_223_372_037, 145_224_192, Some(i64::MIN)),
        (-9_223_372_037, 145_224_193, Some(i64::MIN + 1)),
        (9_223_372_036, 854_775_806, Some(i64::MAX - 1)),
        (9_223_372_036, 854_775_807, Some(i64::MAX)),
        (9_223_372_036, 854_775_808, None),
        (-8_334_601_228_800, 0, None),
        (8_210_266_876_799, 1_999_999_999, None),
    ] {
        let value = Timestamp::from_timestamp(seconds, nanos).expect("valid timestamp");
        assert_eq!(value.timestamp_nanos_opt(), expected);
    }
}

#[test]
fn scalar_epoch_readings_keep_the_complete_represented_leap_fraction() {
    for (seconds, nanos, expected_millis, expected_nanos) in [
        (-1, 1_000_000_000, 0, 0),
        (-1, 1_250_000_000, 250, 250_000_000),
        (-61, 1_999_999_999, -59_001, -59_000_000_001),
        (59, 1_500_000_000, 60_500, 60_500_000_000),
    ] {
        let value = Timestamp::from_timestamp(seconds, nanos).expect("represented leap");
        assert_eq!(
            (value.timestamp_millis(), value.timestamp_nanos_opt()),
            (expected_millis, Some(expected_nanos))
        );
    }
}

#[test]
fn standard_duration_keeps_the_original_last_signed_millisecond() {
    let last = std::time::Duration::from_millis(i64::MAX as u64);
    assert_eq!(duration_from_std(last), Duration::try_from(last).ok());
    let one_more = last + std::time::Duration::from_nanos(1);
    assert_eq!(duration_from_std(one_more), None);
    assert_eq!(
        duration_from_std(std::time::Duration::new(
            /*secs*/ u64::MAX,
            /*nanos*/ 999_999_999
        )),
        None
    );
    for value in [
        std::time::Duration::ZERO,
        std::time::Duration::from_nanos(1),
        std::time::Duration::new(/*secs*/ 1, /*nanos*/ 999_999_999),
    ] {
        assert_eq!(duration_from_std(value), Duration::try_from(value).ok());
    }
}

#[test]
fn clock_round_trips_keep_actual_platform_resolution_on_both_sides_of_epoch() {
    for duration in [
        std::time::Duration::ZERO,
        std::time::Duration::from_nanos(1),
        std::time::Duration::from_nanos(101),
        std::time::Duration::new(/*secs*/ 1, /*nanos*/ 123_456_789),
        std::time::Duration::new(/*secs*/ 86_400, /*nanos*/ 999_999_999),
    ] {
        for clock in [
            SystemTime::UNIX_EPOCH.checked_add(duration),
            SystemTime::UNIX_EPOCH.checked_sub(duration),
        ]
        .into_iter()
        .flatten()
        {
            let timestamp = Timestamp::from_system_time(clock).expect("near epoch");
            assert_eq!(timestamp.to_system_time(), Some(clock));
        }
    }
}

#[test]
fn clock_projection_normalizes_leaps_and_preserves_the_platform_range_result() {
    for (seconds, nanos, offset) in [
        (-1, 1_000_000_000, std::time::Duration::ZERO),
        (-1, 1_500_000_000, std::time::Duration::from_millis(500)),
        (59, 1_500_000_000, std::time::Duration::from_millis(60_500)),
        (
            8_210_266_876_799,
            1_999_999_999,
            std::time::Duration::new(/*secs*/ 8_210_266_876_800, /*nanos*/ 999_999_999),
        ),
    ] {
        let timestamp = Timestamp::from_timestamp(seconds, nanos).expect("represented leap");
        assert_eq!(
            timestamp.to_system_time(),
            SystemTime::UNIX_EPOCH.checked_add(offset)
        );
    }
    let timestamp =
        Timestamp::from_timestamp(/*seconds*/ -1, /*nanoseconds*/ 750_000_000)
            .expect("before epoch");
    assert_eq!(
        timestamp.to_system_time(),
        SystemTime::UNIX_EPOCH.checked_sub(std::time::Duration::from_millis(250))
    );
}
