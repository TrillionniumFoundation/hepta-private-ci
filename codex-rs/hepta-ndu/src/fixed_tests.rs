use std::fmt::Debug;

use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

use super::mul_q32_ties_even;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

#[test]
fn multiplication_rounds_half_to_even_for_positive_and_negative_values() {
    let one_raw = FixedQ32::from_raw(/*raw*/ 1);
    let half = FixedQ32::from_raw(1_i64 << 31);
    assert_eq!(must(mul_q32_ties_even(one_raw, half)), FixedQ32::ZERO);

    let three_raw = FixedQ32::from_raw(/*raw*/ 3);
    assert_eq!(
        must(mul_q32_ties_even(three_raw, half)),
        FixedQ32::from_raw(2)
    );
    assert_eq!(
        must(mul_q32_ties_even(FixedQ32::from_raw(-3), half)),
        FixedQ32::from_raw(-2)
    );
}


#[test]
fn exact_half_at_signed_limit_keeps_the_even_negative_boundary() {
    let left = 67_280_421_310_721_i64;
    let right = 588_790_624_157_696_i64;
    for (a, b) in [(left, right), (right, left)] {
        for (x, y) in [(a, -b), (-a, b)] {
            assert_eq!(
                mul_q32_ties_even(FixedQ32::from_raw(x), FixedQ32::from_raw(y)),
                Ok(FixedQ32::from_raw(i64::MIN))
            );
        }
        for (x, y) in [(a, b), (-a, -b)] {
            assert_eq!(
                mul_q32_ties_even(FixedQ32::from_raw(x), FixedQ32::from_raw(y)),
                Err(crate::NduError::Arithmetic)
            );
        }
    }
}
