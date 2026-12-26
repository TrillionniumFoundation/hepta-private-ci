use super::super::Accumulator;
use super::super::C;
use super::super::Interval;
use super::super::MAX_ROWS;
use super::super::SCALE;
use super::super::SupportError;
use super::U256;
use pretty_assertions::assert_eq;
use std::cmp::Ordering;

const LIMIT: i64 = 50_i64 << 32;

#[test]
fn full_width_products_carries_and_comparison_are_exact() {
    assert_eq!(
        U256::square(u128::MAX),
        U256([1, 0, u64::MAX - 1, u64::MAX])
    );
    assert_eq!(U256::square(1_u128 << 64), U256([0, 0, 1, 0]));
    let full = U256([u64::MAX; 4]);
    assert_eq!(full.checked_add(U256::square(/*value*/ 1)), None);
    assert_eq!(full.checked_mul(/*factor*/ 2), None);
    assert_eq!(full.checked_mul(/*factor*/ 0), Some(U256::default()));
    assert_eq!(
        U256([u64::MAX, 0, 0, 0]).checked_add(U256::square(/*value*/ 1)),
        Some(U256([0, 1, 0, 0]))
    );
    assert_eq!(
        U256([u64::MAX, 0, 0, 0]).cmp(&U256([0, 1, 0, 0])),
        Ordering::Less
    );
}

#[test]
fn maximum_row_count_and_i64_threshold_products_fit_u256() {
    let left = U256::square(MAX_ROWS as u128 * 50 * C)
        .checked_mul(SCALE)
        .expect("left bound");
    let right = U256::square(50 * C)
        .checked_mul(MAX_ROWS as u64)
        .expect("sum squares")
        .checked_mul(i64::MAX as u64)
        .expect("right bound");
    // Independent Python integer oracle; tests exercise the full comparison widths.
    assert_eq!(left, U256([0, 0, 0, 0x8e1bc9bf04000]));
    assert_eq!(right, U256([0, 0, 0x6afd070000000000, 0x4a817c7fffffffff]));
    assert_eq!(left.cmp(&right), Ordering::Less);
}

#[test]
fn equal_nonbinary_ratios_are_exact_but_rounding_them_equal_is_not() {
    let mut equal = Accumulator::new();
    equal
        .add_one_step(3 * SCALE / 4, /*evaluation*/ 1, LIMIT)
        .expect("first");
    equal
        .add_one_step(3 * SCALE / 4, /*evaluation*/ 1, LIMIT)
        .expect("second");
    assert!(equal.certifies(2 * i128::from(SCALE)).expect("equal ESS"));
    assert!(
        !equal
            .certifies(2 * i128::from(SCALE) + 1)
            .expect("above population")
    );
    let mut unequal = Accumulator::new();
    for (behavior, evaluation) in [(2_863_311_530, 1), (3_435_973_837, 2)] {
        unequal
            .add_one_step(behavior, evaluation, LIMIT)
            .expect("supported ratio");
    }
    assert!(
        !unequal
            .certifies(2 * i128::from(SCALE))
            .expect("actual ESS below two")
    );
}

#[test]
fn exact_zero_cannot_revive_and_positive_lower_underflow_is_not_zero_mass() {
    let zero = Interval::UNIT
        .advance(SCALE / 2, /*evaluation*/ 0, LIMIT)
        .expect("zero");
    let zero = zero.advance(SCALE / 2, SCALE, LIMIT).expect("still zero");
    assert_eq!((zero.lower, zero.upper, zero.positive), (0, 0, false));
    let mut unsupported = Accumulator::new();
    unsupported.add_prefix(zero).expect("zero row");
    assert!(!unsupported.certifies(i128::from(SCALE)).expect("no mass"));
    let mut equal_zero = Accumulator::new();
    equal_zero
        .add_one_step(SCALE / 2, /*evaluation*/ 0, LIMIT)
        .expect("first zero");
    equal_zero
        .add_one_step(SCALE / 2, /*evaluation*/ 0, LIMIT)
        .expect("second zero");
    assert!(
        !equal_zero
            .certifies(i128::from(SCALE))
            .expect("equal zero is not supported")
    );
    let mut tiny = Interval::UNIT;
    for _ in 0..128 {
        tiny = tiny
            .advance(SCALE / 2, /*evaluation*/ 1, LIMIT)
            .expect("outward tiny prefix");
    }
    assert_eq!((tiny.lower, tiny.upper, tiny.positive), (0, 1, true));
    let mut one = Accumulator::new();
    one.add_prefix(tiny).expect("positive prefix");
    assert!(
        one.certifies(i128::from(SCALE))
            .expect("exact ESS at least one")
    );
}

#[test]
fn equal_prefix_intervals_do_not_prove_multistep_ess_and_cap_crossings_are_unknown() {
    let third = Interval::UNIT
        .advance(/*behavior*/ 3, /*evaluation*/ 1, LIMIT)
        .expect("third");
    let mut repeated = Accumulator::new();
    repeated.add_prefix(third).expect("first prefix");
    repeated.add_prefix(third).expect("second prefix");
    assert!(
        !repeated
            .certifies(2 * i128::from(SCALE))
            .expect("finite precision unresolved")
    );
    assert_eq!(
        third
            .advance(/*behavior*/ 1, /*evaluation*/ 3, 1_i64 << 32)
            .err(),
        Some(SupportError::NumericResolution)
    );
    assert_eq!(
        Interval::UNIT
            .advance(/*behavior*/ 1, /*evaluation*/ 2, 1_i64 << 32)
            .err(),
        Some(SupportError::WeightLimit)
    );
}
