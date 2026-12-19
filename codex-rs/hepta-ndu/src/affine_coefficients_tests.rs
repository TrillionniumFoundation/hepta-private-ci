use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use super::*;
use crate::RecursiveUtilityError;
use crate::RecursiveUtilityPath;
use crate::UtilityEvent;
use crate::evaluate_recursive_utility;

const VECTORS: &str = include_str!("affine_coefficients_q56_vectors.tsv");

#[test]
fn frozen_decimal_checked_vectors_match_every_integer_output() -> Result<(), Box<dyn std::error::Error>> {
    // Exact projection of the original 1120-case, 200-digit Decimal readback.
    // This test neither evaluates exp nor derives an oracle from this Rust code.
    assert_eq!(
        Digest32::of_bytes(VECTORS.as_bytes()).to_string(),
        "247efd6f8d4f490599ca536df49071c0eedec2f420d36485a1887790b5179d69"
    );
    let mut count = 0;
    for line in VECTORS.lines().filter(|line| !line.starts_with('#') && !line.is_empty()) {
        let values = line.split('\t').map(str::parse::<i128>).collect::<Result<Vec<_>, _>>()?;
        assert_eq!(values.len(), 14);
        let expected = ConstantAffineCoefficientsV1 {
            elapsed_ns: u64::try_from(values[0])?,
            rate_q32: FixedQ32::from_raw(i64::try_from(values[1])?),
            intercept_q32: FixedQ32::from_raw(i64::try_from(values[2])?),
            subdivisions_log2: u8::try_from(values[3])?,
            discount_bounds_q56: [values[4], values[5]],
            integral_bounds_q56: [values[6], values[7]],
            instant_bounds_q56: [values[8], values[9]],
            discount_q32: FixedQ32::from_raw(i64::try_from(values[10])?),
            instant_q32: FixedQ32::from_raw(i64::try_from(values[11])?),
            discount_error_q56: values[12],
            instant_error_q56: values[13],
            authority: AuthorityPosture::DENY_ALL,
        };
        let observed = bound_constant_affine_coefficients_v1(
            expected.elapsed_ns,
            expected.rate_q32,
            expected.intercept_q32,
        )?;
        assert_eq!(observed, expected, "frozen vector {count}");
        count += 1;
    }
    assert_eq!(count, 1120);
    Ok(())
}

#[test]
fn signed_rounding_and_checked_arithmetic_boundaries_are_explicit() {
    for (numerator, denominator, expected) in [
        (-5, 2, -2), (-3, 2, -2), (-1, 2, 0),
        (1, 2, 0), (3, 2, 2), (5, 2, 2),
    ] {
        assert_eq!(nearest_even(numerator, denominator), Ok(expected));
    }
    assert_eq!(
        [
            floor_div(/*numerator*/ -7, /*denominator*/ 3),
            ceil_div(/*numerator*/ -7, /*denominator*/ 3),
            floor_div(/*numerator*/ 7, /*denominator*/ 3),
            ceil_div(/*numerator*/ 7, /*denominator*/ 3),
        ],
        [Ok(-3), Ok(-2), Ok(2), Ok(3)]
    );
    assert_eq!(
        [
            product(i128::MAX, /*right*/ 2),
            sum(i128::MAX, /*right*/ 1),
            difference(i128::MIN, /*right*/ 1),
            nearest_even(i128::MIN, /*denominator*/ 2),
            floor_div(/*numerator*/ 1, /*denominator*/ 0),
            ceil_div(/*numerator*/ 1, /*denominator*/ -1),
        ],
        [Err(AffineCoefficientErrorV1::Arithmetic); 6]
    );
}

#[test]
fn invalid_time_rate_and_intercept_reject_without_clipping() {
    use AffineCoefficientErrorV1 as Error;
    let bound = 8_i64 << 32;
    for (elapsed_ns, rate, intercept, expected) in [
        (600_000_000_001, 0, 0, Error::ElapsedOutOfRange),
        (u64::MAX, 0, 0, Error::ElapsedOutOfRange),
        (0, -1, 0, Error::RateOutOfRange),
        (0, bound + 1, 0, Error::RateOutOfRange),
        (0, i64::MIN, 0, Error::RateOutOfRange),
        (0, 0, bound + 1, Error::InterceptOutOfRange),
        (0, 0, -bound - 1, Error::InterceptOutOfRange),
        (0, 0, i64::MIN, Error::InterceptOutOfRange),
        (0, 0, i64::MAX, Error::InterceptOutOfRange),
    ] {
        assert_eq!(
            bound_constant_affine_coefficients_v1(
                elapsed_ns,
                FixedQ32::from_raw(rate),
                FixedQ32::from_raw(intercept),
            ),
            Err(expected)
        );
    }
}

#[test]
fn large_affine_instant_does_not_relax_the_existing_recursive_utility_domain() -> Result<(), Box<dyn std::error::Error>> {
    let q = 1_i64 << 32;
    let coefficients = bound_constant_affine_coefficients_v1(
        /*elapsed_ns*/ 600_000_000_000,
        FixedQ32::ZERO,
        FixedQ32::from_raw(8 * q),
    )?;
    let path = RecursiveUtilityPath {
        objective_digest: Digest32::of_bytes(b"affine.objective"),
        episode_digest: Digest32::of_bytes(b"affine.episode"),
        coefficient_digest: Digest32::of_bytes(b"affine.coefficient"),
        units_digest: Digest32::of_bytes(b"affine.units"),
        terminal_outcome_digest: Digest32::of_bytes(b"affine.terminal"),
        terminal: FixedQ32::ZERO,
        lower: FixedQ32::from_raw(-8 * q),
        upper: FixedQ32::from_raw(8 * q),
        events: vec![UtilityEvent {
            sequence: 1,
            event_digest: Digest32::of_bytes(b"affine.event"),
            preference_digest: Digest32::of_bytes(b"affine.preference"),
            instant: coefficients.instant_q32,
            discount: coefficients.discount_q32,
        }],
    };
    assert_eq!(evaluate_recursive_utility(&path), Err(RecursiveUtilityError::InvalidBounds));
    Ok(())
}
