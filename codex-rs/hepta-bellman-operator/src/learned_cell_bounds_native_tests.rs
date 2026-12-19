use super::*;
use pretty_assertions::assert_eq;

#[test]
fn actual_native_cell_bounds_preserve_full_signed_ties_even_and_count_limits() {
    for (count, minimum, maximum, mean, expected) in [
        (2, i64::MIN, i64::MAX, 0, true),
        (2, i64::MIN, i64::MAX, -1, false),
        (2, 1, 2, 2, true),
        (2, 1, 2, 1, false),
        (2, -2, -1, -2, true),
        (2, -2, -1, -1, false),
        (3, 0, 1, 0, true),
        (3, 0, 1, 1, true),
        (1, i64::MIN, i64::MIN, i64::MIN, true),
        (1, i64::MAX, i64::MAX, i64::MAX, true),
        (1, 0, 1, 0, false),
        (0, 0, 0, 0, false),
        (1_000_000, i64::MIN, i64::MAX, 0, true),
        (1_000_000, i64::MIN, i64::MAX, i64::MIN, false),
        (1_000_001, 0, 0, 0, false),
        (u32::MAX, 0, 0, 0, false),
        (2, 1, -1, 0, false),
        (2, -1, 1, 2, false),
    ] {
        assert_eq!(
            feasible(
                count,
                FixedQ32::from_raw(minimum),
                FixedQ32::from_raw(maximum),
                FixedQ32::from_raw(mean),
            ),
            Ok(expected),
            "count={count}, minimum={minimum}, maximum={maximum}, mean={mean}",
        );
    }
}

#[test]
fn native_cell_bound_reply_requires_exact_extent_version_and_boolean() {
    let mut valid = [0_u8; REPLY_BYTES];
    valid[0..8].copy_from_slice(&1_u64.to_le_bytes());
    assert_eq!(decode(&valid), Ok(false));
    valid[8..16].copy_from_slice(&1_u64.to_le_bytes());
    assert_eq!(decode(&valid), Ok(true));
    for length in 0..REPLY_BYTES {
        assert_eq!(decode(&valid[..length]), Err(TabularPayloadError::Grid));
    }
    let mut extra = valid.to_vec();
    extra.push(0);
    assert_eq!(decode(&extra), Err(TabularPayloadError::Grid));
    for word in [0_u64, 2, u64::MAX] {
        let mut wrong = valid;
        wrong[0..8].copy_from_slice(&word.to_le_bytes());
        assert_eq!(decode(&wrong), Err(TabularPayloadError::Grid));
    }
    for word in [2_u64, u64::MAX] {
        let mut wrong = valid;
        wrong[8..16].copy_from_slice(&word.to_le_bytes());
        assert_eq!(decode(&wrong), Err(TabularPayloadError::Grid));
    }
}
