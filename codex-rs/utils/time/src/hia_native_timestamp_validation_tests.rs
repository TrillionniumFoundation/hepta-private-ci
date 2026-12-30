use super::ReplyError;
use super::admit;
use crate::Timestamp;
use pretty_assertions::assert_eq;

#[test]
fn construction_preserves_both_calendar_endpoints_and_rejects_outside_seconds() {
    for (seconds, expected) in [
        (i64::MIN, None),
        (super::MINIMUM_SECONDS - 1, None),
        (super::MINIMUM_SECONDS, Some(super::MINIMUM_SECONDS)),
        (super::MINIMUM_SECONDS + 1, Some(super::MINIMUM_SECONDS + 1)),
        (-1, Some(-1)),
        (0, Some(0)),
        (1, Some(1)),
        (super::MAXIMUM_SECONDS - 1, Some(super::MAXIMUM_SECONDS - 1)),
        (super::MAXIMUM_SECONDS, Some(super::MAXIMUM_SECONDS)),
        (super::MAXIMUM_SECONDS + 1, None),
        (i64::MAX, None),
    ] {
        for nanos in [0, 1, 999_999_999] {
            let result = Timestamp::from_timestamp(seconds, nanos);
            assert_eq!(
                result.map(|value| value.timestamp()),
                expected,
                "{seconds} {nanos}"
            );
            assert_eq!(
                result.map(|value| value.timestamp_subsec_nanos()),
                expected.map(|_| nanos),
                "{seconds} {nanos}"
            );
        }
    }
}

#[test]
fn explicit_leap_construction_uses_the_preceding_second_before_and_after_epoch() {
    for seconds in [-121, -61, -1, 59, 119, 179, super::MAXIMUM_SECONDS] {
        for nanos in [1_000_000_000, 1_000_000_001, 1_500_000_000, 1_999_999_999] {
            let value = Timestamp::from_timestamp(seconds, nanos).expect("represented leap second");
            assert_eq!(value.timestamp(), seconds);
            assert_eq!(value.timestamp_subsec_nanos(), nanos);
        }
        for nanos in [2_000_000_000, 2_000_000_001, u32::MAX] {
            assert_eq!(Timestamp::from_timestamp(seconds, nanos), None);
        }
    }
    for seconds in [-122, -120, -62, -60, -2, 0, 1, 58, 60, 118, 120] {
        assert_eq!(Timestamp::from_timestamp(seconds, 1_000_000_000), None);
        assert_eq!(Timestamp::from_timestamp(seconds, 1_999_999_999), None);
    }
}

#[test]
fn nanosecond_replacement_preserves_the_original_optional_result() {
    for (seconds, nanos, expected) in [
        (-1, 0, Some((-1, 0))),
        (-1, 1_999_999_999, Some((-1, 1_999_999_999))),
        (-1, 2_000_000_000, None),
        (0, 999_999_999, Some((0, 999_999_999))),
        (0, 1_000_000_000, None),
        (59, 1_000_000_000, Some((59, 1_000_000_000))),
        (59, u32::MAX, None),
        (60, 1_000_000_000, None),
        (super::MINIMUM_SECONDS, 0, Some((super::MINIMUM_SECONDS, 0))),
        (super::MINIMUM_SECONDS, 1_000_000_000, None),
        (
            super::MAXIMUM_SECONDS,
            1_999_999_999,
            Some((super::MAXIMUM_SECONDS, 1_999_999_999)),
        ),
        (super::MAXIMUM_SECONDS, 2_000_000_000, None),
    ] {
        let base = Timestamp::from_timestamp(seconds, 0).expect("ordinary second");
        let actual = base
            .with_nanosecond(nanos)
            .map(|value| (value.timestamp(), value.timestamp_subsec_nanos()));
        assert_eq!(actual, expected, "{seconds} {nanos}");
    }
}

fn reply(request: &[u64; 4], present: u64, seconds: i64, nanos: u64) -> Vec<u8> {
    [1, present, seconds as u64, nanos, request[1], request[2]]
        .into_iter()
        .flat_map(u64::to_le_bytes)
        .collect()
}

fn replace_word(bytes: &mut [u8], index: usize, value: u64) {
    bytes[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn admission_checks_complete_extent_schema_and_both_request_echoes() {
    let request = [1, (-1_i64) as u64, 1_999_999_999, 0];
    let valid = reply(&request, 1, -1, 1_999_999_999);
    assert_eq!(admit(&request, &valid, 48), Ok(Some((-1, 1_999_999_999))));
    for written in [0, 47, 49, u32::MAX] {
        assert_eq!(admit(&request, &valid, written), Err(ReplyError::Extent));
    }
    for length in 0..48 {
        assert_eq!(
            admit(&request, &valid[..length], 48),
            Err(ReplyError::Extent)
        );
    }
    let mut extended = valid.clone();
    extended.push(0);
    assert_eq!(admit(&request, &extended, 48), Err(ReplyError::Extent));
    for schema in [0, 2, u64::MAX] {
        let mut malformed = valid.clone();
        replace_word(&mut malformed, 0, schema);
        assert_eq!(admit(&request, &malformed, 48), Err(ReplyError::Schema));
    }
    for index in 4..6 {
        let mut malformed = valid.clone();
        malformed[index * 8] ^= 1;
        assert_eq!(
            admit(&request, &malformed, 48),
            Err(ReplyError::RequestEcho)
        );
    }
}

#[test]
fn admission_rejects_changed_results_and_invalid_optional_shapes() {
    let request = [1, (-1_i64) as u64, 1_500_000_000, 0];
    assert_eq!(admit(&request, &reply(&request, 0, 0, 0), 48), Ok(None));
    for (present, seconds, nanos) in [(0, 1, 0), (0, 0, 1), (2, -1, 1_500_000_000)] {
        assert_eq!(
            admit(&request, &reply(&request, present, seconds, nanos), 48),
            Err(ReplyError::Decision)
        );
    }
    for (seconds, nanos) in [(-2, 1_500_000_000), (-1, 1_500_000_001), (59, 0)] {
        assert_eq!(
            admit(&request, &reply(&request, 1, seconds, nanos), 48),
            Err(ReplyError::Timestamp)
        );
    }
}

#[test]
fn admission_rejects_matching_but_unrepresentable_positive_results() {
    for (seconds, nanos) in [
        (super::MINIMUM_SECONDS - 1, 0),
        (super::MAXIMUM_SECONDS + 1, 0),
        (i64::MIN, 0),
        (i64::MAX, 0),
        (0, 1_000_000_000),
        (59, 2_000_000_000),
        (59, u64::MAX),
    ] {
        let request = [1, seconds as u64, nanos, 0];
        assert_eq!(
            admit(&request, &reply(&request, 1, seconds, nanos), 48),
            Err(ReplyError::Timestamp)
        );
    }
}
