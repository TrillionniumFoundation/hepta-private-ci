use pretty_assertions::assert_eq;

use super::*;

fn counts(values: &[u32]) -> BTreeMap<StableId, u32> {
    values
        .iter()
        .enumerate()
        .map(|(index, count)| (StableId::new(format!("state-{index:04}")).unwrap(), *count))
        .collect()
}

fn compare_original(values: &[u32]) {
    let total = values.iter().copied().sum();
    let rows = counts(values);
    let expected = super::super::exact_probabilities(total, rows.clone()).unwrap();
    let actual = project(total, rows).unwrap();
    assert_eq!(actual, expected, "counts {values:?}");
}

fn native_reply(values: &[u32]) -> (u32, Vec<(StableId, u32)>, Vec<u8>) {
    let total = values.iter().copied().sum();
    let rows = counts(values).into_iter().collect::<Vec<_>>();
    let source = encode(total, &rows).unwrap();
    let mut output = vec![0xA5; HEADER_BYTES + rows.len() * REPLY_ROW_BYTES];
    let mut workspace = vec![0x5A; rows.len() * WORKSPACE_ROW_BYTES];
    let written =
        codex_utils_hia_native::world_model_probabilities(&source, &mut output, &mut workspace)
            .unwrap();
    assert_eq!(written as usize, output.len());
    assert!(decode(total, &rows, &output).is_ok());
    (total, rows, output)
}

#[test]
fn native_probability_projection_matches_original_for_every_admitted_denominator() {
    compare_original(&[1]);
    for total in 2..=MAX_QUALIFIED_SAMPLES as u32 {
        compare_original(&[1, total - 1]);
        if total > 2 {
            compare_original(&[total - 1, 1]);
        }
    }
}

#[test]
fn native_probability_projection_preserves_all_small_compositions_and_stable_ties() {
    for total in 1_u32..=12 {
        for separators in 0..(1_u32 << (total - 1)) {
            let mut values = Vec::new();
            let mut count = 1;
            for position in 0..total - 1 {
                if separators & (1 << position) != 0 {
                    values.push(count);
                    count = 1;
                } else {
                    count += 1;
                }
            }
            values.push(count);
            compare_original(&values);
        }
    }
    for branches in 1..=MAX_BRANCHES_PER_STATE_ACTION {
        compare_original(&vec![1; branches]);
    }
}

#[test]
fn native_probability_projection_preserves_both_original_resource_ceilings() {
    compare_original(&[MAX_QUALIFIED_SAMPLES as u32]);
    compare_original(&vec![64; MAX_BRANCHES_PER_STATE_ACTION]);
    let remainder = MAX_QUALIFIED_SAMPLES - MAX_BRANCHES_PER_STATE_ACTION + 1;
    let mut values = vec![1; MAX_BRANCHES_PER_STATE_ACTION];
    values[0] = remainder as u32;
    compare_original(&values);
    values.reverse();
    compare_original(&values);
    compare_original(&[32_767, 32_769]);
}

#[test]
fn probability_boundary_rejects_native_extent_header_echo_and_sum_corruption() {
    let (total, rows, output) = native_reply(&[2, 1]);
    assert!(decode(total, &rows, &output[..output.len() - 1]).is_err());
    let mut extended = output.clone();
    extended.push(0);
    assert!(decode(total, &rows, &extended).is_err());
    for offset in [0, 8, 16, 24, HEADER_BYTES, HEADER_BYTES + REPLY_ROW_BYTES] {
        let mut changed = output.clone();
        changed[offset] ^= 1;
        assert!(decode(total, &rows, &changed).is_err(), "offset {offset}");
    }
    for probability in [0_u64, Q32_SCALE, u64::MAX] {
        let mut changed = output.clone();
        changed[HEADER_BYTES + WORD_BYTES..HEADER_BYTES + REPLY_ROW_BYTES]
            .copy_from_slice(&probability.to_le_bytes());
        assert!(decode(total, &rows, &changed).is_err());
    }
    let mut changed = output;
    let left = changed[HEADER_BYTES + WORD_BYTES..HEADER_BYTES + REPLY_ROW_BYTES].to_vec();
    let right = changed
        [HEADER_BYTES + REPLY_ROW_BYTES + WORD_BYTES..HEADER_BYTES + 2 * REPLY_ROW_BYTES]
        .to_vec();
    changed[HEADER_BYTES + WORD_BYTES..HEADER_BYTES + REPLY_ROW_BYTES].copy_from_slice(&right);
    changed[HEADER_BYTES + REPLY_ROW_BYTES + WORD_BYTES..HEADER_BYTES + 2 * REPLY_ROW_BYTES]
        .copy_from_slice(&left);
    assert!(decode(total, &rows, &changed).is_err());
}

#[test]
fn probability_boundary_rejects_wrong_stable_tie_even_when_sum_and_local_quotas_match() {
    let (total, rows, mut output) = native_reply(&[1, 1, 1]);
    let first = HEADER_BYTES + WORD_BYTES;
    let second = first + REPLY_ROW_BYTES;
    let a = output[first..first + WORD_BYTES].to_vec();
    let b = output[second..second + WORD_BYTES].to_vec();
    assert_ne!(a, b);
    output[first..first + WORD_BYTES].copy_from_slice(&b);
    output[second..second + WORD_BYTES].copy_from_slice(&a);
    assert_eq!(
        decode(total, &rows, &output),
        Err(WorldModelError::Arithmetic)
    );
}

#[test]
fn probability_native_refusal_and_tail_changes_cannot_fall_back_or_retry() {
    let mut calls = 0;
    let failed = project_with(3, counts(&[2, 1]), |_, _, _| {
        calls += 1;
        Err(NativeAbiError::InvalidRequest)
    });
    assert_eq!(failed, Err(WorldModelError::Arithmetic));
    assert_eq!(calls, 1);
    for corrupt_workspace in [false, true] {
        let failed = project_with(3, counts(&[2, 1]), |source, output, workspace| {
            let written =
                codex_utils_hia_native::world_model_probabilities(source, output, workspace)?;
            let target = if corrupt_workspace { workspace } else { output };
            let tail = target.len() - 1;
            target[tail] ^= 1;
            Ok(written)
        });
        assert_eq!(failed, Err(WorldModelError::Arithmetic));
    }
}

#[test]
fn probability_invalid_host_counts_refuse_before_native_execution() {
    let cases = [
        (0, Vec::new()),
        (0, vec![1]),
        (3, vec![0, 3]),
        (3, vec![1, 1]),
        (3, vec![2, 2]),
        (65_537, vec![65_537]),
        (1_025, vec![1; MAX_BRANCHES_PER_STATE_ACTION + 1]),
    ];
    for (total, values) in cases {
        let mut calls = 0;
        let result = project_with(total, counts(&values), |_, _, _| {
            calls += 1;
            Err(NativeAbiError::InvalidRequest)
        });
        assert_eq!(result, Err(WorldModelError::Arithmetic));
        assert_eq!(calls, 0);
    }
}
