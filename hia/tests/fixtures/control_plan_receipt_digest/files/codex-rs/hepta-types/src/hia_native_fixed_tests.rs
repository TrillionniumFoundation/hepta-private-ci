use super::*;
use crate::FixedQ32;
use crate::ProbabilityQ32;

fn reply(version: u64, tag: u64, value: u64) -> [u8; 24] {
    let mut output = [0; 24];
    for (index, word) in [version, tag, value].into_iter().enumerate() {
        output[index * 8..(index + 1) * 8].copy_from_slice(&word.to_le_bytes());
    }
    output
}

fn wide_result(value: i128) -> Result<i64, FixedQ32Error> {
    i64::try_from(value).map_err(|_| FixedQ32Error::Overflow)
}

#[test]
fn public_arithmetic_matches_independent_wide_integer_reference() {
    let mut state = 0x5a39_7132_51ec_0021_u64;
    let mut values = vec![
        i64::MIN,
        i64::MIN + 1,
        -((1_i64 << 32) + 1),
        -(1_i64 << 32),
        -1,
        0,
        1,
        (1_i64 << 32) - 1,
        1_i64 << 32,
        (1_i64 << 32) + 1,
        i64::MAX - 1,
        i64::MAX,
    ];
    for _ in 0..128 {
        state = state
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        values.push(state as i64);
    }
    for &a in &values {
        for &b in &values {
            let (left, right) = (FixedQ32::from_raw(a), FixedQ32::from_raw(b));
            assert_eq!(
                left.checked_add(right).map(FixedQ32::raw),
                a.checked_add(b).ok_or(FixedQ32Error::Overflow)
            );
            assert_eq!(
                left.checked_sub(right).map(FixedQ32::raw),
                a.checked_sub(b).ok_or(FixedQ32Error::Overflow)
            );
            let product = wide_result((i128::from(a) * i128::from(b)) / (1_i128 << 32));
            assert_eq!(
                left.checked_mul_toward_zero(right).map(FixedQ32::raw),
                product
            );
            assert_eq!(left.checked_mul(right).map(FixedQ32::raw), product);
            let quotient = if b == 0 {
                Err(FixedQ32Error::DivisionByZero)
            } else {
                wide_result((i128::from(a) * (1_i128 << 32)) / i128::from(b))
            };
            assert_eq!(
                left.checked_div_toward_zero(right).map(FixedQ32::raw),
                quotient
            );
            assert_eq!(left.checked_div(right).map(FixedQ32::raw), quotient);
        }
    }
}

#[test]
fn public_clamp_and_probability_keep_signed_bounds_and_error_values() {
    let values = [i64::MIN, -1, 0, 1, i64::MAX];
    for &a in &values {
        for &minimum in &values {
            for &maximum in &values {
                let expected = if minimum > maximum {
                    Err(FixedQ32Error::InvalidRange)
                } else {
                    Ok(a.clamp(minimum, maximum))
                };
                assert_eq!(
                    FixedQ32::from_raw(a)
                        .clamp(FixedQ32::from_raw(minimum), FixedQ32::from_raw(maximum))
                        .map(FixedQ32::raw),
                    expected
                );
            }
        }
    }
    for raw in [0, 1, (1 << 32) - 1, 1 << 32, (1 << 32) + 1, u64::MAX] {
        let expected = if raw > (1 << 32) {
            Err(FixedQ32Error::ProbabilityOutOfRange(raw))
        } else {
            Ok(raw)
        };
        assert_eq!(
            ProbabilityQ32::from_raw(raw).map(ProbabilityQ32::raw),
            expected
        );
    }
}

#[test]
fn native_boundary_error_cannot_become_a_domain_success() {
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
    ] {
        assert_eq!(
            evaluate_with(0, 1, 2, 0, |_, _, _| Err(error)),
            Err(FixedQ32Error::NativeBoundary)
        );
    }
    for written in [0, 1, 23, 25, u32::MAX] {
        assert_eq!(
            decode(0, 1, 2, 0, written, &reply(1, 0, 3)),
            Err(FixedQ32Error::NativeBoundary)
        );
    }
    for output in [
        reply(0, 0, 3),
        reply(2, 0, 3),
        reply(1, 9, 3),
        reply(1, 1, 1),
        reply(1, 2, 0),
        reply(1, 3, 0),
        reply(1, 4, 1),
    ] {
        assert_eq!(
            decode(0, 1, 2, 0, 24, &output),
            Err(FixedQ32Error::NativeBoundary)
        );
    }
}

#[test]
fn native_domain_results_require_canonical_payload_and_matching_operation() {
    assert_eq!(
        decode(3, 1, 1, 0, 24, &reply(1, 2, 0)),
        Err(FixedQ32Error::NativeBoundary)
    );
    assert_eq!(
        decode(4, 1, 0, 2, 24, &reply(1, 3, 0)),
        Err(FixedQ32Error::NativeBoundary)
    );
    assert_eq!(
        decode(4, 1, 0, 2, 24, &reply(1, 0, 3)),
        Err(FixedQ32Error::NativeBoundary)
    );
    assert_eq!(
        decode(4, 1, 2, 0, 24, &reply(1, 0, 1)),
        Err(FixedQ32Error::NativeBoundary)
    );
    assert_eq!(
        decode(5, 1, 0, 0, 24, &reply(1, 4, 1)),
        Err(FixedQ32Error::NativeBoundary)
    );
    assert_eq!(
        decode(5, 1, 0, 0, 24, &reply(1, 0, 2)),
        Err(FixedQ32Error::NativeBoundary)
    );
    assert_eq!(
        decode(5, u64::MAX, 0, 0, 24, &reply(1, 4, 0)),
        Err(FixedQ32Error::NativeBoundary)
    );
}
