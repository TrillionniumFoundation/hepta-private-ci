use super::ResearchTimeUniformEpochV1;
use super::research_time_uniform_confidence_v1;
use crate::research_count_confidence::ResearchCountConfidenceErrorV1 as Error;
use crate::research_count_confidence::ResearchCountConfidenceKindV1 as Kind;
use crate::research_count_confidence::research_failure_allocation_v1;

#[test]
fn frozen_time_uniform_hand_anchors() {
    for (n, k, r, a, e, m, factor, ell) in [
        (
            1600_u32, 56_u8, 8_u8, 43_u64, 10_u8, 1024_u64, 132_u64, 8_u8,
        ),
        (2048, 56, 8, 30, 11, 2048, 156, 8),
        (1_000_000_000, 63, 20, 252, 29, 1_u64 << 29, 930, 10),
    ] {
        let mut counts = [0_u32; 16];
        counts[0] = n;
        let result = research_time_uniform_confidence_v1(&counts, k, r).unwrap();
        assert_eq!(result.bound.numerator, a);
        assert_eq!(result.bound.denominator, 1_u64 << r);
        assert_eq!(result.bound.samples, u64::from(n));
        assert_eq!(result.bound.failure_bits, k);
        assert_eq!(result.bound.search_steps, r);
        assert_eq!(result.bound.kind, Kind::Statistical);
        assert_eq!(
            result.epoch,
            Some(ResearchTimeUniformEpochV1 {
                index: e,
                first_count: m,
                union_factor: factor,
                factor_ceil_log2: ell,
            })
        );
    }
}

#[test]
fn epoch_constant_then_power_of_two_boundary() {
    for (n, a, e) in [(1024_u32, 43_u64, 10_u8), (2047, 43, 10), (2048, 30, 11)] {
        let mut counts = [0_u32; 16];
        counts[0] = n;
        let result = research_time_uniform_confidence_v1(&counts, 56, 8).unwrap();
        assert_eq!(result.bound.numerator, a);
        assert_eq!(result.bound.samples, u64::from(n));
        assert_eq!(result.epoch.unwrap().index, e);
    }
}

#[test]
fn small_epochs_and_radius_bit_zero_are_explicit() {
    for (n, e, m, factor, ell) in [
        (1_u32, 0_u8, 1_u64, 2_u64, 1_u8),
        (2, 1, 2, 6, 3),
        (3, 1, 2, 6, 3),
    ] {
        let result = research_time_uniform_confidence_v1(&[n, 0], 1, 0).unwrap();
        assert_eq!((result.bound.numerator, result.bound.denominator), (1, 1));
        assert_eq!(result.bound.kind, Kind::Saturated);
        assert_eq!(result.bound.search_steps, 0);
        assert_eq!(
            result.epoch,
            Some(ResearchTimeUniformEpochV1 {
                index: e,
                first_count: m,
                union_factor: factor,
                factor_ceil_log2: ell,
            })
        );
    }
    // The z < Q^2 search branch can still round upward to the full radius.
    let rounded_one = research_time_uniform_confidence_v1(&[4, 0], 1, 1).unwrap();
    assert_eq!(
        (rounded_one.bound.numerator, rounded_one.bound.denominator),
        (2, 2)
    );
    assert_eq!(rounded_one.bound.kind, Kind::Statistical);
    assert_eq!(rounded_one.bound.search_steps, 1);
    assert_eq!(
        rounded_one.epoch,
        Some(ResearchTimeUniformEpochV1 {
            index: 2,
            first_count: 4,
            union_factor: 12,
            factor_ceil_log2: 4,
        })
    );
}

