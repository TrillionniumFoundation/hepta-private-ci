use super::super::step;
use super::LIMBS;
use super::SCALE;
use super::SequentialError;
use super::WideQ32;
use codex_hepta_types::FixedQ32;
use pretty_assertions::assert_eq;

#[test]
fn signed_half_ties_and_zero_are_canonical() {
    for (raw, expected) in [(1, 0), (3, 2), (5, 2), (7, 4), (-1, 0), (-3, -2), (-5, -2)] {
        let mut value = WideQ32::from_raw(raw);
        value.mul_q32(SCALE / 2).expect("bounded half product");
        assert_eq!(value, WideQ32::from_raw(expected));
    }
    let mut negative = WideQ32::from_raw(i64::MIN);
    negative.mul_q32(/*factor*/ 0).expect("zero factor");
    assert_eq!(negative, WideQ32::from_raw(/*raw*/ 0));
}

#[test]
fn small_domain_matches_existing_nearest_round_sites() {
    let inputs = [
        i64::MIN,
        -129_i64 << 32,
        -3,
        -1,
        0,
        1,
        3,
        129_i64 << 32,
        i64::MAX,
    ];
    for raw in inputs {
        for offset in [-129 * SCALE, -1, 0, 1, 129 * SCALE] {
            for factor in [0, 1, SCALE / 2, SCALE - 1, SCALE, SCALE + 1, 50 * SCALE] {
                let mut value = WideQ32::from_raw(raw);
                value.add_small(offset).expect("bounded integer offset");
                value.mul_q32(factor).expect("bounded product");
                let expected =
                    step::multiply(i128::from(raw) + offset, factor).and_then(step::fixed);
                assert_eq!(value.into_fixed(), expected);
            }
        }
    }
}

#[test]
fn carries_borrows_and_sign_crossings_cover_multiple_limbs() {
    let mut value = WideQ32::from_raw(/*raw*/ 0);
    value.words[0] = u64::MAX;
    value.words[1] = u64::MAX;
    let original = value;
    value
        .add_small(/*offset*/ 1)
        .expect("carry across two words");
    assert_eq!(&value.words[..3], &[0, 0, 1]);
    value
        .add_small(/*offset*/ -1)
        .expect("borrow across two words");
    assert_eq!(value, original);
    value.negative = true;
    value.add_small(/*offset*/ -1).expect("negative carry");
    assert_eq!(&value.words[..3], &[0, 0, 1]);
    value.add_small(/*offset*/ 1).expect("negative borrow");
    assert_eq!(value.words, original.words);
    let mut crossing = WideQ32::from_raw(/*raw*/ -1);
    crossing.add_small(/*offset*/ 2).expect("cross zero");
    assert_eq!(crossing, WideQ32::from_raw(/*raw*/ 1));
    crossing
        .add_small(/*offset*/ -1)
        .expect("exact cancellation");
    assert_eq!(crossing, WideQ32::from_raw(/*raw*/ 0));
}

#[test]
fn high_limb_products_preserve_low_ties_and_sign() {
    for negative in [false, true] {
        for (low, rounded) in [(1, 0), (3, 2)] {
            let mut value = WideQ32::from_raw(low);
            value.words[10] = 1_u64 << 60; // 2^700 + low.
            value.negative = negative;
            value.mul_q32(SCALE / 2).expect("700-bit half product");
            let mut expected = WideQ32::from_raw(rounded);
            expected.words[10] = 1_u64 << 59;
            expected.negative = negative;
            assert_eq!(value, expected);
        }
        let mut value = WideQ32::from_raw(/*raw*/ 3);
        value.words[10] = 1_u64 << 60;
        value.negative = negative;
        value.mul_q32(SCALE + 1).expect("fractional high product");
        let mut expected = WideQ32::from_raw(/*raw*/ 3);
        expected.words[10] = (1_u64 << 60) | (1_u64 << 28);
        expected.negative = negative;
        assert_eq!(value, expected);
        value = WideQ32::from_raw(/*raw*/ 3);
        value.words[10] = 1_u64 << 60;
        value.negative = negative;
        value
            .mul_q32(50 * SCALE)
            .expect("cross-word scalar product");
        expected = WideQ32::from_raw(/*raw*/ 150);
        expected.words[10] = 1_u64 << 61;
        expected.words[11] = 3;
        expected.negative = negative;
        assert_eq!(value, expected);
    }
}

#[test]
fn full_horizon_bound_matches_independent_integer_fixture() {
    // Python integer closed form: S*(6678*50^128-6629)/49, little-endian u64.
    let expected: [u64; LIMBS] = [
        0x9249240b00000000,
        0x4924924924924924,
        0xbb084d1a92492492,
        0xbab6503abb77c630,
        0xff35dbbb57474dbf,
        0x2257e18f363238fd,
        0xcc3186592c23d101,
        0xa701168b7b93f786,
        0xc7c70cfe60c908b8,
        0x122b8354930e6d86,
        0x20c4ea3ee3402b63,
        0x02d6211f51e7aa76,
        0,
    ];
    for sign in [-1_i64, 1] {
        let mut value = WideQ32::from_raw(sign << 32);
        for _ in 0..128 {
            value
                .mul_q32(50 * SCALE)
                .expect("full-profile product fits");
            value
                .add_small(i128::from(sign) * 6629 * SCALE)
                .expect("bound offset");
        }
        assert_eq!(value.words, expected);
        assert_eq!(value.negative, sign < 0);
        assert_eq!(value.into_fixed(), Err(SequentialError::Arithmetic));
    }
}

#[test]
fn final_width_and_internal_overflow_are_checked_without_mutation() {
    for raw in [i64::MIN, i64::MAX] {
        let mut value = WideQ32::from_raw(raw);
        assert_eq!(value.into_fixed(), Ok(FixedQ32::from_raw(raw)));
        value
            .add_small(if raw < 0 { -1 } else { 1 })
            .expect("wide result");
        assert_eq!(value.into_fixed(), Err(SequentialError::Arithmetic));
    }
    let mut full = WideQ32 {
        negative: false,
        words: [u64::MAX; LIMBS],
    };
    let original = full;
    assert_eq!(
        full.add_small(/*offset*/ 1),
        Err(SequentialError::Arithmetic)
    );
    assert_eq!(full, original);
    for factor in [-1, 50 * SCALE + 1, 50 * SCALE] {
        assert_eq!(full.mul_q32(factor), Err(SequentialError::Arithmetic));
        assert_eq!(full, original);
    }
    assert_eq!(full.add_small(i128::MAX), Err(SequentialError::Arithmetic));
    assert_eq!(full, original);
}

#[test]
fn reverse_rounding_is_not_reassociated_into_forward_weights() {
    for sign in [-1_i64, 1] {
        let mut backward = WideQ32::from_raw(3 * sign);
        backward.mul_q32(SCALE / 2).expect("last reverse step");
        backward.mul_q32(3 * SCALE / 4).expect("first reverse step");
        let cumulative = step::multiply(3 * SCALE / 4, SCALE / 2).expect("prefix");
        let forward = step::multiply(cumulative, i128::from(3 * sign)).expect("forward");
        assert_eq!(backward.into_fixed(), Ok(FixedQ32::from_raw(2 * sign)));
        assert_eq!(forward, i128::from(sign));
    }
}
