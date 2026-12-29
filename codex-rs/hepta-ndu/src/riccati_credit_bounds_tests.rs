use super::*;
use pretty_assertions::assert_eq;

fn mean(raw: i64) -> crate::RiccatiIntervalV1 {
    crate::RiccatiIntervalV1 {
        lower: codex_hepta_types::FixedQ32::from_raw(raw),
        upper: codex_hepta_types::FixedQ32::from_raw(raw),
    }
}

#[test]
fn zero_duration_derivatives_and_signed_rounding_are_exact() {
    let q = Q as i64;
    assert_eq!(
        derivatives(mean(-2 * q), S as u64, S as u64).unwrap(),
        (
            Interval {
                lower_raw: q,
                upper_raw: q
            },
            Interval {
                lower_raw: -q,
                upper_raw: -q
            },
        )
    );
    let one_tick = Interval {
        lower_raw: 1,
        upper_raw: 1,
    };
    let minus_half = Interval {
        lower_raw: -q / 2,
        upper_raw: -q / 2,
    };
    assert_eq!(
        product(one_tick, minus_half).unwrap(),
        Interval {
            lower_raw: -1,
            upper_raw: 0
        },
    );
    assert_eq!(
        interval(-(1_i128 << 49), /*upper*/ 0),
        Err(Error::Arithmetic)
    );
}

#[test]
fn positive_flow_derivatives_enclose_independent_rational_values() {
    let e = (9 * S / 8) as u64;
    let (a, b) = derivatives(mean(-(Q as i64)), e, e).unwrap();
    // E=9/8,m=-1: F_m=128/121 and F_logE=-96/121.
    for (bound, numerator) in [(a, 128_i128), (b, -96_i128)] {
        assert!(i128::from(bound.lower_raw) * 121 <= numerator * Q);
        assert!(numerator * Q <= i128::from(bound.upper_raw) * 121);
        assert!(bound.upper_raw - bound.lower_raw <= 3);
    }
    assert_eq!(derivatives(mean(/*raw*/ 1), e, e), Err(Error::Binding),);
}
