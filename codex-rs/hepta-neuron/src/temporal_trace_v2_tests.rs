use super::*;
use crate::TemporalTraceConfigV1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn config() -> TemporalTraceConfigV2 {
    TemporalTraceConfigV2 {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(/*value*/ 1)),
        width: 1,
        time_constant_micros: MAX_TAU_MICROS,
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
        monotonic_micros: 1,
        drive_q24: vec![0],
        prediction_q24: vec![0],
    }
}

#[test]
fn v1_stays_zero_while_v2_accumulates_and_projects_positive_after_8192_steps() {
    let v2 = config();
    let v1 = TemporalTraceConfigV1 {
        model_digest: v2.model_digest,
        normalization_digest: v2.normalization_digest,
        generation: v2.generation,
        width: v2.width,
        time_constant_micros: v2.time_constant_micros,
    };
    let mut input = tick();
    let mut old = checked(v1.step(&input, /*previous*/ None)).0;
    let mut precise = checked(v2.step(&input, /*previous*/ None)).0;
    input.drive_q24[0] = Q;
    for elapsed in 1..=8192_u64 {
        input.sequence = elapsed + 1;
        input.monotonic_micros = elapsed + 1;
        old = checked(v1.step(&input, Some(&old))).0;
        precise = checked(v2.step(&input, Some(&precise))).0;
        assert_eq!(old.trace_q24(), &[0]);
        if elapsed == 1 {
            assert_eq!(precise.trace_q61(), &[26_687_997]);
            assert_eq!(precise.trace_q24().collect::<Vec<_>>(), vec![0]);
        }
    }
    // Independent Python direct-numerator recursion; never project between steps.
    assert_eq!(precise.trace_q61(), &[218628063403]);
    assert_eq!(precise.trace_q24().collect::<Vec<_>>(), vec![1]);
}

#[test]
fn versioned_full_i128_checkpoint_matches_independent_canonical_bytes() {
    // Python hashlib over the stated BE schema, including 16-byte signed states.
    let config = config();
    assert_eq!(
        checked(config.digest()).to_string(),
        "009938c4b4347722e5ea5a331613ec777bd890a3d4caf8fa60f6533a8d107a4c"
    );
    let mut input = tick();
    let initial = checked(config.step(&input, /*previous*/ None)).0;
    assert_eq!(
        initial.digest().to_string(),
        "e95e52bc7491fb97cbc6b4a455c9e642c65d1af9062e3f7eb94df5ae7ea5a164"
    );
    input.sequence = 2;
    input.monotonic_micros = 2;
    input.drive_q24[0] = Q;
    let next = checked(config.step(&input, Some(&initial))).0;
    assert_eq!(
        next.digest().to_string(),
        "6992058a4bd27fafc2aade21c8b64ac8afde9af0179ca5965a6bcd3c534031c6"
    );
    assert_eq!(next.bounded_encoded_bytes(), 264);
    input.drive_q24[0] = -Q;
    let negative = checked(config.step(&input, Some(&initial))).0;
    assert_eq!(negative.trace_q61(), &[-26_687_997]);
    assert_eq!(
        negative.digest().to_string(),
        "b58b0e64fae13d0675110d82d9f749ef24abb5508dc4f3f09e97b20bfd295513"
    );
    let legacy = TemporalTraceConfigV1 {
        model_digest: config.model_digest,
        normalization_digest: config.normalization_digest,
        generation: config.generation,
        width: config.width,
        time_constant_micros: config.time_constant_micros,
    };
    assert_ne!(checked(config.digest()), checked(legacy.digest()));
}

#[test]
fn a_forged_low_bit_with_the_same_q24_projection_is_rejected() {
    let config = config();
    let mut input = tick();
    let initial = checked(config.step(&input, /*previous*/ None)).0;
    input.sequence = 2;
    input.monotonic_micros = 2;
    input.drive_q24[0] = Q;
    let state = checked(config.step(&input, Some(&initial))).0;
    let mut corrupt = state.clone();
    corrupt.trace_q61[0] += 1;
    assert_eq!(
        corrupt.trace_q24().collect::<Vec<_>>(),
        state.trace_q24().collect::<Vec<_>>()
    );
    assert_ne!(corrupt.calculate_digest(), state.digest());
    input.sequence = 3;
    input.monotonic_micros = 3;
    assert_eq!(
        config.step(&input, Some(&corrupt)),
        Err(CellExecutionError::StateTransitionRejected)
    );
}

