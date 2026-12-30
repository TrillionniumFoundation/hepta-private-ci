use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

fn config() -> HcsnRenewalConfigV1 {
    HcsnRenewalConfigV1 {
        model_digest: d("head"),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(/*value*/ 1)),
        width: 1,
        model_step_q24: Q24 / 2,
        initial_boundary_q24: Q24 / 2,
        initial_ready_q24: Q24 / 2,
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
fn q56_flow_agrees_with_independent_decimal_closed_form() {
    // 90-digit Decimal affine flow, not the integer uniformization algorithm.
    // Values are retained in continuation/persistent_hcsn/numeric_run_01.
    let cases: [(i64, u32, [u64; 2], [u64; 2]); 18] = [
        (
            -134217728,
            1,
            [0, 72057594037927936],
            [603850745, 72057594037927468],
        ),
        (
            -16777216,
            838860,
            [36028797018963968, 0],
            [35124838495691003, 1777337855374965],
        ),
        (
            0,
            8388608,
            [72057594037927936, 36028797018963968],
            [55496126990335241, 40600860587396454],
        ),
        (
            1,
            16777216,
            [0, 72057594037927936],
            [10787688053866254, 61728706839951576],
        ),
        (
            13841202,
            1,
            [36028797018963968, 0],
            [36028797220290562, 2147483576],
        ),
        (
            13841203,
            838860,
            [72057594037927936, 36028797018963968],
            [71103849236379793, 35809833347202697],
        ),
        (
            13841204,
            8388608,
            [0, 72057594037927936],
            [15709725074286715, 54835140656692355],
        ),
        (
            16777216,
            16777216,
            [36028797018963968, 0],
            [39729699104877306, 20682426308943795],
        ),
        (
            134217728,
            1,
            [72057594037927936, 36028797018963968],
            [72057593031294904, 36028795945222663],
        ),
        (
            -134217728,
            838860,
            [0, 72057594037927936],
            [497166131768210, 72057593650537019],
        ),
        (
            -16777216,
            8388608,
            [36028797018963968, 0],
            [28372996606669751, 15787464481714566],
        ),
        (
            0,
            16777216,
            [72057594037927936, 36028797018963968],
            [44173057566552104, 43823944891743629],
        ),
        (1, 1, [0, 72057594037927936], [928211788, 72057593182147996]),
        (
            13841202,
            838860,
            [36028797018963968, 0],
            [36199670089945815, 1751709501321521],
        ),
        (
            13841203,
            8388608,
            [72057594037927936, 36028797018963968],
            [63911131685590146, 34306551885120075],
        ),
        (
            13841204,
            16777216,
            [0, 72057594037927936],
            [25874428963936831, 45022082695806453],
        ),
        (
            16777216,
            1,
            [36028797018963968, 0],
            [36028797220290564, 2147483568],
        ),
        (
            134217728,
            838860,
            [72057594037927936, 36028797018963968],
            [71224739514352861, 35161026437758018],
        ),
    ];
    for (drive, duration, previous, expected) in cases {
        let actual = math::flow(previous, math::channels(drive), duration);
        for (value, reference) in actual.into_iter().zip(expected) {
            assert!(value.abs_diff(reference) <= (1 << 20) + 1);
        }
    }
}

#[test]
fn equal_rates_endpoints_and_extreme_states_match_closed_form() {
    let cases: [([u64; 2], [i128; 3], u32, [u64; 2]); 24] = [
        (
            [0, 0],
            [24019198012642645, 48038396025285290, 0],
            1,
            [1409286112, 2147483616],
        ),
        (
            [0, 72057594037927936],
            [24019198012642645, 48038396025285290, 0],
            1,
            [1409286112, 72057594037927936],
        ),
        (
            [72057594037927936, 0],
            [24019198012642645, 48038396025285290, 0],
            1,
            [72057592225988648, 2147483616],
        ),
        (
            [72057594037927936, 72057594037927936],
            [24019198012642645, 48038396025285290, 0],
            1,
            [72057592225988648, 72057594037927936],
        ),
        (
            [0, 0],
            [24019198012642645, 48038396025285290, 0],
            16777216,
            [16633748575246434, 28352453988798384],
        ),
        (
            [0, 72057594037927936],
            [24019198012642645, 48038396025285290, 0],
            16777216,
            [16633748575246434, 72057594037927936],
        ),
        (
            [72057594037927936, 0],
            [24019198012642645, 48038396025285290, 0],
            16777216,
            [50671345869753947, 28352453988798384],
        ),
        (
            [72057594037927936, 72057594037927936],
            [24019198012642645, 48038396025285290, 0],
            16777216,
            [50671345869753947, 72057594037927936],
        ),
        (
            [0, 0],
            [24019198012642645, 48038396025285290, 18014398509481984],
            1,
            [1409286115, 2147483600],
        ),
        (
            [0, 72057594037927936],
            [24019198012642645, 48038396025285290, 18014398509481984],
            1,
            [1610612698, 72057592964186135],
        ),
        (
            [72057594037927936, 0],
            [24019198012642645, 48038396025285290, 18014398509481984],
            1,
            [72057592225988651, 2147483600],
        ),
        (
            [72057594037927936, 72057594037927936],
            [24019198012642645, 48038396025285290, 18014398509481984],
            1,
            [72057592427315234, 72057592964186135],
        ),
        (
            [0, 0],
            [24019198012642645, 48038396025285290, 18014398509481984],
            16777216,
            [17154240190768925, 25346664495613615],
        ),
        (
            [0, 72057594037927936],
            [24019198012642645, 48038396025285290, 18014398509481984],
            16777216,
            [18749752563948965, 59384261790121128],
        ),
        (
            [72057594037927936, 0],
            [24019198012642645, 48038396025285290, 18014398509481984],
            16777216,
            [51191837485276439, 25346664495613615],
        ),
        (
            [72057594037927936, 72057594037927936],
            [24019198012642645, 48038396025285290, 18014398509481984],
            16777216,
            [52787349858456478, 59384261790121128],
        ),
        (
            [0, 0],
            [24019198012642645, 48038396025285290, 72057594037927936],
            1,
            [1409286124, 2147483552],
        ),
        (
            [0, 72057594037927936],
            [24019198012642645, 48038396025285290, 72057594037927936],
            1,
            [2214592438, 72057589742960831],
        ),
        (
            [72057594037927936, 0],
            [24019198012642645, 48038396025285290, 72057594037927936],
            1,
            [72057592225988660, 2147483552],
        ),
        (
            [72057594037927936, 72057594037927936],
            [24019198012642645, 48038396025285290, 72057594037927936],
            1,
            [72057593031294974, 72057589742960831],
        ),
        (
            [0, 0],
            [24019198012642645, 48038396025285290, 72057594037927936],
            16777216,
            [18305467070788627, 18659790513444844],
        ),
        (
            [0, 72057594037927936],
            [24019198012642645, 48038396025285290, 72057594037927936],
            16777216,
            [22795310770017155, 34738013011038247],
        ),
        (
            [72057594037927936, 0],
            [24019198012642645, 48038396025285290, 72057594037927936],
            16777216,
            [52343064365296140, 18659790513444844],
        ),
        (
            [72057594037927936, 72057594037927936],
            [24019198012642645, 48038396025285290, 72057594037927936],
            16777216,
            [56832908064524668, 34738013011038247],
        ),
    ];
    for (state, rates, duration, expected) in cases {
        let actual = math::flow(state, rates, duration);
        assert!(
            actual
                .into_iter()
                .all(|value| i128::from(value) <= math::SCALE)
        );
        for (value, reference) in actual.into_iter().zip(expected) {
            assert!(value.abs_diff(reference) <= (1 << 20) + 1);
        }
    }
}

#[test]
fn poisson_mass_cap_cases_match_the_declared_integer_profile() {
    // Independent integer audit recorded cumulative excesses of 1, 6 and 9
    // Q56 mass units. These cases exercise the specified remaining-mass cap.
    let cases = [
        (
            -735248,
            9690188,
            [4294844716885744, 27948089489168915],
            [9090340589185268, 35980630024525063],
        ),
        (
            -120224382,
            11587172,
            [41614040136283769, 6198962176518050],
            [30249733447021311, 25430304600142839],
        ),
        (
            108521059,
            7224350,
            [4891486235885889, 69506540645419157],
            [18657705286936993, 47863145409875009],
        ),
    ];
    for (drive, duration, state, expected) in cases {
        assert_eq!(math::flow(state, math::channels(drive), duration), expected);
    }
}

#[test]
fn model_time_is_independent_of_monotonic_clock_and_projection_keeps_low_bits() {
    let config = config();
    let first = checked(config.step(&tick(), /*previous*/ None)).0;
    let mut next = tick();
    next.sequence = 2;
    next.monotonic_micros = 2;
    let (left, left_signal) = checked(config.step(&next, Some(&first)));
    next.monotonic_micros = u64::MAX;
    let (right, right_signal) = checked(config.step(&next, Some(&first)));
    assert_eq!(left.states_q56(), right.states_q56());
    assert_eq!(left_signal, right_signal);
    assert_eq!(left.model_time_q24(), u64::from(Q24));
    assert_eq!(right.monotonic_micros(), u64::MAX);
    assert_ne!(left.digest(), right.digest());
    assert!(
        left.states_q56()
            .iter()
            .flatten()
            .any(|value| value % (1 << 32) != 0)
    );
    assert_eq!(left.bounded_encoded_bytes(), 272);
}

#[test]
fn altered_low_bits_lineage_clocks_and_config_are_rejected() {
    let config = config();
    let original = checked(config.step(&tick(), /*previous*/ None)).0;
    let mut next = tick();
    next.sequence = 2;
    next.monotonic_micros = 2;
    let mut low_bit = original.clone();
    low_bit.states_q56[0][1] ^= 1;
    let mut bad_state = original.clone();
    bad_state.states_q56[0][0] = u64::MAX;
    let mut wrong_time = original.clone();
    wrong_time.model_time_q24 += 1;
    let mut wrong_scope = original.clone();
    wrong_scope.scope = d("other");
    for prior in [low_bit, bad_state, wrong_time, wrong_scope] {
        assert_eq!(
            config.step(&next, Some(&prior)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    for (sequence, clock) in [(1, 2), (3, 2), (2, 0), (2, 1)] {
        let mut input = next.clone();
        input.sequence = sequence;
        input.monotonic_micros = clock;
        assert_eq!(
            config.step(&input, Some(&original)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    let mut duration = config.clone();
    duration.model_step_q24 += 1;
    let mut initial = config.clone();
    initial.initial_ready_q24 += 1;
    let mut model = config;
    model.model_digest = d("other-model");
    for changed in [duration, initial, model] {
        assert_eq!(
            changed.step(&next, Some(&original)),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
}

#[test]
fn invalid_config_inputs_and_accumulated_model_time_fail_before_transition() {
    let base = config();
    for duration in [0, Q24 + 1] {
        let mut value = base.clone();
        value.model_step_q24 = duration;
        assert_eq!(value.digest(), Err(CellExecutionError::InvalidDefinition));
    }
    for width in [0, 257] {
        let mut value = base.clone();
        value.width = width;
        assert_eq!(value.digest(), Err(CellExecutionError::InvalidDefinition));
    }
    let mut invalid_initial = base.clone();
    invalid_initial.initial_boundary_q24 = Q24 + 1;
    assert_eq!(
        invalid_initial.digest(),
        Err(CellExecutionError::InvalidDefinition)
    );
    for drive in [i64::MIN, -DRIVE_LIMIT - 1, DRIVE_LIMIT + 1, i64::MAX] {
        let mut input = tick();
        input.drive_q24[0] = drive;
        assert_eq!(
            base.step(&input, /*previous*/ None),
            Err(CellExecutionError::StateTransitionRejected)
        );
    }
    let mut prior = checked(base.step(&tick(), /*previous*/ None)).0;
    prior.sequence = u64::MAX / u64::from(base.model_step_q24);
    prior.model_time_q24 = prior.sequence * u64::from(base.model_step_q24);
    prior.digest = prior.calculate_digest();
    let mut input = tick();
    input.sequence = prior.sequence + 1;
    input.monotonic_micros = 2;
    assert_eq!(
        base.step(&input, Some(&prior)),
        Err(CellExecutionError::StateTransitionRejected)
    );
}

#[test]
fn changing_input_identity_or_prediction_changes_binding_without_changing_flow() {
    let config = config();
    let (original, _) = checked(config.step(&tick(), /*previous*/ None));
    let mut input = tick();
    input.prediction_q24[0] = 1;
    input.input_digest = d("changed");
    let (changed, _) = checked(config.step(&input, /*previous*/ None));
    assert_eq!(original.states_q56(), changed.states_q56());
    assert_ne!(original.digest(), changed.digest());
    input.drive_q24[0] = i64::from(Q24);
    let (driven, _) = checked(config.step(&input, /*previous*/ None));
    assert_ne!(changed.states_q56(), driven.states_q56());
}

#[test]
fn switching_inputs_preserve_both_state_coordinates_for_a_long_sequence() {
    let config = config();
    let mut input = tick();
    let mut state = None;
    for sequence in 1..=1024 {
        input.sequence = sequence;
        input.monotonic_micros = sequence;
        input.drive_q24[0] = match sequence % 3 {
            0 => -DRIVE_LIMIT,
            1 => 0,
            _ => DRIVE_LIMIT,
        };
        let (next, signal) = checked(config.step(&input, state.as_ref()));
        assert!(
            next.states_q56()
                .iter()
                .flatten()
                .all(|&value| i128::from(value) <= math::SCALE)
        );
        assert!(
            signal
                .activation_q24
                .iter()
                .all(|value| (-DRIVE_LIMIT..=DRIVE_LIMIT).contains(value))
        );
        state = Some(next);
    }
    let state = state.unwrap_or_else(|| panic!("missing state"));
    assert_eq!(
        state.model_time_q24(),
        1024 * u64::from(config.model_step_q24)
    );
}
