use super::ResearchLazyDriftAdvanceV1 as Advance;
use super::ResearchLazyDriftErrorV1 as Error;
use super::ResearchLazyDriftObservationV1 as Observation;
use super::ResearchLazyDriftRowV1 as Row;
use super::ResearchSharedDriftBucketV1 as Bucket;
use super::ResearchSharedDriftClockV1 as Clock;
use super::ResearchSharedDriftEditV1 as Edit;
use super::MAX_SAMPLES;
use super::research_advance_shared_drift_v1 as advance;
use super::research_lazy_drift_view_v1 as view;
use super::research_new_lazy_drift_row_v1 as new_row;
use super::research_shared_drift_clock_v1 as new_clock;

const BUCKET: Bucket = Bucket {
    clock_id: 71,
    epoch: 4,
    bucket_id: 19,
    outcomes: 2,
    radius_bits: 3,
};

fn edit(clock: Clock, a: u64, sampled_row_id: Option<u64>) -> Edit {
    Edit {
        bucket: clock.bucket,
        expected_tick: clock.tick,
        expected_cumulative: clock.cumulative,
        drift_numerator: a,
        sampled_row_id,
    }
}

#[test]
fn materializes_old_count_before_current_sample_and_edit() {
    let clock = Clock { bucket: BUCKET, tick: 3, cumulative: 3 };
    let row = Row { bucket: BUCKET, row_id: 7, samples: 10, drift_units: 16,
        saved_tick: 1, saved_cumulative: 1 };
    std::assert_eq!(view(&clock, &row), Ok(Row { drift_units: 36, saved_tick: 3,
        saved_cumulative: 3, ..row }));
    let request = edit(clock, /*a*/ 1, Some(row.row_id));
    std::assert_eq!(advance(&clock, &request, Observation::One(&row)), Ok(Advance {
        clock: Clock { tick: 4, cumulative: 4, ..clock },
        sampled_row: Some(Row { samples: 11, drift_units: 47,
            saved_tick: 4, saved_cumulative: 4, ..row }),
    }));
}

#[test]
fn unsampled_rows_are_current_without_eager_writes() {
    let clock = new_clock(BUCKET).unwrap();
    let sampled = Row { samples: 2, ..new_row(&clock, /*row_id*/ 7).unwrap() };
    let untouched = Row { samples: 3, ..new_row(&clock, /*row_id*/ 8).unwrap() };
    let original = untouched;
    let first = advance(&clock, &edit(clock, /*a*/ 2, Some(sampled.row_id)),
        Observation::One(&sampled)).unwrap();
    std::assert_eq!(view(&first.clock, &untouched), Ok(Row {
        drift_units: 6, saved_tick: 1, saved_cumulative: 2, ..untouched }));
    let row = first.sampled_row.unwrap();
    let second = advance(&first.clock, &edit(first.clock, /*a*/ 5, Some(row.row_id)),
        Observation::One(&row)).unwrap();
    std::assert_eq!(view(&second.clock, &untouched), Ok(Row {
        drift_units: 21, saved_tick: 2, saved_cumulative: 7, ..untouched }));
    std::assert_eq!(untouched, original);
}

#[test]
fn long_gap_clips_before_multiplication() {
    let bucket = Bucket { radius_bits: 20, ..BUCKET };
    let q = 1_u64 << 20;
    let clock = Clock { bucket, tick: u64::MAX / q + 1, cumulative: u64::MAX };
    let row = Row { bucket, row_id: 7, samples: MAX_SAMPLES,
        drift_units: 13, saved_tick: 0, saved_cumulative: 0 };
    let result = view(&clock, &row).unwrap();
    std::assert_eq!(result, Row { drift_units: MAX_SAMPLES * q,
        saved_tick: clock.tick, saved_cumulative: clock.cumulative, ..row });
    assert!(result.drift_units < 1_u64 << 50);
    assert!(MAX_SAMPLES.checked_mul(clock.cumulative).is_none());
}