#[test]
fn singleton_and_zero_count_do_not_construct_an_epoch() {
    let empty_singleton = research_time_uniform_confidence_v1(&[0], 63, 20).unwrap();
    assert_eq!(empty_singleton.bound.numerator, 0);
    assert_eq!(empty_singleton.bound.kind, Kind::Singleton);
    assert_eq!(empty_singleton.epoch, None);
    let populated_singleton =
        research_time_uniform_confidence_v1(&[1_000_000_000], 63, 20).unwrap();
    assert_eq!(populated_singleton.bound.numerator, 0);
    assert_eq!(populated_singleton.bound.samples, 1_000_000_000);
    assert_eq!(populated_singleton.epoch, None);
    let unsampled = research_time_uniform_confidence_v1(&[0, 0], 63, 20).unwrap();
    assert_eq!(unsampled.bound.numerator, unsampled.bound.denominator);
    assert_eq!(unsampled.bound.kind, Kind::NoSamples);
    assert_eq!(unsampled.epoch, None);
    assert_eq!(unsampled.bound.search_steps, 0);
}

#[test]
fn base_failure_budget_is_separate_from_epoch_factor() {
    let mut counts = [0_u32; 16];
    counts[0] = 1_000_000_000;
    let result = research_time_uniform_confidence_v1(&counts, 63, 20).unwrap();
    assert_eq!(result.bound.failure_bits, 63);
    assert_eq!(result.epoch.unwrap().factor_ceil_log2, 10);
    assert!(research_failure_allocation_v1(&[63], 63).unwrap());
    assert!(!research_failure_allocation_v1(&[63, 63], 63).unwrap());
}

#[test]
fn invalid_inputs_are_checked_before_degenerate_returns() {
    assert_eq!(
        research_time_uniform_confidence_v1(&[], 1, 0),
        Err(Error::OutcomeWidth)
    );
    assert_eq!(
        research_time_uniform_confidence_v1(&[0; 17], 1, 0),
        Err(Error::OutcomeWidth)
    );
    assert_eq!(
        research_time_uniform_confidence_v1(&[0], 0, 0),
        Err(Error::FailureBits)
    );
    assert_eq!(
        research_time_uniform_confidence_v1(&[0], 64, 0),
        Err(Error::FailureBits)
    );
    assert_eq!(
        research_time_uniform_confidence_v1(&[0], 1, 21),
        Err(Error::RadiusBits)
    );
    assert_eq!(
        research_time_uniform_confidence_v1(&[u32::MAX; 16], 1, 0),
        Err(Error::SampleCount)
    );
}

#[test]
fn exact_sample_cap_and_independent_outward_square_test() {
    let result = research_time_uniform_confidence_v1(&[1_000_000_000, 0], 63, 20).unwrap();
    assert_eq!(result.bound.samples, 1_000_000_000);
    assert_eq!(
        result.epoch,
        Some(ResearchTimeUniformEpochV1 {
            index: 29,
            first_count: 1_u64 << 29,
            union_factor: 930,
            factor_ceil_log2: 10,
        })
    );
    // Test-only u128 checks a^2 B >= A > (a-1)^2 B without candidate helpers.
    let a = u128::from(result.bound.numerator);
    let q = 1_u128 << 20;
    let dividend = 25_u128 * 75 * q * q;
    let divisor = 72_u128 * (1_u128 << 29);
    assert!(a * a * divisor >= dividend);
    assert!((a - 1) * (a - 1) * divisor < dividend);
    assert!(result.bound.search_steps <= 20);
    assert_eq!(
        research_time_uniform_confidence_v1(&[1_000_000_001, 0], 63, 20),
        Err(Error::SampleCount)
    );
    let evenly_counted = research_time_uniform_confidence_v1(&[62_500_000; 16], 63, 20).unwrap();
    assert_eq!(evenly_counted.bound.samples, 1_000_000_000);
    assert_eq!(evenly_counted.bound.numerator, 252);
    assert_eq!(evenly_counted.bound.search_steps, 20);
}

#[test]
fn late_invalid_failure_exponent_is_not_hidden_by_budget_failure() {
    assert_eq!(
        research_failure_allocation_v1(&[1, 64], 63),
        Err(Error::FailureBits)
    );
    assert_eq!(
        research_failure_allocation_v1(&[63], 0),
        Err(Error::FailureBits)
    );
}
