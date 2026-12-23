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
