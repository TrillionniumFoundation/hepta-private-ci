use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

use super::multiply;
use super::multiply_with;
use crate::NduError;

#[path = "../../../hia/tests/fixtures/ndu_pareto/fixed.rs.txt"]
mod original;

#[test]
fn full_signed_products_match_the_complete_retained_original() {
    let edges = [
        i64::MIN,
        i64::MIN + 1,
        -(1_i64 << 48),
        -(1_i64 << 32) - 1,
        -(1_i64 << 32),
        -(1_i64 << 31),
        -3,
        -1,
        0,
        1,
        3,
        (1_i64 << 31) - 1,
        1_i64 << 31,
        (1_i64 << 31) + 1,
        (1_i64 << 32) - 1,
        1_i64 << 32,
        (1_i64 << 32) + 1,
        1_i64 << 48,
        i64::MAX - 1,
        i64::MAX,
    ];
    for left in edges {
        for right in edges {
            let left = FixedQ32::from_raw(left);
            let right = FixedQ32::from_raw(right);
            assert_eq!(
                multiply(left, right),
                original::mul_q32_ties_even(left, right),
            );
        }
    }
    let mut seed = 0xc91a_6372_839d_b5a1_u64;
    for _ in 0..4096 {
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        let left = FixedQ32::from_raw(seed as i64);
        seed ^= seed << 13;
        seed ^= seed >> 7;
        seed ^= seed << 17;
        let right = FixedQ32::from_raw(seed as i64);
        assert_eq!(
            multiply(left, right),
            original::mul_q32_ties_even(left, right),
        );
    }
}

#[test]
fn ties_and_signed_overflow_boundaries_preserve_both_rounding_profiles() {
    for left in [-5_i64, -3, -1, 1, 3, 5] {
        let left = FixedQ32::from_raw(left);
        let right = FixedQ32::from_raw(1_i64 << 31);
        assert_eq!(
            multiply(left, right),
            original::mul_q32_ties_even(left, right),
        );
    }
    assert_eq!(
        multiply(FixedQ32::from_raw(i64::MIN), FixedQ32::ONE),
        Ok(FixedQ32::from_raw(i64::MIN)),
    );
    assert_eq!(
        multiply(
            FixedQ32::from_raw(i64::MIN),
            FixedQ32::from_raw(-FixedQ32::ONE.raw()),
        ),
        Err(NduError::Arithmetic),
    );
    let three = FixedQ32::from_raw(3);
    let half = FixedQ32::from_raw(1_i64 << 31);
    assert_eq!(multiply(three, half), Ok(FixedQ32::from_raw(2)));
    assert_eq!(
        three.checked_mul_toward_zero(half),
        Ok(FixedQ32::from_raw(1)),
    );
}

#[test]
fn native_request_is_bound_to_the_original_complete_operands() {
    let result = multiply_with(
        FixedQ32::from_raw(i64::MIN),
        FixedQ32::from_raw(i64::MAX),
        |source, output, workspace| {
            let expected = [1_u64, 6, i64::MIN as u64, i64::MAX as u64, 0, 0];
            let words: Vec<_> = source
                .chunks_exact(8)
                .map(|bytes| u64::from_le_bytes(bytes.try_into().expect("complete word")))
                .collect();
            assert_eq!(words, expected);
            assert!(workspace.is_empty());
            for (chunk, value) in output.chunks_exact_mut(8).zip([1_u64, 1, 0]) {
                chunk.copy_from_slice(&value.to_le_bytes());
            }
            Ok(24)
        },
    );
    assert_eq!(result, Err(NduError::Arithmetic));
}

#[test]
fn invalid_native_replies_and_invocation_failures_never_fall_back() {
    let left = FixedQ32::ONE;
    let right = FixedQ32::ONE;
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(25),
    ] {
        assert!(matches!(
            multiply_with(left, right, |_, _, _| Err(error)),
            Err(NduError::NativeBoundary(_)),
        ));
    }
    for (written, reply) in [
        (0, [1_u64, 0, 1]),
        (23, [1, 0, 1]),
        (25, [1, 0, 1]),
        (24, [0, 0, 1]),
        (24, [2, 0, 1]),
        (24, [1, 1, 1]),
        (24, [1, 2, 0]),
        (24, [1, 3, 0]),
        (24, [1, 4, 0]),
        (24, [1, u64::MAX, 0]),
    ] {
        assert!(matches!(
            multiply_with(left, right, |_, output, _| {
                for (chunk, value) in output.chunks_exact_mut(8).zip(reply) {
                    chunk.copy_from_slice(&value.to_le_bytes());
                }
                Ok(written)
            }),
            Err(NduError::NativeBoundary(_)),
        ));
    }
}

