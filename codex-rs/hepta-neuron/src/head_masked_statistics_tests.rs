use super::*;
use pretty_assertions::assert_eq;

fn contract(actions: &[&str], feature_width: usize) -> HeadLearningContractV1 {
    let pin = Digest32::of_bytes(b"fixed-meaning;selected-SSE;zero-prior;lambda=1;bias-included");
    HeadLearningContractV1 {
        encoder_digest: pin,
        feature_schema_digest: pin,
        normalization_digest: pin,
        target_units_digest: pin,
        objective_digest: pin,
        prior_digest: pin,
        generation: Generation::new(/*value*/ 1).expect("generation"),
        feature_width,
        action_ids: actions
            .iter()
            .map(|id| StableId::new(*id).expect("action"))
            .collect(),
    }
}

fn row(sample: &str, action: &str, features: &[i64], value: i64) -> HeadSelectedActionRowV1 {
    HeadSelectedActionRowV1 {
        sample_id: Digest32::of_bytes(sample.as_bytes()),
        selected_action_id: StableId::new(action).expect("action"),
        features_q24: features.iter().map(|x| x * Q24).collect(),
        target: HeadActionTargetV1::Observed {
            value_q24: value * Q24,
        },
    }
}

fn moments<'a>(stats: &'a MaskedHeadStatisticsV1, action: &str) -> &'a HeadActionMomentsV1 {
    stats
        .action(&StableId::new(action).expect("action"))
        .expect("known action")
}

fn sse_q48(m: &HeadActionMomentsV1, coefficients: &[i128]) -> i128 {
    let mut value = m.target_energy_q48();
    for (i, x) in coefficients.iter().enumerate() {
        value -= 2 * x * m.rhs_q48()[i];
        for (j, y) in coefficients.iter().enumerate() {
            value += x * m.gram_q48()[i * coefficients.len() + j] * y;
        }
    }
    value
}

#[test]
fn selected_action_ridge_order_differs_from_missing_zero_fill_misuse() {
    let rows: Vec<_> = (0..100)
        .map(|i| {
            let (action, value) = if i < 90 { ("A", 1) } else { ("B", 2) };
            row(&i.to_string(), action, &[0], value)
        })
        .collect();
    let stats =
        MaskedHeadStatisticsV1::from_rows(contract(&["A", "B", "C"], /*feature_width*/ 1), &rows)
            .expect("moments");
    let (a, b) = (moments(&stats, "A"), moments(&stats, "B"));
    let unit = i128::from(Q24).pow(2);
    assert_eq!(
        (
            stats.sample_count(),
            a.selected_count(),
            a.observed_count(),
            b.observed_count()
        ),
        (100, 90, 90, 10)
    );
    // Explicit feature 0 leaves the appended bias as the scalar h=1.
    assert_eq!(
        (a.rhs_q48()[1] / unit, a.gram_q48()[3] / unit + 1),
        (90, 91)
    );
    assert_eq!(
        (b.rhs_q48()[1] / unit, b.gram_q48()[3] / unit + 1),
        (20, 11)
    );
    assert!(b.rhs_q48()[1] * (a.gram_q48()[3] + unit) > a.rhs_q48()[1] * (b.gram_q48()[3] + unit));
    let shared_gram = a.gram_q48()[3] + b.gram_q48()[3];
    assert_eq!(
        (
            a.rhs_q48()[1] / unit,
            b.rhs_q48()[1] / unit,
            shared_gram / unit + 1
        ),
        (90, 20, 101)
    );
    assert!(a.rhs_q48()[1] > b.rhs_q48()[1]);
    assert_eq!(
        (a.target_energy_q48() / unit, b.target_energy_q48() / unit),
        (90, 40)
    );
    assert_eq!(
        moments(&stats, "C").observation_status(),
        HeadActionObservationStatusV1::UnlearnedNoObservedOutcomes
    );
}