#[test]
fn zero_drift_samples_dilute_saturated_history() {
    let mut clock = new_clock(BUCKET).unwrap();
    let mut row = Row { samples: 10, drift_units: 80,
        ..new_row(&clock, /*row_id*/ 7).unwrap() };
    for count in [11_u64, 12, 13] {
        let before = row;
        let result = advance(&clock, &edit(clock, /*a*/ 0, Some(row.row_id)),
            Observation::One(&row)).unwrap();
        clock = result.clock;
        row = result.sampled_row.unwrap();
        std::assert_eq!(row, Row { samples: count, drift_units: 80,
            saved_tick: count - 10, saved_cumulative: 0, ..row });
        assert!(row.drift_units * before.samples < before.drift_units * row.samples);
    }
}

#[test]
fn empty_row_join_excludes_old_edits() {
    let clock = Clock { bucket: BUCKET, tick: 17, cumulative: 17 };
    let row = new_row(&clock, /*row_id*/ 7).unwrap();
    std::assert_eq!(row, Row { bucket: BUCKET, row_id: 7, samples: 0,
        drift_units: 0, saved_tick: 17, saved_cumulative: 17 });
    let first = advance(&clock, &edit(clock, /*a*/ 8, /*sampled_row_id*/ None),
        Observation::NoSample).unwrap();
    std::assert_eq!(view(&first.clock, &row), Ok(Row { saved_tick: 18,
        saved_cumulative: 25, ..row }));
    let second = advance(&first.clock, &edit(first.clock, /*a*/ 3, Some(row.row_id)),
        Observation::One(&row)).unwrap();
    std::assert_eq!(second.sampled_row, Some(Row { samples: 1, drift_units: 3,
        saved_tick: 19, saved_cumulative: 28, ..row }));
}

#[test]
fn rejects_invalid_domains_and_prefixes() {
    for bucket in [
        Bucket { outcomes: 0, ..BUCKET }, Bucket { outcomes: 17, ..BUCKET },
        Bucket { radius_bits: 21, ..BUCKET },
    ] {
        std::assert_eq!(new_clock(bucket), Err(Error::InvalidBucket));
    }
    std::assert_eq!(new_row(&Clock { bucket: BUCKET, tick: 0, cumulative: 1 },
        /*row_id*/ 7), Err(Error::InvalidClock));
    let clock = Clock { bucket: BUCKET, tick: 1, cumulative: 1 };
    let row = Row { bucket: BUCKET, row_id: 7, samples: 2, drift_units: 1,
        saved_tick: 0, saved_cumulative: 0 };
    for invalid in [
        Row { samples: MAX_SAMPLES + 1, ..row },
        Row { drift_units: 17, ..row }, Row { samples: 0, ..row },
        Row { saved_cumulative: 1, ..row },
    ] {
        std::assert_eq!(view(&clock, &invalid), Err(Error::InvalidRow));
    }
    std::assert_eq!(advance(&clock, &edit(clock, /*a*/ 9, /*sampled_row_id*/ None),
        Observation::NoSample), Err(Error::InvalidDrift));
    let invalid_clock = Clock { bucket: Bucket { outcomes: 0, ..BUCKET }, ..clock };
    std::assert_eq!(advance(&invalid_clock,
        &edit(clock, /*a*/ 0, /*sampled_row_id*/ None), Observation::NoSample),
        Err(Error::InvalidBucket));
}

#[test]
fn rejects_wrong_bindings_and_sample_roster() {
    let clock = new_clock(BUCKET).unwrap();
    let row = new_row(&clock, /*row_id*/ 7).unwrap();
    let request = edit(clock, /*a*/ 0, /*sampled_row_id*/ None);
    for bucket in [
        Bucket { clock_id: 72, ..BUCKET }, Bucket { epoch: 5, ..BUCKET },
        Bucket { bucket_id: 20, ..BUCKET }, Bucket { outcomes: 3, ..BUCKET },
        Bucket { radius_bits: 4, ..BUCKET },
    ] {
        std::assert_eq!(view(&clock, &Row { bucket, ..row }), Err(Error::Binding));
        std::assert_eq!(advance(&clock, &Edit { bucket, ..request },
            Observation::NoSample), Err(Error::Binding));
    }
    for invalid in [Edit { expected_tick: 1, ..request },
        Edit { expected_cumulative: 1, ..request }]
    {
        std::assert_eq!(advance(&clock, &invalid, Observation::NoSample), Err(Error::Binding));
    }
    std::assert_eq!(advance(&clock, &Edit { sampled_row_id: Some(8), ..request },
        Observation::One(&row)), Err(Error::Binding));
    std::assert_eq!(advance(&clock, &request, Observation::One(&row)), Err(Error::Binding));
    std::assert_eq!(advance(&clock, &Edit { sampled_row_id: Some(7), ..request },
        Observation::NoSample), Err(Error::Binding));
}

