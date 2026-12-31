use super::Timestamp;
use pretty_assertions::assert_eq;
use time::Duration;

#[test]
fn signed_fractional_arithmetic_preserves_borrow_and_carry() {
    for (seconds, nanos, delta, expected_seconds, expected_nanos) in [
        (-1, 999_999_999, Duration::nanoseconds(1), 0, 0),
        (0, 0, Duration::nanoseconds(-1), -1, 999_999_999),
        (
            -61,
            500_000_000,
            Duration::new(-1, -750_000_000),
            -63,
            750_000_000,
        ),
        (
            61,
            500_000_000,
            Duration::new(1, 750_000_000),
            63,
            250_000_000,
        ),
    ] {
        let value = Timestamp::from_timestamp(seconds, nanos).expect("valid operand");
        let expected = Timestamp::from_timestamp(expected_seconds, expected_nanos);
        assert_eq!(value.checked_add(delta), expected);
        assert_eq!(value.checked_sub(-delta), expected);
    }
}

#[test]
fn full_signed_duration_extremes_are_semantic_absence() {
    for value in [
        Timestamp::from_timestamp(-8_334_601_228_800, /*nanoseconds*/ 0).expect("lower"),
        Timestamp::UNIX_EPOCH,
        Timestamp::from_timestamp(8_210_266_876_799, /*nanoseconds*/ 1_999_999_999)
            .expect("upper leap"),
    ] {
        for duration in [
            Duration::MIN,
            Duration::MAX,
            Duration::seconds(i64::MIN),
            Duration::new(i64::MIN, /*nanoseconds*/ -1),
            Duration::seconds(i64::MAX),
            Duration::new(i64::MAX, /*nanoseconds*/ 999_999_999),
        ] {
            assert_eq!(
                (value.checked_add(duration), value.checked_sub(duration)),
                (None, None)
            );
        }
    }
}

#[test]
fn represented_leap_fraction_and_negative_whole_seconds_keep_original_order() {
    for seconds in [-86_401, -1, 59, 86_399, 8_210_266_876_799] {
        let leap = Timestamp::from_timestamp(seconds, /*nanoseconds*/ 1_500_000_000).expect("leap");
        for (duration, expected_seconds, expected_nanos) in [
            (Duration::milliseconds(-750), seconds, 750_000_000),
            (Duration::milliseconds(250), seconds, 1_750_000_000),
            (Duration::seconds(-1), seconds, 500_000_000),
            (
                Duration::new(-1, /*nanoseconds*/ -750_000_000),
                seconds - 1,
                750_000_000,
            ),
        ] {
            assert_eq!(
                leap.checked_add(duration),
                Timestamp::from_timestamp(expected_seconds, expected_nanos)
            );
        }
    }
}

#[test]
fn final_calendar_endpoints_control_arithmetic_presence() {
    let lower = Timestamp::from_timestamp(-8_334_601_228_800, /*nanoseconds*/ 0).expect("lower");
    let upper =
        Timestamp::from_timestamp(8_210_266_876_799, /*nanoseconds*/ 999_999_999).expect("upper");
    let upper_leap =
        Timestamp::from_timestamp(8_210_266_876_799, /*nanoseconds*/ 1_500_000_000)
            .expect("upper leap");
    assert_eq!(lower.checked_sub(Duration::nanoseconds(1)), None);
    assert_eq!(upper.checked_add(Duration::nanoseconds(1)), None);
    assert_eq!(
        upper_leap.checked_add(Duration::seconds(-1)),
        Timestamp::from_timestamp(8_210_266_876_799, /*nanoseconds*/ 500_000_000)
    );
    assert_eq!(upper_leap.checked_add(Duration::milliseconds(500)), None);
    assert_eq!(lower.checked_sub(Duration::ZERO), Some(lower));
}

#[test]
fn differences_preserve_cross_date_time_of_day_and_signed_normalization() {
    for (seconds, nanos, earlier_seconds, earlier_nanos, expected) in [
        (
            86_400,
            0,
            59,
            1_500_000_000,
            Duration::new(86_339, 500_000_000),
        ),
        (
            60,
            0,
            86_459,
            1_500_000_000,
            Duration::new(-86_399, -500_000_000),
        ),
        (
            86_459,
            1_500_000_000,
            60,
            0,
            Duration::new(86_399, 500_000_000),
        ),
        (
            -1,
            1_500_000_000,
            -86_400,
            0,
            Duration::new(86_400, 500_000_000),
        ),
        (
            59,
            1_000_000_000,
            59,
            1_999_999_999,
            Duration::nanoseconds(-999_999_999),
        ),
    ] {
        let value = Timestamp::from_timestamp(seconds, nanos).expect("valid current");
        let earlier =
            Timestamp::from_timestamp(earlier_seconds, earlier_nanos).expect("valid earlier");
        assert_eq!(
            (value.signed_duration_since(earlier), value - earlier),
            (expected, expected)
        );
    }
}
