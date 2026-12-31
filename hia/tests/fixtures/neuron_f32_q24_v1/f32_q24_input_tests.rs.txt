use pretty_assertions::assert_eq;

use crate::F32Q24InputError;
use crate::f32_word_to_q24_v1;

const Q24: i64 = 1_i64 << 24;

fn assert_signed_conversion(bits: u32, expected: i64) {
    assert_eq!(
        f32_word_to_q24_v1(bits),
        Ok(expected),
        "positive binary32 word {bits:#010x}",
    );
    let negative_bits = bits | 0x8000_0000;
    assert_eq!(
        f32_word_to_q24_v1(negative_bits),
        Ok(-expected),
        "negative binary32 word {negative_bits:#010x}",
    );
}

fn assert_signed_error(bits: u32, expected: F32Q24InputError) {
    assert_eq!(
        f32_word_to_q24_v1(bits),
        Err(expected),
        "positive binary32 word {bits:#010x}",
    );
    let negative_bits = bits | 0x8000_0000;
    assert_eq!(
        f32_word_to_q24_v1(negative_bits),
        Err(expected),
        "negative binary32 word {negative_bits:#010x}",
    );
}

#[test]
fn exact_targets_signed_zero_and_normal_shift_boundaries() {
    // Every target is an integer consequence of M * 2^(e - 126).
    let cases: &[(u32, i64)] = &[
        (0x0000_0000, 0),
        (0x3380_0000, 1),
        (0x3e80_0000, Q24 / 4),
        (0x3eff_ffff, Q24 / 2),
        (0x3f00_0000, Q24 / 2),
        (0x3f00_0001, Q24 / 2 + 1),
        (0x3f7f_ffff, Q24 - 1),
        (0x3f80_0000, Q24),
        (0x3fff_ffff, 2 * Q24 - 2),
        (0x4000_0000, 2 * Q24),
        (0x407f_ffff, 4 * Q24 - 4),
        (0x4080_0000, 4 * Q24),
        (0x40ff_ffff, 8 * Q24 - 8),
        (0x4100_0000, 8 * Q24),
    ];
    for &(bits, expected) in cases {
        assert_signed_conversion(bits, expected);
    }
}

#[test]
fn signed_half_ticks_choose_the_even_integer() {
    // Q*x equals 1/2, 3/2, 5/2, 7/2, or 9/2, respectively.
    let cases: &[(u32, i64)] = &[
        (0x3300_0000, 0),
        (0x33c0_0000, 2),
        (0x3420_0000, 2),
        (0x3460_0000, 4),
        (0x3490_0000, 4),
    ];
    for &(bits, expected) in cases {
        assert_signed_conversion(bits, expected);
    }
}

#[test]
fn adjacent_words_on_each_side_of_half_ticks_are_not_ties() {
    let cases: &[(u32, i64)] = &[
        (0x32ff_ffff, 0),
        (0x3300_0001, 1),
        (0x33bf_ffff, 1),
        (0x33c0_0001, 2),
        (0x341f_ffff, 2),
        (0x3420_0001, 3),
        (0x345f_ffff, 3),
        (0x3460_0001, 4),
    ];
    for &(bits, expected) in cases {
        assert_signed_conversion(bits, expected);
    }
}

#[test]
fn signed_subnormals_and_small_normals_round_to_zero() {
    for bits in [
        0x0000_0001,
        0x0040_0000,
        0x007f_ffff,
        0x0080_0000,
        0x3280_0000,
    ] {
        assert_signed_conversion(bits, /*expected*/ 0);
    }
}

#[test]
fn finite_values_beyond_eight_are_rejected_before_conversion() {
    // The first word is the immediate finite successor of positive eight.
    for bits in [0x4100_0001, 0x4110_0000, 0x7f7f_ffff] {
        assert_signed_error(bits, F32Q24InputError::OutOfRange);
    }
}

#[test]
fn infinities_and_nan_payloads_use_the_nonfinite_error() {
    // Infinity, minimal NaN payload, quiet NaN, maximal NaN payload.
    for bits in [0x7f80_0000, 0x7f80_0001, 0x7fc0_0000, 0x7fff_ffff] {
        assert_signed_error(bits, F32Q24InputError::NonFinite);
    }
}