#[test]
fn permutation_and_associative_shards_preserve_full_moments_and_objective() {
    let mut rows = vec![
        row("1", "A", &[1, 0], /*value*/ 1),
        row("2", "B", &[0, 1], /*value*/ 2),
        row("3", "A", &[1, 1], /*value*/ 3),
        row("4", "B", &[-1, 2], /*value*/ -1),
        row("5", "A", &[2, -1], /*value*/ 0),
        row("6", "B", &[2, 2], /*value*/ 0),
    ];
    rows[5].target = HeadActionTargetV1::Missing;
    let base = contract(&["A", "B", "C"], /*feature_width*/ 2);
    let central = MaskedHeadStatisticsV1::from_rows(base.clone(), &rows).expect("central");
    let empty = MaskedHeadStatisticsV1::from_rows(base.clone(), &[]).expect("identity");
    let first = MaskedHeadStatisticsV1::from_rows(base.clone(), &rows[..2]).expect("first");
    let second = MaskedHeadStatisticsV1::from_rows(
        contract(&["C", "B", "A"], /*feature_width*/ 2),
        &rows[2..4],
    )
    .expect("second");
    let third = MaskedHeadStatisticsV1::from_rows(base, &rows[4..]).expect("third");
    let aligned = empty.merge_permuted(&second, &[2, 1, 0]).expect("align");
    let left = first
        .merge_permuted(&second, &[2, 1, 0])
        .expect("merge")
        .merge_exact(&third)
        .expect("merge");
    let right = first
        .merge_exact(&aligned.merge_exact(&third).expect("merge"))
        .expect("merge");
    assert_eq!((&left, &right), (&central, &central));
    let w = [2_i128, -1, 3];
    let prior = w.iter().map(|x| x * x).sum::<i128>() * i128::from(Q24).pow(2);
    for action in ["A", "B", "C"] {
        let direct = rows
            .iter()
            .filter(|r| r.selected_action_id.as_str() == action)
            .map(|r| match r.target {
                HeadActionTargetV1::Missing => 0,
                HeadActionTargetV1::Observed { value_q24 } => {
                    let prediction = r
                        .features_q24
                        .iter()
                        .map(|x| i128::from(*x))
                        .chain([i128::from(Q24)])
                        .zip(w)
                        .map(|(x, coefficient)| x * coefficient)
                        .sum::<i128>();
                    (prediction - i128::from(value_q24)).pow(2)
                }
            })
            .sum::<i128>();
        let local_sum = [&first, &second, &third]
            .iter()
            .map(|s| sse_q48(moments(s, action), &w))
            .sum::<i128>();
        assert_eq!(
            sse_q48(moments(&central, action), &w) + prior,
            direct + prior
        );
        assert_eq!(local_sum + prior, direct + prior);
        assert_ne!(local_sum + 3 * prior, direct + prior);
    }
}

#[test]
fn missing_zero_unknown_and_empty_are_distinct() {
    let base = contract(&["A", "B", "C"], /*feature_width*/ 1);
    let mut rows = vec![
        row("m", "A", &[1], /*value*/ 0),
        row("z", "A", &[2], /*value*/ 0),
        row("b", "B", &[3], /*value*/ 0),
    ];
    rows[0].target = HeadActionTargetV1::Missing;
    rows[2].target = HeadActionTargetV1::Missing;
    let stats = MaskedHeadStatisticsV1::from_rows(base.clone(), &rows).expect("moments");
    let unit = i128::from(Q24).pow(2);
    assert_eq!(
        moments(&stats, "A"),
        &HeadActionMomentsV1 {
            selected_count: 2,
            observed_count: 1,
            gram_q48: vec![4 * unit, 2 * unit, 2 * unit, unit],
            rhs_q48: vec![0, 0],
            target_energy_q48: 0,
        }
    );
    assert_eq!(
        moments(&stats, "A").observation_status(),
        HeadActionObservationStatusV1::ObservationsAvailable
    );
    assert_eq!(
        (
            moments(&stats, "B").selected_count(),
            moments(&stats, "B").observed_count(),
            moments(&stats, "C").selected_count()
        ),
        (1, 0, 0)
    );
    assert!(
        stats
            .action(&StableId::new("unknown").expect("id"))
            .is_none()
    );
    let empty = MaskedHeadStatisticsV1::from_rows(base, &[]).expect("empty");
    assert_eq!(
        (stats.merge_exact(&empty), empty.merge_exact(&stats)),
        (Ok(stats.clone()), Ok(stats))
    );
}

