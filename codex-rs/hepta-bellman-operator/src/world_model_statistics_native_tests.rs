use pretty_assertions::assert_eq;

use super::*;

#[test]
fn native_accumulation_and_mean_match_the_original_signed_rounding() {
    let scale = FixedQ32::ONE.raw();
    let cases = [
        vec![0],
        vec![0, 1],
        vec![1, 2],
        vec![0, -1],
        vec![-1, -2],
        vec![scale, scale, -scale, -scale, 1],
        vec![-scale, -scale, scale, scale, -1],
        vec![scale, -scale, scale - 1, -scale + 1, 3, 8, -4],
    ];
    for values in cases {
        let mut actual = Statistics::default();
        let mut sum = 0_i128;
        let mut minimum = i64::MAX;
        let mut maximum = i64::MIN;
        for (index, value) in values.into_iter().enumerate() {
            sum += i128::from(value);
            minimum = minimum.min(value);
            maximum = maximum.max(value);
            let count = u32::try_from(index + 1).unwrap();
            assert_eq!(actual.push(FixedQ32::from_raw(value)).unwrap(), count);
            assert_eq!(
                actual,
                Statistics {
                    count,
                    sum,
                    minimum: FixedQ32::from_raw(minimum),
                    maximum: FixedQ32::from_raw(maximum),
                }
            );
            let before = actual.clone();
            assert_eq!(
                actual.mean().unwrap(),
                FixedQ32::from_raw(super::super::round_ratio_i128(sum, i128::from(count)).unwrap())
            );
            assert_eq!(actual, before);
        }
    }
}

#[test]
fn original_qualified_sample_ceiling_allows_last_native_update_then_refuses() {
    let prior_count = u32::try_from(MAX_QUALIFIED_SAMPLES - 1).unwrap();
    let mut state = Statistics {
        count: prior_count,
        sum: i128::from(prior_count) * i128::from(FixedQ32::ONE.raw()),
        minimum: FixedQ32::ONE,
        maximum: FixedQ32::ONE,
    };
    assert_eq!(
        state.push(FixedQ32::ONE).unwrap() as usize,
        MAX_QUALIFIED_SAMPLES
    );
    assert_eq!(state.mean().unwrap(), FixedQ32::ONE);
    let before = state.clone();
    assert_eq!(state.push(FixedQ32::ZERO), Err(WorldModelError::Arithmetic));
    assert_eq!(state, before);
}

#[test]
fn invalid_host_state_and_outcome_leave_the_original_accumulator_unchanged() {
    let scale = FixedQ32::ONE.raw();
    let cases = [
        Statistics {
            count: 0,
            sum: 1,
            minimum: FixedQ32::ZERO,
            maximum: FixedQ32::ZERO,
        },
        Statistics {
            count: 1,
            sum: 1,
            minimum: FixedQ32::ZERO,
            maximum: FixedQ32::ZERO,
        },
        Statistics {
            count: 1,
            sum: i128::from(scale) + 1,
            minimum: FixedQ32::from_raw(scale + 1),
            maximum: FixedQ32::from_raw(scale + 1),
        },
    ];
    for mut state in cases {
        let before = state.clone();
        assert_eq!(state.push(FixedQ32::ZERO), Err(WorldModelError::Arithmetic));
        assert_eq!(state, before);
    }
    let mut state = Statistics::default();
    assert_eq!(state.mean(), Err(WorldModelError::Arithmetic));
    assert_eq!(
        state.push(FixedQ32::from_raw(-scale - 1)),
        Err(WorldModelError::Arithmetic)
    );
    assert_eq!(state, Statistics::default());
}

#[test]
fn typed_reply_rejects_extent_protocol_count_reserved_and_finalize_state_changes() {
    let mut state = Statistics::default();
    state.push(FixedQ32::ONE).unwrap();
    let source = state.encode(Operation::Mean, FixedQ32::ZERO).unwrap();
    let mut reply = [0_u8; OUTPUT_BYTES];
    let mut workspace = [0_u8; OUTPUT_BYTES];
    assert_eq!(
        codex_utils_hia_native::tabular_statistics(&source, &mut reply, &mut workspace).unwrap(),
        OUTPUT_BYTES as u32
    );
    assert!(
        state
            .decode(&reply[..63], Operation::Mean, FixedQ32::ZERO)
            .is_err()
    );
    for offset in [0, 8, 16, 32, 40, 56] {
        let mut changed = reply;
        changed[offset] ^= 1;
        assert!(
            state
                .decode(&changed, Operation::Mean, FixedQ32::ZERO)
                .is_err()
        );
    }
    let mut changed = reply;
    changed[48..56].copy_from_slice(&0_i64.to_le_bytes());
    assert!(
        state
            .decode(&changed, Operation::Mean, FixedQ32::ZERO)
            .is_err()
    );
}
