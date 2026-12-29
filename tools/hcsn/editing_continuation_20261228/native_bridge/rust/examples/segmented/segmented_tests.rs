use super::*;

#[test]
fn recover_signed_sums_including_both_halfway_parities() {
    for quotient in -128..=128 {
        for offset in [0, Q / 2 - 1, Q / 2, Q / 2 + 1, Q - 1] {
            let value = quotient * Q + offset;
            let rounded = (value as f64 / Q as f64).round_ties_even() as i64;
            let remainder = low_bits(&[quotient as i64 * Q24 / 16, offset as i64], &[16, 1]);
            assert_eq!(round_even(value), i128::from(rounded));
            for bias in [-7, 0, 17] {
                assert_eq!(lift(rounded + bias, bias, remainder), value);
            }
        }
    }
}

#[test]
fn full_width_low_bits_are_exact_beyond_i64() {
    let max = 8 * Q24 - 1;
    let row = vec![max; 1024];
    let mut inputs = row.clone();
    inputs[0] -= 3;
    let dot = i128::from(max) * (1024 * i128::from(max) - 3);
    assert_eq!(low_bits(&row, &inputs), dot.rem_euclid(2 * Q));
    inputs.iter_mut().for_each(|x| *x = -*x);
    assert_eq!(low_bits(&row, &inputs), (-dot).rem_euclid(2 * Q));
}

#[test]
fn paired_half_steps_keep_their_low_part() {
    for sign in [1, -1] {
        let half = sign * Q24 / 2;
        let n = lift(/*native*/ 0, /*bias*/ 0, low_bits(&[half], &[1]));
        assert_eq!(round_even(n + n), i128::from(sign));
        assert_eq!(round_even(n) + round_even(n), 0);
    }
}