#[test]
fn rejects_rewinds_and_impossible_increment_envelopes() {
    let row = Row { bucket: BUCKET, row_id: 7, samples: 1, drift_units: 0,
        saved_tick: 2, saved_cumulative: 2 };
    std::assert_eq!(view(&Clock { bucket: BUCKET, tick: 1, cumulative: 3 }, &row),
        Err(Error::Rollback));
    let earlier_sum = Row { saved_tick: 1, saved_cumulative: 4, ..row };
    std::assert_eq!(view(&Clock { bucket: BUCKET, tick: 2, cumulative: 3 }, &earlier_sum),
        Err(Error::Rollback));
    let gap = Row { saved_tick: 2, saved_cumulative: 0, ..row };
    std::assert_eq!(view(&Clock { bucket: BUCKET, tick: 3, cumulative: 17 }, &gap),
        Err(Error::StepEnvelope));
    std::assert_eq!(view(&Clock { bucket: BUCKET, tick: 2, cumulative: 1 }, &gap),
        Err(Error::StepEnvelope));
}

#[test]
fn overflow_and_sample_limit_leave_inputs_unchanged() {
    let clock = Clock { bucket: BUCKET, tick: u64::MAX / 8 + 1, cumulative: u64::MAX };
    let original = clock;
    std::assert_eq!(advance(&clock, &edit(clock, /*a*/ 1, /*sampled_row_id*/ None),
        Observation::NoSample), Err(Error::ArithmeticOverflow));
    std::assert_eq!(clock, original);
    let tick_max = Clock { tick: u64::MAX, cumulative: 0, ..clock };
    std::assert_eq!(advance(&tick_max, &edit(tick_max, /*a*/ 0, /*sampled_row_id*/ None),
        Observation::NoSample), Err(Error::ArithmeticOverflow));
    let clock = new_clock(BUCKET).unwrap();
    let row = Row { samples: MAX_SAMPLES, ..new_row(&clock, /*row_id*/ 7).unwrap() };
    let request = edit(clock, /*a*/ 0, Some(row.row_id));
    let before = (clock, row, request);
    std::assert_eq!(advance(&clock, &request, Observation::One(&row)), Err(Error::SampleLimit));
    std::assert_eq!((clock, row, request), before);
}

#[test]
fn zero_edits_and_materialization_are_compositional() {
    let clock = new_clock(BUCKET).unwrap();
    let row = Row { samples: 4, drift_units: 1, ..new_row(&clock, /*row_id*/ 7).unwrap() };
    let first = advance(&clock, &edit(clock, /*a*/ 3, /*sampled_row_id*/ None),
        Observation::NoSample).unwrap();
    let saved = view(&first.clock, &row).unwrap();
    let second = advance(&first.clock, &edit(first.clock, /*a*/ 2, /*sampled_row_id*/ None),
        Observation::NoSample).unwrap();
    let current = view(&second.clock, &row).unwrap();
    std::assert_eq!(view(&second.clock, &saved), Ok(current));
    std::assert_eq!(view(&second.clock, &current), Ok(current));
    let zero = advance(&second.clock, &edit(second.clock, /*a*/ 0, /*sampled_row_id*/ None),
        Observation::NoSample).unwrap();
    std::assert_eq!(view(&zero.clock, &row), Ok(Row {
        drift_units: 21, saved_tick: 3, saved_cumulative: 5, ..row }));
}

#[derive(Clone)]
struct BinaryState {
    clock: Clock,
    rows: [Row; 2],
    laws: [u64; 2],
    counts: [u64; 2],
    units: [u64; 2],
    histories: [Vec<u64>; 2],
}

