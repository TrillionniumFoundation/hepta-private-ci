use pretty_assertions::assert_eq;

use super::*;

fn state(group: &CellAccumulator) -> (usize, i128, Option<FixedQ32>, Option<FixedQ32>) {
    (group.count, group.sum, group.minimum, group.maximum)
}

#[test]
fn actual_native_updates_keep_full_signed_statistics_and_original_ties_even_mean() {
    let cases = [
        vec![i64::MIN],
        vec![i64::MAX],
        vec![i64::MIN, i64::MAX],
        vec![0, 1],
        vec![1, 2],
        vec![-1, 0],
        vec![-2, -1],
        vec![i64::MIN, i64::MIN, i64::MAX],
        vec![i64::MAX, i64::MAX, i64::MIN],
        vec![i64::MIN, i64::MAX, -1, 1, 0],
    ];
    for values in cases {
        let mut group = CellAccumulator::default();
        for (index, &value) in values.iter().enumerate() {
            push(&mut group, FixedQ32::from_raw(value)).expect("native statistics update");
            let prefix = &values[..=index];
            assert_eq!(group.count, prefix.len());
            assert_eq!(
                group.sum,
                prefix.iter().copied().map(i128::from).sum::<i128>()
            );
            assert_eq!(
                group.minimum,
                prefix.iter().copied().min().map(FixedQ32::from_raw)
            );
            assert_eq!(
                group.maximum,
                prefix.iter().copied().max().map(FixedQ32::from_raw)
            );
            assert!(group.evidence.is_empty());
            let before = state(&group);
            let expected = super::super::round_ratio(group.sum, group.count as i128)
                .expect("original rounding");
            assert_eq!(
                i128::from(mean(&group).expect("native mean").raw()),
                expected
            );
            assert_eq!(state(&group), before);
        }
    }
}

#[test]
fn original_sample_limit_allows_last_update_and_refuses_an_extra_update_atomically() {
    for value in [i64::MIN, -1, 0, 1, i64::MAX] {
        let count = MAX_QUALIFIED_SAMPLES - 1;
        let mut group = CellAccumulator {
            count,
            sum: (count as i128) * i128::from(value),
            minimum: Some(FixedQ32::from_raw(value)),
            maximum: Some(FixedQ32::from_raw(value)),
            evidence: Vec::new(),
        };
        push(&mut group, FixedQ32::from_raw(value)).expect("last admitted native update");
        assert_eq!(group.count, MAX_QUALIFIED_SAMPLES);
        assert_eq!(mean(&group), Ok(FixedQ32::from_raw(value)));
        let before = state(&group);
        assert_eq!(
            push(&mut group, FixedQ32::ZERO),
            Err(LearnedOperatorError::Arithmetic)
        );
        assert_eq!(state(&group), before);
    }
}

#[test]
fn invalid_accumulator_is_rejected_without_changing_the_original_state() {
    let mut empty = CellAccumulator::default();
    assert_eq!(mean(&empty), Err(LearnedOperatorError::Arithmetic));
    empty.sum = 1;
    let before = state(&empty);
    assert_eq!(
        push(&mut empty, FixedQ32::ZERO),
        Err(LearnedOperatorError::Arithmetic)
    );
    assert_eq!(state(&empty), before);
    let mut impossible = CellAccumulator {
        count: 2,
        sum: 3,
        minimum: Some(FixedQ32::ZERO),
        maximum: Some(FixedQ32::from_raw(1)),
        evidence: Vec::new(),
    };
    let before = state(&impossible);
    assert_eq!(
        push(&mut impossible, FixedQ32::ZERO),
        Err(LearnedOperatorError::Arithmetic)
    );
    assert_eq!(mean(&impossible), Err(LearnedOperatorError::Arithmetic));
    assert_eq!(state(&impossible), before);
}

#[test]
fn unrounded_sum_bounds_reject_invalid_states_atomically() {
    for count in [2_usize, 3, 4, 7, MAX_QUALIFIED_SAMPLES - 1] {
        for boundary in [i64::MIN, -2, -1, 0, 1, 2, i64::MAX] {
            for displacement in [-1_i128, 1] {
                let mut group = CellAccumulator {
                    count,
                    sum: (count as i128) * i128::from(boundary) + displacement,
                    minimum: Some(FixedQ32::from_raw(boundary)),
                    maximum: Some(FixedQ32::from_raw(boundary)),
                    evidence: Vec::new(),
                };
                let before = state(&group);
                for sample in [i64::MIN, -1, 0, 1, i64::MAX] {
                    let sample = FixedQ32::from_raw(sample);
                    assert_eq!(
                        encode(&group, UPDATE, sample),
                        Err(LearnedOperatorError::Arithmetic)
                    );
                    assert_eq!(
                        push(&mut group, sample),
                        Err(LearnedOperatorError::Arithmetic)
                    );
                    assert_eq!(state(&group), before);
                }
                assert_eq!(
                    encode(&group, MEAN, FixedQ32::ZERO),
                    Err(LearnedOperatorError::Arithmetic)
                );
                assert_eq!(mean(&group), Err(LearnedOperatorError::Arithmetic));
                assert_eq!(state(&group), before);
                assert!(group.evidence.is_empty());
            }
        }
    }
}

#[test]
fn typed_reply_checks_extent_header_count_state_and_finalize_preservation() {
    let mut group = CellAccumulator::default();
    push(&mut group, FixedQ32::from_raw(-1)).expect("first update");
    push(&mut group, FixedQ32::ZERO).expect("second update");
    let source = encode(&group, MEAN, FixedQ32::ZERO).expect("valid mean frame");
    let mut output = [0xa5; OUTPUT_BYTES];
    let mut workspace = [0; WORKSPACE_BYTES];
    assert_eq!(
        codex_utils_hia_native::tabular_statistics(&source, &mut output, &mut workspace)
            .expect("actual native mean reply"),
        OUTPUT_BYTES as u32
    );
    assert_eq!(
        decode(&output, &group, MEAN, FixedQ32::ZERO).unwrap().mean,
        FixedQ32::ZERO
    );
    for extent in 0..OUTPUT_BYTES {
        assert_eq!(
            decode(&output[..extent], &group, MEAN, FixedQ32::ZERO),
            Err(LearnedOperatorError::Arithmetic)
        );
    }
    let mut extra = output.to_vec();
    extra.push(0);
    assert_eq!(
        decode(&extra, &group, MEAN, FixedQ32::ZERO),
        Err(LearnedOperatorError::Arithmetic)
    );
    for (offset, value) in [
        (0, 2_u64),
        (8, 0),
        (8, 3),
        (8, u64::MAX),
        (16, 0),
        (24, 0),
        (32, 0),
        (40, 1),
        (48, 1),
        (56, 1),
    ] {
        let mut altered = output;
        altered[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        assert_eq!(
            decode(&altered, &group, MEAN, FixedQ32::ZERO),
            Err(LearnedOperatorError::Arithmetic)
        );
    }
    let before = state(&group);
    assert_eq!(
        decode(&output, &group, 2, FixedQ32::ZERO),
        Err(LearnedOperatorError::Arithmetic)
    );
    assert_eq!(
        decode(&output, &group, MEAN, FixedQ32::from_raw(1)),
        Err(LearnedOperatorError::Arithmetic)
    );
    assert_eq!(state(&group), before);
}