#[test]
fn invalid_merges_preserve_inputs_and_missing_cannot_be_repaired_by_replay() {
    let base = contract(&["A", "B"], /*feature_width*/ 1);
    let mut missing = row("same", "A", &[1], /*value*/ 0);
    missing.target = HeadActionTargetV1::Missing;
    let left = MaskedHeadStatisticsV1::from_rows(base.clone(), &[missing.clone()]).expect("left");
    for action in ["A", "B"] {
        let observed = row("same", action, &[2], /*value*/ 1);
        let source =
            MaskedHeadStatisticsV1::from_rows(base.clone(), &[observed.clone()]).expect("source");
        let before = (left.clone(), source.clone());
        assert_eq!(
            left.merge_exact(&source),
            Err(HeadLearningErrorV1::DuplicateSample)
        );
        assert_eq!((left.clone(), source), before);
        assert_eq!(
            MaskedHeadStatisticsV1::from_rows(base.clone(), &[missing.clone(), observed]),
            Err(HeadLearningErrorV1::DuplicateSample)
        );
    }
    let swapped = MaskedHeadStatisticsV1::from_rows(
        contract(&["B", "A"], /*feature_width*/ 1),
        &[row("new", "B", &[2], /*value*/ 1)],
    )
    .expect("swapped");
    let before = (left.clone(), swapped.clone());
    assert_eq!(
        left.merge_exact(&swapped),
        Err(HeadLearningErrorV1::ContractMismatch)
    );
    for mapping in [vec![0, 1], vec![1, 1], vec![1], vec![1, 2]] {
        assert_eq!(
            left.merge_permuted(&swapped, &mapping),
            Err(HeadLearningErrorV1::InvalidPermutation)
        );
    }
    assert_eq!((left.clone(), swapped), before);
    for changed in [
        HeadLearningContractV1 {
            prior_digest: Digest32::of_bytes(b"other-prior"),
            ..base.clone()
        },
        HeadLearningContractV1 {
            target_units_digest: Digest32::of_bytes(b"other-unit"),
            ..base.clone()
        },
        HeadLearningContractV1 {
            generation: Generation::new(/*value*/ 2).expect("generation"),
            ..base
        },
    ] {
        let source = MaskedHeadStatisticsV1::from_rows(changed, &[]).expect("identity");
        let before = (left.clone(), source.clone());
        assert_eq!(
            left.merge_exact(&source),
            Err(HeadLearningErrorV1::ContractMismatch)
        );
        assert_eq!((left.clone(), source), before);
    }
}

#[test]
fn invalid_rows_and_missing_capacity_are_rejected() {
    let base = contract(&["A"], /*feature_width*/ 1);
    let mut invalid = vec![row("one", "A", &[1], /*value*/ 1); 5];
    invalid[0].sample_id = Digest32::ZERO;
    invalid[1].selected_action_id = StableId::new("unknown").expect("id");
    invalid[2].features_q24.clear();
    invalid[3].features_q24[0] = MAX_CELL_HEAD_Q24_V1 + 1;
    invalid[3].target = HeadActionTargetV1::Missing;
    invalid[4].target = HeadActionTargetV1::Observed {
        value_q24: MAX_CELL_HEAD_Q24_V1 + 1,
    };
    for bad in invalid {
        assert_eq!(
            MaskedHeadStatisticsV1::from_rows(base.clone(), &[bad]),
            Err(HeadLearningErrorV1::InvalidRow)
        );
    }
    let rows: Vec<_> = (0..MAX_ROWS)
        .map(|i| {
            let mut value = row(&i.to_string(), "A", &[0], /*value*/ 0);
            value.target = HeadActionTargetV1::Missing;
            value
        })
        .collect();
    let full = MaskedHeadStatisticsV1::from_rows(base.clone(), &rows).expect("full");
    let extra = MaskedHeadStatisticsV1::from_rows(base, &[row("extra", "A", &[0], /*value*/ 1)])
        .expect("extra");
    let before = (full.clone(), extra.clone());
    assert_eq!(
        (
            full.sample_count(),
            moments(&full, "A").selected_count(),
            moments(&full, "A").observed_count()
        ),
        (MAX_ROWS, MAX_ROWS, 0)
    );
    assert_eq!(full.merge_exact(&extra), Err(HeadLearningErrorV1::Capacity));
    assert_eq!((full, extra), before);
}