fn enumerate_binary_paths(state: BinaryState, remaining: u8, counters: &mut [usize; 2]) {
    for sampled in [None, Some(0_usize), Some(1_usize)] {
        for law0 in 0_u64..=2 {
            for law1 in 0_u64..=2 {
                let laws = [law0, law1];
                let a = laws[0].abs_diff(state.laws[0]).max(laws[1].abs_diff(state.laws[1]));
                let observation = match sampled {
                    None => Observation::NoSample,
                    Some(index) => Observation::One(&state.rows[index]),
                };
                let request = edit(state.clock, a, sampled.map(|index| state.rows[index].row_id));
                let result = advance(&state.clock, &request, observation).unwrap();
                let mut next = state.clone();
                next.clock = result.clock;
                next.laws = laws;
                if let Some(index) = sampled {
                    next.rows[index] = result.sampled_row.unwrap();
                    next.counts[index] += 1;
                    next.histories[index].push(state.laws[index]);
                }
                for (index, law) in laws.iter().copied().enumerate() {
                    next.units[index] = (2 * next.counts[index])
                        .min(state.units[index] + next.counts[index] * a);
                    let current = view(&next.clock, &next.rows[index]).unwrap();
                    std::assert_eq!(current, Row {
                        bucket: state.clock.bucket, row_id: index as u64 + 1,
                        samples: next.counts[index], drift_units: next.units[index],
                        saved_tick: next.clock.tick, saved_cumulative: next.clock.cumulative,
                    });
                    let true_units: u64 = next.histories[index].iter()
                        .map(|old| old.abs_diff(law)).sum();
                    let mean_units = next.histories[index].iter().sum::<u64>()
                        .abs_diff(next.counts[index] * law);
                    assert!(mean_units <= true_units);
                    assert!(true_units <= current.drift_units);
                }
                counters[0] += 1;
                if remaining == 1 {
                    counters[1] += 1;
                } else {
                    enumerate_binary_paths(next, remaining - 1, counters);
                }
            }
        }
    }
}

#[test]
fn two_row_binary_paths_match_eager_and_true_history() {
    let bucket = Bucket { radius_bits: 1, ..BUCKET };
    let mut counters = [0_usize; 2];
    for law0 in 0_u64..=2 {
        for law1 in 0_u64..=2 {
            let clock = new_clock(bucket).unwrap();
            let state = BinaryState {
                clock, rows: [new_row(&clock, /*row_id*/ 1).unwrap(),
                    new_row(&clock, /*row_id*/ 2).unwrap()],
                laws: [law0, law1], counts: [0; 2], units: [0; 2],
                histories: [Vec::new(), Vec::new()],
            };
            enumerate_binary_paths(state, /*remaining*/ 2, &mut counters);
        }
    }
    std::assert_eq!(counters, [6804, 6561]);
}

#[test]
fn incorrect_event_orders_are_detected_by_history_oracle() {
    let clock = Clock { bucket: BUCKET, tick: 1, cumulative: 1 };
    let row = Row { bucket: BUCKET, row_id: 7, samples: 1, drift_units: 0,
        saved_tick: 0, saved_cumulative: 0 };
    let actual = advance(&clock, &edit(clock, /*a*/ 0, Some(row.row_id)),
        Observation::One(&row)).unwrap().sampled_row.unwrap();
    let wrong_catch_up = (row.samples + 1) * (clock.cumulative - row.saved_cumulative);
    std::assert_eq!((actual.drift_units, wrong_catch_up), (1, 2));
    let clock = new_clock(BUCKET).unwrap();
    let empty = new_row(&clock, /*row_id*/ 7).unwrap();
    let a = 8;
    let actual = advance(&clock, &edit(clock, a, Some(empty.row_id)),
        Observation::One(&empty)).unwrap().sampled_row.unwrap();
    let wrong_current_edit = empty.drift_units + empty.samples * a;
    std::assert_eq!((actual.drift_units, wrong_current_edit), (8, 0));
    assert!(wrong_current_edit < 0_u64.abs_diff(a));
}

