//! Positive, fixed-point readout on a separately pinned HRQ1 configuration.
//! This is a test-only input adapter, not a state migration.
use crate::cell_test_support::checked;
use codex_hepta_types::Digest32;
use std::fs;

const N: usize = 151;
const MASS: i128 = 1_i128 << 48;
const CAP: i128 = 1_i128 << 64;

fn round_even(acc: i128) -> i128 {
    let floor = acc.div_euclid(MASS);
    let rem = acc.rem_euclid(MASS);
    floor + i128::from(rem > MASS / 2 || (rem == MASS / 2 && floor % 2 != 0))
}

fn sum_q61(weights: &[i128], row: &[u8]) -> (i128, i128) {
    assert_eq!(weights.len(), N);
    assert_eq!(row.len(), N * 16);
    let mut acc = 0_i128;
    for (&coefficient, bytes) in weights.iter().zip(row.chunks_exact(16)) {
        let state = i128::from_be_bytes(checked(bytes.try_into()));
        assert!((-CAP..=CAP).contains(&state));
        let product = checked(state.checked_mul(coefficient).ok_or("product"));
        acc = checked(acc.checked_add(product).ok_or("partial sum"));
        assert!((-CAP * MASS..=CAP * MASS).contains(&acc));
    }
    (acc, round_even(acc))
}

#[test]
fn pinned_weights_and_exact_q61() {
    let pin = checked(fs::read("/tmp/positive428/config.pin"));
    let expected = Digest32::from_array(checked(pin.as_slice().try_into()));
    let hrq = checked(fs::read("/tmp/positive428/rates.hrq"));
    assert_eq!(hrq.len(), 896);
    let cfg = checked(crate::rate_reader::read_config(&hrq, expected));
    assert_eq!(checked(cfg.digest()), expected);
    assert_eq!(cfg.rates_q102.len(), 256);
    assert!(cfg.rates_q102[..N].iter().all(|&r| r > 0));
    assert!(cfg.rates_q102[..N].windows(2).all(|r| r[0] < r[1]));
    assert!(cfg.rates_q102[N..].iter().all(|&r| r == 0));
    let raw = checked(fs::read("/tmp/positive428/weights.u48"));
    assert_eq!(raw.len(), N * 6);
    assert_eq!(cfg.weights_digest, Digest32::of_bytes(&raw));
    assert_ne!(cfg.weights_digest, Digest32::of_bytes(b"weights"));
    let weights: Vec<i128> = raw
        .chunks_exact(6)
        .map(|chunk| chunk.iter().fold(0_i128, |v, &b| (v << 8) | i128::from(b)))
        .collect();
    assert!(weights.iter().all(|&w| w > 0));
    assert_eq!(weights.iter().sum::<i128>(), MASS);
    let rows = checked(fs::read("/tmp/positive428/states.i128"));
    assert_eq!(rows.len(), 183 * N * 16);
    let mut result = Vec::with_capacity(183 * 32);
    for (i, row) in rows.chunks_exact(N * 16).enumerate() {
        let (acc, y) = sum_q61(&weights, row);
        assert!((-CAP..=CAP).contains(&y));
        if i == 1 || i == 2 {
            let x = if i == 1 { CAP } else { -CAP };
            assert_eq!((acc, y), (x * MASS, x));
        }
        if i >= 171 {
            assert_eq!(acc.rem_euclid(MASS), MASS / 2);
            assert_eq!(y % 2, 0);
            assert_eq!(acc < 0, i < 177);
        }
        result.extend_from_slice(&acc.to_be_bytes());
        result.extend_from_slice(&y.to_be_bytes());
    }
    assert_eq!(result.len(), 183 * 32);
    checked(fs::write("/tmp/positive428/result", result));
}
