use super::*;

fn row() -> ResearchDriftRowV1 {
    ResearchDriftRowV1 {
        row_id: 7, outcomes: 2, samples: 10, radius_bits: 3, drift_units: 16,
    }
}

fn comparison(value: ResearchDriftRowV1) -> ResearchDriftComparisonV1 {
    ResearchDriftComparisonV1 {
        row_id: value.row_id, outcomes: value.outcomes, samples: value.samples,
        radius_bits: value.radius_bits, statistical_numerator: 0,
        candidate_numerator: 0, proxy_numerator: 0,
    }
}

fn update(value: ResearchDriftRowV1) -> ResearchDriftUpdateV1 {
    ResearchDriftUpdateV1 {
        row_id: value.row_id, next_samples: value.samples,
        radius_bits: value.radius_bits, drift_numerator: 0,
    }
}

#[test]
fn hand_anchor_and_outward_combination() {
    let before = row();
    let next = research_drift_update_v1(&[before], &[ResearchDriftUpdateV1 {
        next_samples: 11, drift_numerator: 1, ..update(before)
    }]).unwrap();
    assert_eq!(next, vec![ResearchDriftRowV1 { samples: 11, drift_units: 27, ..before }]);
    assert_eq!(research_drift_radius_v1(&next[0], &comparison(next[0])).unwrap(),
        ResearchDriftRadiusV1 { row_id: 7, samples: 11, numerator: 3, denominator: 8, informative: true });
}

#[test]
fn unsampled_rows_receive_drift_and_inputs_stay_unchanged() {
    let before = [row(), ResearchDriftRowV1 { row_id: 9, samples: 4, drift_units: 2, ..row() }];
    let saved = before;
    let actual = research_drift_update_v1(&before, &[
        ResearchDriftUpdateV1 { drift_numerator: 1, ..update(before[0]) },
        ResearchDriftUpdateV1 { next_samples: 5, drift_numerator: 2, ..update(before[1]) },
    ]).unwrap();
    assert_eq!(actual, vec![
        ResearchDriftRowV1 { drift_units: 26, ..before[0] },
        ResearchDriftRowV1 { samples: 5, drift_units: 12, ..before[1] },
    ]);
    assert_eq!(before, saved);
}

#[test]
fn saturation_retains_uncertainty_and_new_samples_dilute_it() {
    let start = ResearchDriftRowV1 { drift_units: 80, ..row() };
    let mut current = start;
    for next_samples in [11, 12] {
        current = research_drift_update_v1(&[current], &[ResearchDriftUpdateV1 {
            next_samples, ..update(current)
        }]).unwrap()[0];
    }
    assert_eq!(current, ResearchDriftRowV1 { samples: 12, ..start });
    assert_eq!(research_drift_radius_v1(&current, &comparison(current)).unwrap(),
        ResearchDriftRadiusV1 { row_id: 7, samples: 12, numerator: 7, denominator: 8, informative: true });
}

#[test]
fn zero_samples_singletons_and_scope_are_checked_before_return() {
    let empty = ResearchDriftRowV1 { samples: 0, drift_units: 0, ..row() };
    assert_eq!(research_drift_radius_v1(&empty, &comparison(empty)).unwrap(),
        ResearchDriftRadiusV1 { row_id: 7, samples: 0, numerator: 8, denominator: 8, informative: false });
    let singleton = ResearchDriftRowV1 { outcomes: 1, ..empty };
    assert_eq!(research_drift_radius_v1(&singleton, &comparison(singleton)).unwrap(),
        ResearchDriftRadiusV1 { row_id: 7, samples: 0, numerator: 0, denominator: 8, informative: true });
    assert_eq!(research_drift_radius_v1(&singleton, &ResearchDriftComparisonV1 {
        samples: 1, ..comparison(singleton)
    }), Err(ResearchDriftErrorV1::StatisticalScope));
    assert_eq!(research_drift_radius_v1(&singleton, &ResearchDriftComparisonV1 {
        candidate_numerator: 9, ..comparison(singleton)
    }), Err(ResearchDriftErrorV1::ComparisonBound));
}

#[test]
fn maximum_admitted_counts_and_precision_remain_exact() {
    let q = 1_u64 << 20;
    let before = ResearchDriftRowV1 {
        samples: 999_999_999, radius_bits: 20, drift_units: 999_999_999 * q, ..row()
    };
    let after = research_drift_update_v1(&[before], &[ResearchDriftUpdateV1 {
        next_samples: 1_000_000_000, drift_numerator: q, ..update(before)
    }]).unwrap()[0];
    assert_eq!(after, ResearchDriftRowV1 {
        samples: 1_000_000_000, drift_units: 1_000_000_000 * q, ..before
    });
    assert_eq!(research_drift_radius_v1(&after, &comparison(after)).unwrap(),
        ResearchDriftRadiusV1 { row_id: 7, samples: 1_000_000_000, numerator: q, denominator: q, informative: false });
}

