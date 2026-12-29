use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn config() -> TemporalTraceConfigV1 {
    TemporalTraceConfigV1 {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(/*value*/ 1)),
        width: 2,
        time_constant_micros: 10,
    }
}

fn tick() -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        ndu_digest: d("ndu"),
        body_digest: d("body"),
        input_digest: d("input"),
        sequence: 1,
        monotonic_micros: 10,
        drive_q24: vec![4 * Q, -4 * Q],
        prediction_q24: vec![0; 2],
    }
}

#[test]
fn elapsed_time_changes_retention_and_extreme_intervals_stay_bounded() {
    let config = config();
    let (prior, _) = checked(config.step(&tick(), /*previous*/ None));
    let mut input = tick();
    input.sequence = 2;
    input.drive_q24 = vec![0; 2];
    input.monotonic_micros = 20;
    let (half, _) = checked(config.step(&input, Some(&prior)));
    input.monotonic_micros = 40;
    let (quarter, _) = checked(config.step(&input, Some(&prior)));
    assert_eq!(half.trace_q24(), &[2 * Q, -2 * Q]);
    assert_eq!(quarter.trace_q24(), &[Q, -Q]);
    for drive in [-H, -Q, 0, Q, H] {
        for time in [11, 20, 40, u64::MAX] {
            input.drive_q24 = vec![drive; 2];
            input.monotonic_micros = time;
            let (next, _) = checked(config.step(&input, Some(&prior)));
            for (&old, &value) in prior.trace_q24().iter().zip(next.trace_q24()) {
                assert!((old.min(drive)..=old.max(drive)).contains(&value));
            }
        }
    }
}

#[test]
fn lineage_config_clock_and_corrupt_state_cannot_be_reused() {
    let config = config();
    let (prior, _) = checked(config.step(&tick(), /*previous*/ None));
    let mut next = tick();
    next.sequence = 2;
    next.monotonic_micros = 20;
    let mut wrong_clock = next.clone();
    wrong_clock.monotonic_micros = 10;
    let mut wrong_sequence = next.clone();
    wrong_sequence.sequence = 3;
    let mut wrong_scope = next.clone();
    wrong_scope.scope_digest = d("other");
    let mut wrong_objective = next.clone();
    wrong_objective.objective_digest = d("other");
    let mut wrong_body = next.clone();
    wrong_body.body_digest = d("other");
    for input in [
        wrong_clock,
        wrong_sequence,
        wrong_scope,
        wrong_objective,
        wrong_body,
    ] {
        assert_eq!(
            config.step(&input, Some(&prior)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    let mut different = config.clone();
    different.time_constant_micros += 1;
    assert_eq!(
        different.step(&next, Some(&prior)),
        Err(CellExecutionError::StateTransitionRejected)
    );
    let mut corrupt = prior.clone();
    corrupt.trace_q24[0] += 1;
    assert_eq!(
        config.step(&next, Some(&corrupt)),
        Err(CellExecutionError::StateTransitionRejected)
    );
    assert_eq!(prior.trace_q24(), &[4 * Q, -4 * Q]);
}

#[test]
fn temporal_steps_match_native_hia_at_clock_and_rounding_boundaries() {
    // check_trace.py computes this same byte stream from the linked HIA object
    // and independently checks each coordinate using unbounded integers.
    let values = [-H, -H + 1, -17, -1, 0, 1, 17, H - 1, H];
    let mut bytes = Vec::new();
    for tau in [1_u64, 2, 65537, 1 << 36, 86_399_999_999, 86_400_000_000] {
        let mut model = config();
        model.time_constant_micros = tau;
        model.width = values.len();
        let mut first = tick();
        first.monotonic_micros = 1;
        first.prediction_q24 = vec![0; values.len()];
        let mut next = first.clone();
        next.sequence = 2;
        next.drive_q24 = values.to_vec();
        let limit = u64::MAX - tau;
        for dt in [
            1,
            2,
            tau,
            tau + 1,
            limit - 1,
            limit,
            (limit + 1).min(u64::MAX - 1),
            u64::MAX - 1,
        ] {
            next.monotonic_micros = 1 + dt;
            for x in values {
                first.drive_q24 = vec![x; values.len()];
                let (prior, _) = checked(model.step(&first, /*previous*/ None));
                let (after, _) = checked(model.step(&next, Some(&prior)));
                for coordinate in after.trace_q24() {
                    bytes.extend_from_slice(&coordinate.to_be_bytes());
                }
            }
        }
    }
    assert_eq!(
        Digest32::of_bytes(&bytes).to_string(),
        "1da2817569ad2aff49394f6969d43ac891e119adb88a642ab2eb9e3c23af9194"
    );
}
