use codex_hepta_ndu::mul_q32_ties_even;
use pretty_assertions::assert_eq;

use super::*;

fn raw(lower: f64, upper: f64) -> (i64, i64) {
    let band = WeightF64Interval::new(lower, upper)
        .unwrap()
        .directed_q32()
        .unwrap();
    (band.lower().raw(), band.upper().raw())
}

#[test]
fn exact_binary_rational_conversion_preserves_signed_outward_bounds() {
    assert_eq!(raw(/*lower*/ 0.0, /*upper*/ -0.0), (0, 0));
    assert_eq!(
        raw(f64::from_bits(/*v*/ 1), f64::from_bits(/*v*/ 1)),
        (0, 1)
    );
    assert_eq!(
        raw(-f64::from_bits(/*v*/ 1), -f64::from_bits(/*v*/ 1)),
        (-1, 0)
    );
    assert_eq!(
        raw(
            /*lower*/ 2.0_f64.powi(/*n*/ -33),
            /*upper*/ 2.0_f64.powi(/*n*/ -33)
        ),
        (0, 1)
    );
    assert_eq!(
        raw(
            /*lower*/ -2.0_f64.powi(/*n*/ -33),
            /*upper*/ -2.0_f64.powi(/*n*/ -33)
        ),
        (-1, 0)
    );
    assert_eq!(
        raw(/*lower*/ 1.0, /*upper*/ 1.0),
        (1_i64 << 32, 1_i64 << 32)
    );
    assert_eq!(
        raw(/*lower*/ -2147483648.0, /*upper*/ -2147483648.0),
        (i64::MIN, i64::MIN)
    );
    let just_below_one = f64::from_bits(/*v*/ 1.0_f64.to_bits() - 1);
    assert_eq!(
        raw(just_below_one, just_below_one),
        ((1_i64 << 32) - 1, 1_i64 << 32)
    );
    let just_above_one = f64::from_bits(/*v*/ 1.0_f64.to_bits() + 1);
    assert_eq!(
        raw(just_above_one, just_above_one),
        (1_i64 << 32, (1_i64 << 32) + 1)
    );
}

#[test]
fn frozen_gauge_words_have_the_documented_outward_q32_endpoints() {
    let band = WeightF64Interval::from_words([0x3f71243397162c6a, 0x3f7124339717274c]).unwrap();
    assert_eq!(
        band.directed_q32().unwrap(),
        WeightQ32Interval::new(
            FixedQ32::from_raw(/*raw*/ 17974073),
            FixedQ32::from_raw(/*raw*/ 17974074)
        )
        .unwrap()
    );
    assert_eq!(
        raw(
            /*lower*/ 2.0_f64.powi(/*n*/ -20),
            /*upper*/ 2.0_f64.powi(/*n*/ -20)
        ),
        (4096, 4096)
    );
}

#[test]
fn nonfinite_inverted_and_out_of_range_values_are_not_saturated() {
    assert_eq!(
        WeightF64Interval::new(f64::NAN, /*upper*/ 1.0),
        Err(WeightNumericError::Nonfinite)
    );
    assert_eq!(
        WeightF64Interval::new(/*lower*/ 0.0, f64::INFINITY),
        Err(WeightNumericError::Nonfinite)
    );
    assert_eq!(
        WeightF64Interval::new(/*lower*/ 1.0, /*upper*/ 0.0),
        Err(WeightNumericError::InvertedInterval)
    );
    for value in [
        2147483648.0,
        f64::MAX,
        -f64::MAX,
        f64::from_bits((-2147483648.0_f64).to_bits() + 1),
    ] {
        assert_eq!(
            WeightF64Interval::new(value, value).unwrap().directed_q32(),
            Err(WeightNumericError::Overflow)
        );
    }
}

#[test]
fn directed_affine_math_is_distinct_from_both_point_rounding_profiles() {
    let three_raw = FixedQ32::from_raw(/*raw*/ 3);
    let half = FixedQ32::from_raw(/*raw*/ 1_i64 << 31);
    let product = WeightQ32Interval::point(three_raw)
        .affine(half, FixedQ32::ZERO)
        .unwrap();
    assert_eq!((product.lower().raw(), product.upper().raw()), (1, 2));
    assert_eq!(mul_q32_ties_even(three_raw, half).unwrap().raw(), 2);
    assert_eq!(three_raw.checked_mul(half).unwrap().raw(), 1);
    let negative = product
        .affine(FixedQ32::from_raw(-(1_i64 << 32)), FixedQ32::ZERO)
        .unwrap();
    assert_eq!((negative.lower().raw(), negative.upper().raw()), (-2, -1));
}

#[test]
fn affine_and_interval_composition_reject_overflow() {
    let maximum = WeightQ32Interval::point(FixedQ32::from_raw(i64::MAX));
    assert_eq!(
        maximum.checked_add(WeightQ32Interval::point(FixedQ32::ONE)),
        Err(WeightNumericError::Overflow)
    );
    assert_eq!(
        maximum.affine(FixedQ32::from_raw(/*raw*/ 2_i64 << 32), FixedQ32::ZERO),
        Err(WeightNumericError::Overflow)
    );
    let minimum = WeightQ32Interval::point(FixedQ32::from_raw(i64::MIN));
    assert_eq!(
        minimum.checked_sub(WeightQ32Interval::point(FixedQ32::ONE)),
        Err(WeightNumericError::Overflow)
    );
}

#[test]
fn exact_small_grid_encloses_rational_q32_products_without_float_math() {
    for left in -129_i64..=129 {
        for right in [
            -4294967296_i64,
            -2147483648,
            -1,
            0,
            1,
            2147483648,
            4294967296,
        ] {
            let value = WeightQ32Interval::point(FixedQ32::from_raw(left))
                .affine(FixedQ32::from_raw(right), FixedQ32::ZERO)
                .unwrap();
            let exact_numerator = i128::from(left) * i128::from(right);
            let scale = 1_i128 << 32;
            assert!(i128::from(value.lower().raw()) * scale <= exact_numerator);
            assert!(i128::from(value.upper().raw()) * scale >= exact_numerator);
            assert!(value.upper().raw() - value.lower().raw() <= 1);
        }
    }
}

#[test]
fn absolute_clip_is_monotone_and_does_not_clip_the_difference() {
    let raw = WeightQ32Interval::new(
        FixedQ32::from_raw(/*raw*/ -3),
        FixedQ32::from_raw(/*raw*/ 5),
    )
    .unwrap();
    assert_eq!(
        raw.clamp(
            FixedQ32::from_raw(/*raw*/ -1),
            FixedQ32::from_raw(/*raw*/ 2)
        )
        .unwrap(),
        WeightQ32Interval::new(
            FixedQ32::from_raw(/*raw*/ -1),
            FixedQ32::from_raw(/*raw*/ 2)
        )
        .unwrap()
    );
    assert_eq!(
        raw.clamp(FixedQ32::from_raw(/*raw*/ 6), FixedQ32::from_raw(/*raw*/ 7))
            .unwrap(),
        WeightQ32Interval::point(FixedQ32::from_raw(/*raw*/ 6))
    );
    assert!(raw.clamp(FixedQ32::ONE, FixedQ32::ZERO).is_err());
}
