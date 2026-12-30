use codex_utils_time::Timestamp;
use pretty_assertions::assert_eq;
use serde_json::json;

use super::serialize_triggered_at;

#[test]
fn hook_timestamp_fractional_seconds_are_truncated_without_rounding() {
    for (seconds, nanoseconds, expected) in [
        (0, 1, "1970-01-01T00:00:00Z"),
        (0, 999_999_999, "1970-01-01T00:00:00Z"),
        (59, 999_999_999, "1970-01-01T00:00:59Z"),
        (-1, 999_999_999, "1969-12-31T23:59:59Z"),
    ] {
        let timestamp =
            Timestamp::from_timestamp(seconds, nanoseconds).expect("valid fractional timestamp");
        let actual = serialize_triggered_at(&timestamp, serde_json::value::Serializer)
            .expect("serialize timestamp");
        assert_eq!(actual, json!(expected));
        assert_eq!(timestamp.timestamp(), seconds);
    }
}

#[test]
fn hook_timestamp_uses_the_utc_instant_for_offset_inputs() {
    for input in [
        "1969-12-31T22:00:00-02:00",
        "1970-01-01T01:00:00+01:00",
        "1970-01-01T05:30:00+05:30",
    ] {
        let timestamp = Timestamp::parse_from_rfc3339(input).expect("valid instant");
        let actual = serialize_triggered_at(&timestamp, serde_json::value::Serializer)
            .expect("serialize timestamp");
        assert_eq!(actual, json!("1970-01-01T00:00:00Z"));
    }
}

#[test]
fn hook_timestamp_preserves_zero_negative_and_expanded_years() {
    // Frozen Unix inputs come from the original Gregorian day-count formula,
    // independently of the current timestamp conversion.
    for (seconds, expected) in [
        (-8_334_601_228_800, "-262143-01-01T00:00:00Z"),
        (-377_736_739_200, "-10000-01-01T00:00:00Z"),
        (-62_198_755_200, "-0001-01-01T00:00:00Z"),
        (-62_167_219_200, "0000-01-01T00:00:00Z"),
        (253_370_764_800, "9999-01-01T00:00:00Z"),
        (253_402_300_800, "+10000-01-01T00:00:00Z"),
        (8_210_235_340_800, "+262142-01-01T00:00:00Z"),
        (-62_162_121_600, "0000-02-29T00:00:00Z"),
        (-12_622_780_801, "1569-12-31T23:59:59Z"),
        (-12_622_780_800, "1570-01-01T00:00:00Z"),
        (-11_670_998_400, "1600-02-29T00:00:00Z"),
        (-2_203_891_201, "1900-02-28T23:59:59Z"),
        (-2_203_891_200, "1900-03-01T00:00:00Z"),
        (951_782_400, "2000-02-29T00:00:00Z"),
        (12_622_780_799, "2369-12-31T23:59:59Z"),
        (12_622_780_800, "2370-01-01T00:00:00Z"),
    ] {
        let timestamp =
            Timestamp::from_timestamp(seconds, /*nanoseconds*/ 0).expect("supported hook date");
        let actual = serialize_triggered_at(&timestamp, serde_json::value::Serializer)
            .expect("serialize timestamp");
        assert_eq!(actual, json!(expected));
        assert_eq!(timestamp.timestamp(), seconds);
    }
}

#[test]
fn hook_timestamp_keeps_original_calendar_bounds() {
    let minimum = -8_334_601_228_800;
    let maximum = 8_210_266_876_799;
    let timestamp = Timestamp::from_timestamp(maximum, /*nanoseconds*/ 999_999_999)
        .expect("maximum ordinary timestamp");
    let actual = serialize_triggered_at(&timestamp, serde_json::value::Serializer)
        .expect("serialize timestamp");
    assert_eq!(actual, json!("+262142-12-31T23:59:59Z"));
    assert_eq!(
        Timestamp::from_timestamp(minimum - 1, /*nanoseconds*/ 0),
        None
    );
    assert_eq!(
        Timestamp::from_timestamp(maximum + 1, /*nanoseconds*/ 0),
        None
    );
}

#[test]
fn hook_timestamp_retains_leap_second_wire_values() {
    for (seconds, nanoseconds, expected) in [
        (59, 1_000_000_000, "1970-01-01T00:00:60Z"),
        (59, 1_999_999_999, "1970-01-01T00:00:60Z"),
        (-1, 1_000_000_000, "1969-12-31T23:59:60Z"),
        (1_483_228_799, 1_500_000_000, "2016-12-31T23:59:60Z"),
    ] {
        let timestamp =
            Timestamp::from_timestamp(seconds, nanoseconds).expect("supported leap second");
        let actual = serialize_triggered_at(&timestamp, serde_json::value::Serializer)
            .expect("serialize timestamp");
        assert_eq!(actual, json!(expected));
        assert_eq!(timestamp.timestamp(), seconds);
    }
}

#[test]
fn hook_timestamp_rejects_invalid_components_without_fallback() {
    for (seconds, nanoseconds) in [
        (0, 1_000_000_000),
        (-60, 1_000_000_000),
        (59, 2_000_000_000),
        (i64::MIN, 0),
        (i64::MAX, 0),
    ] {
        assert_eq!(Timestamp::from_timestamp(seconds, nanoseconds), None);
    }
}

#[cfg(not(all(
    target_arch = "wasm32",
    not(any(target_os = "emscripten", target_os = "wasi", target_os = "linux"))
)))]
#[test]
fn native_hook_clock_keeps_original_seconds_and_nanoseconds() {
    for seconds in [59, 253_402_300_800] {
        let now =
            std::time::UNIX_EPOCH + std::time::Duration::new(seconds, /*nanos*/ 123_456_700);
        assert_eq!(
            Timestamp::from_system_time(now).expect("supported clock instant"),
            Timestamp::from_timestamp(
                i64::try_from(seconds).unwrap(),
                /*nanoseconds*/ 123_456_700
            )
            .expect("supported clock instant")
        );
    }
}

#[cfg(not(all(
    target_arch = "wasm32",
    not(any(target_os = "emscripten", target_os = "wasi", target_os = "linux"))
)))]
#[test]
fn native_hook_timestamp_preserves_the_current_signed_system_time_contract() {
    let now = std::time::UNIX_EPOCH - std::time::Duration::from_secs(/*secs*/ 1);
    let timestamp = Timestamp::from_system_time(now).expect("supported pre-epoch instant");
    assert_eq!(
        timestamp,
        Timestamp::from_timestamp(/*seconds*/ -1, /*nanoseconds*/ 0)
            .expect("supported pre-epoch timestamp")
    );
    let actual = serialize_triggered_at(&timestamp, serde_json::value::Serializer)
        .expect("serialize timestamp");
    assert_eq!(actual, json!("1969-12-31T23:59:59Z"));
}
