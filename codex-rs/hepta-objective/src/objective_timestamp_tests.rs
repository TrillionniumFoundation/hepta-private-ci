use pretty_assertions::assert_eq;

use super::parse_current_utc_micros;
#[cfg(feature = "hia-native")]
use super::parse_utc_micros;

#[test]
fn utc_parser_preserves_epoch_maximum_and_fraction_scale() {
    for (timestamp, expected) in [
        ("1970-01-01T00:00:00Z", 0),
        ("1970-01-01T00:00:00.0Z", 0),
        ("1970-01-01T00:00:00.000001Z", 1),
        ("1970-01-01T00:00:00.1Z", 100_000),
        ("1970-01-01T00:00:00.12Z", 120_000),
        ("1970-01-01T00:00:00.123Z", 123_000),
        ("1970-01-01T00:00:00.1234Z", 123_400),
        ("1970-01-01T00:00:00.12345Z", 123_450),
        ("1970-01-01T00:00:00.123456Z", 123_456),
        ("1970-01-02T00:00:00Z", 86_400_000_000),
        ("2000-02-29T00:00:00Z", 951_782_400_000_000),
        ("9999-12-31T23:59:59.999999Z", 253_402_300_799_999_999),
    ] {
        assert_eq!(
            parse_current_utc_micros(timestamp),
            Ok(Some(expected)),
            "{timestamp}"
        );
    }
}

#[test]
fn utc_parser_rejects_invalid_calendar_clock_and_text_without_abi_error() {
    for timestamp in [
        "",
        "1969-12-31T23:59:59Z",
        "10000-01-01T00:00:00Z",
        "1970-00-01T00:00:00Z",
        "1970-13-01T00:00:00Z",
        "1970-01-00T00:00:00Z",
        "1970-04-31T00:00:00Z",
        "1970-02-29T00:00:00Z",
        "2100-02-29T00:00:00Z",
        "1970-01-01T24:00:00Z",
        "1970-01-01T00:60:00Z",
        "1970-01-01T00:00:60Z",
        "1970-01-01T00:00:00.Z",
        "1970-01-01T00:00:00.1234567Z",
        "1970-01-01T00:00:00.1xZ",
        "1970-01-01t00:00:00Z",
        "1970-01-01T00:00:00z",
        "1970-01-01T00:00:00+00:00",
        "1970-01-01T00:00:00Z ",
        " 1970-01-01T00:00:00Z",
        "１９７０-01-01T00:00:00Z",
        "1970-01-01T00:00:00.éZ",
    ] {
        assert_eq!(parse_current_utc_micros(timestamp), Ok(None), "{timestamp}");
    }
    for length in [64, 1024, 1_048_577] {
        assert_eq!(parse_current_utc_micros(&"x".repeat(length)), Ok(None));
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_utc_parser_matches_original_for_all_supported_leap_year_edges() {
    for year in 1970..=9999 {
        for date in ["02-28", "02-29", "03-01", "12-31"] {
            let timestamp = format!("{year:04}-{date}T23:59:59.999999Z");
            assert_eq!(
                parse_current_utc_micros(&timestamp),
                Ok(parse_utc_micros(&timestamp)),
                "{timestamp}"
            );
        }
    }
}

#[cfg(feature = "hia-native")]
#[test]
fn native_utc_parser_matches_original_for_ascii_mutations_and_prefixes() {
    let base = b"2000-02-29T12:34:56.123456Z";
    for index in 0..base.len() {
        for byte in 0_u8..=127 {
            let mut bytes = base.to_vec();
            bytes[index] = byte;
            let timestamp = String::from_utf8(bytes).expect("ASCII mutation");
            assert_eq!(
                parse_current_utc_micros(&timestamp),
                Ok(parse_utc_micros(&timestamp)),
                "index {index}, byte {byte}"
            );
        }
    }
    let base = std::str::from_utf8(base).expect("ASCII timestamp");
    for length in 0..=base.len() {
        let timestamp = &base[..length];
        assert_eq!(
            parse_current_utc_micros(timestamp),
            Ok(parse_utc_micros(timestamp)),
            "prefix {length}"
        );
    }
}