#[test]
fn invalid_domains_counts_and_precisions_are_refused() {
    for (invalid, error) in [
        (ResearchDriftRowV1 { outcomes: 0, ..row() }, ResearchDriftErrorV1::OutcomeWidth),
        (ResearchDriftRowV1 { radius_bits: 21, ..row() }, ResearchDriftErrorV1::RadiusBits),
        (ResearchDriftRowV1 { samples: u64::MAX, ..row() }, ResearchDriftErrorV1::SampleCount),
        (ResearchDriftRowV1 { drift_units: u64::MAX, ..row() }, ResearchDriftErrorV1::LedgerBound),
    ] {
        assert_eq!(research_drift_update_v1(&[invalid], &[update(invalid)]), Err(error));
    }
    for (invalid, error) in [
        (ResearchDriftUpdateV1 { row_id: 8, ..update(row()) }, ResearchDriftErrorV1::RowIdentity),
        (ResearchDriftUpdateV1 { radius_bits: 4, ..update(row()) }, ResearchDriftErrorV1::RadiusBits),
        (ResearchDriftUpdateV1 { next_samples: 9, ..update(row()) }, ResearchDriftErrorV1::CountStep),
        (ResearchDriftUpdateV1 { next_samples: 12, ..update(row()) }, ResearchDriftErrorV1::CountStep),
        (ResearchDriftUpdateV1 { next_samples: u64::MAX, ..update(row()) }, ResearchDriftErrorV1::SampleCount),
        (ResearchDriftUpdateV1 { drift_numerator: 9, ..update(row()) }, ResearchDriftErrorV1::DriftBound),
    ] {
        assert_eq!(research_drift_update_v1(&[row()], &[invalid]), Err(error));
    }
}

#[test]
fn duplicate_missing_and_late_invalid_rows_cannot_partially_update() {
    assert_eq!(research_drift_update_v1(&[], &[]), Err(ResearchDriftErrorV1::RowWidth));
    assert_eq!(research_drift_update_v1(&[row()], &[]), Err(ResearchDriftErrorV1::RowWidth));
    assert_eq!(research_drift_update_v1(&[row(), row()], &[update(row()), update(row())]),
        Err(ResearchDriftErrorV1::DuplicateRow));
    let before = [row(), ResearchDriftRowV1 { row_id: 9, ..row() }];
    let saved = before;
    assert_eq!(research_drift_update_v1(&before, &[
        ResearchDriftUpdateV1 { next_samples: 11, ..update(before[0]) },
        ResearchDriftUpdateV1 { drift_numerator: 9, ..update(before[1]) },
    ]), Err(ResearchDriftErrorV1::DriftBound));
    assert_eq!(before, saved);
}

#[test]
fn the_single_sample_clock_rejects_two_simultaneous_increments() {
    let before = [row(), ResearchDriftRowV1 { row_id: 9, ..row() }];
    let changes: Vec<_> = before.iter().map(|value| ResearchDriftUpdateV1 {
        next_samples: value.samples + 1, ..update(*value)
    }).collect();
    assert_eq!(research_drift_update_v1(&before, &changes), Err(ResearchDriftErrorV1::MultipleSamples));
}

#[test]
fn exhaustive_binary_law_paths_bound_the_actual_history_distance() {
    fn visit(row: ResearchDriftRowV1, law: u64, history: &[u64], depth: u8) -> u64 {
        if depth == 0 { return 0; }
        let mut checked = 0;
        for sampled in [0_u64, 1] {
            for next_law in 0_u64..=4 {
                let mut next_history = history.to_vec();
                if sampled == 1 { next_history.push(law); }
                let next = research_drift_update_v1(&[row], &[ResearchDriftUpdateV1 {
                    next_samples: row.samples + sampled,
                    drift_numerator: law.abs_diff(next_law), ..update(row)
                }]).unwrap()[0];
                let distance: u64 = next_history.iter().map(|old| old.abs_diff(next_law)).sum();
                assert!(distance <= next.drift_units);
                assert!(next.drift_units <= next.samples * 4);
                if next.samples > 0 {
                    let bound = research_drift_radius_v1(&next, &comparison(next)).unwrap();
                    let total: u64 = next_history.iter().sum();
                    assert!(bound.numerator * next.samples >= (next_law * next.samples).abs_diff(total));
                }
                checked += 1 + visit(next, next_law, &next_history, depth - 1);
            }
        }
        checked
    }
    let start = ResearchDriftRowV1 { samples: 0, drift_units: 0, radius_bits: 2, ..row() };
    let checked: u64 = (0..=4).map(|law| visit(start, law, &[], /*depth*/ 4)).sum();
    assert_eq!(checked, 55_550);
}

#[test]
fn candidate_and_proxy_bounds_affect_only_the_comparison() {
    let before = row();
    let cmp = ResearchDriftComparisonV1 {
        statistical_numerator: 1, candidate_numerator: 1, proxy_numerator: 2, ..comparison(before)
    };
    assert_eq!(research_drift_radius_v1(&before, &cmp).unwrap(),
        ResearchDriftRadiusV1 { row_id: 7, samples: 10, numerator: 6, denominator: 8, informative: true });
    assert_eq!(before, row());
    assert_eq!(research_drift_radius_v1(&before, &ResearchDriftComparisonV1 {
        proxy_numerator: 8, ..cmp
    }).unwrap(), ResearchDriftRadiusV1 {
        row_id: 7, samples: 10, numerator: 8, denominator: 8, informative: false
    });
}