#[test]
fn config_lineage_sequence_and_clock_changes_are_rejected() {
    let config = config();
    let prior = checked(config.step(&tick(), /*previous*/ None)).0;
    let mut next = tick();
    next.sequence = 2;
    next.monotonic_micros = 2;
    let mut wrong_scope = next.clone();
    wrong_scope.scope_digest = d("other-scope");
    let mut wrong_objective = next.clone();
    wrong_objective.objective_digest = d("other-objective");
    let mut wrong_body = next.clone();
    wrong_body.body_digest = d("other-body");
    let mut wrong_sequence = next.clone();
    wrong_sequence.sequence = 3;
    let mut equal_clock = next.clone();
    equal_clock.monotonic_micros = 1;
    let mut zero_clock = next.clone();
    zero_clock.monotonic_micros = 0;
    for input in [
        wrong_scope,
        wrong_objective,
        wrong_body,
        wrong_sequence,
        equal_clock,
        zero_clock,
    ] {
        assert_eq!(
            config.step(&input, Some(&prior)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    let mut wrong_tau = config.clone();
    wrong_tau.time_constant_micros -= 1;
    let mut wrong_width = config.clone();
    wrong_width.width = 2;
    let mut wrong_model = config;
    wrong_model.model_digest = d("other-model");
    for other in [wrong_tau, wrong_width, wrong_model] {
        assert_eq!(
            other.step(&next, Some(&prior)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
}

#[test]
fn invalid_config_and_out_of_bound_states_fail_before_arithmetic() {
    let config = config();
    let prior = checked(config.step(&tick(), /*previous*/ None)).0;
    let mut next = tick();
    next.sequence = 2;
    next.monotonic_micros = u64::MAX;
    for value in [i128::MIN, -STATE_LIMIT - 1, STATE_LIMIT + 1, i128::MAX] {
        let mut corrupt = prior.clone();
        corrupt.trace_q61[0] = value;
        assert_eq!(
            config.step(&next, Some(&corrupt)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    for width in [0, 257] {
        let mut invalid = config.clone();
        invalid.width = width;
        assert_eq!(invalid.digest(), Err(CellExecutionError::InvalidDefinition));
    }
    for tau in [0, MAX_TAU_MICROS + 1] {
        let mut invalid = config.clone();
        invalid.time_constant_micros = tau;
        assert_eq!(invalid.digest(), Err(CellExecutionError::InvalidDefinition));
    }
    for values in [vec![], vec![0, 0]] {
        let mut corrupt = prior.clone();
        corrupt.trace_q61 = values;
        assert_eq!(
            config.step(&next, Some(&corrupt)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
}

#[test]
fn maximum_width_uses_full_precision_accounting_and_extreme_clock_stays_bounded() {
    let mut config = config();
    config.width = 256;
    let mut input = tick();
    input.drive_q24 = (0..256).map(|i| if i % 2 == 0 { H } else { -H }).collect();
    input.prediction_q24 = vec![0; 256];
    let initial = checked(config.step(&input, /*previous*/ None)).0;
    assert_eq!(initial.bounded_encoded_bytes(), 4344);
    assert_eq!(initial.trace_q24().collect::<Vec<_>>(), input.drive_q24);
    input.sequence = 2;
    input.monotonic_micros = u64::MAX;
    input
        .drive_q24
        .iter_mut()
        .for_each(|value| *value = -*value);
    let (next, signal) = checked(config.step(&input, Some(&initial)));
    assert_eq!(next.bounded_encoded_bytes(), 4344);
    assert!(
        next.trace_q61()
            .iter()
            .all(|value| (-STATE_LIMIT..=STATE_LIMIT).contains(value))
    );
    assert!(
        signal
            .activation_q24
            .iter()
            .all(|value| (-H..=H).contains(value))
    );
}

#[test]
fn remaining_lsb_dead_zone_has_more_than_one_fixed_state() {
    let tau = i128::from(MAX_TAU_MICROS);
    let below = F - tau;
    assert_eq!(integrate_q61(F, F, tau, /*dt*/ 1), F);
    assert_eq!(integrate_q61(below, F, tau, /*dt*/ 1), below);
    assert_ne!(below, F);
    assert_eq!(below / F, 0);
}

#[path = "temporal_trace_v2_oracle_tests.rs"]
mod oracle;
