use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

fn numeric() -> serde_json::Value {
    checked(serde_json::from_slice(include_bytes!(
        "../fixtures/phase_belief_numeric_v1.json"
    )))
}
fn load(value: &serde_json::Value) -> Result<PhaseBeliefConfigV1, CellExecutionError> {
    PhaseBeliefConfigV1::parse_numeric(
        &checked(serde_json::to_vec(value)),
        d("normalization"),
        checked(Generation::new(/*value*/ 1)),
        d("runtime"),
        d("clock-epoch"),
    )
}
fn tick(sequence: u64, time: u64, observation: [i64; 2]) -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        body_digest: d("body"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: time,
        drive_q24: vec![observation[0] * Q, observation[1] * Q, 0, 0],
        prediction_q24: vec![0; 4],
    }
}

#[test]
fn phase_belief_matches_independent_expm_and_preserves_integer_time() {
    // Independent SciPy fixture 8f6083d0324426c19159dd2b4383b505a83bf6174fa2122b8a27f3391717ac44.
    // Reference uses a directly assembled generator, never this transition code.
    let rows = [
        (
            9223372036854775825_u64,
            [1, 0],
            [
                0.3100000023841858,
                0.3100000023841858,
                0.1899999976158142,
                0.1899999976158142,
            ],
            0.5767433525343408,
        ),
        (
            9223372036854775826_u64,
            [0, -1],
            [
                0.05468745139381377,
                0.05468747785546437,
                0.44531271115634496,
                0.4453123595943769,
            ],
            0.2501843164010721,
        ),
        (
            9223372036855175826_u64,
            [1, -1],
            [
                0.033489657728894236,
                0.014735142331484834,
                0.39953000369083275,
                0.5522451962487881,
            ],
            0.2326596286208201,
        ),
        (
            9223372036855575827_u64,
            [0, 0],
            [
                0.21841212087251557,
                0.06604765645084011,
                0.2569472512027464,
                0.4585929714738979,
            ],
            0.4067144205589137,
        ),
        (
            9223372036861175827_u64,
            [-1, 1],
            [
                0.44552767315768604,
                0.44508091678180567,
                0.05466826814131886,
                0.054723141919189366,
            ],
            0.7498682350583205,
        ),
        (
            9223372036893175826_u64,
            [1, 1],
            [
                0.4779509311242498,
                0.4779509311242497,
                0.022049068875750266,
                0.022049068875750262,
            ],
            0.7915619662110271,
        ),
        (
            9223372036925175826_u64,
            [-1, 0],
            [
                0.1899999976158142,
                0.18999999761581418,
                0.3100000023841859,
                0.3100000023841858,
            ],
            0.4232566474656592,
        ),
    ];
    let config = checked(load(&numeric()));
    let mut prior = None;
    for (index, (time, observations, expected, plus)) in rows.into_iter().enumerate() {
        let (state, signal) =
            checked(config.step(&tick(index as u64 + 1, time, observations), prior.as_ref()));
        for (actual, reference) in state.probabilities().into_iter().zip(expected) {
            assert!(
                (actual - reference).abs() < 2.0e-11,
                "event {index}: {actual} vs {reference}"
            );
        }
        assert!((signal.activation_q24[0] - (plus * Q as f64).round() as i64).abs() <= 1);
        assert_eq!(state.monotonic_micros(), time);
        prior = Some(state);
    }
}

#[test]
fn phase_belief_rejects_bad_weights_clocks_and_corrupt_state() {
    for (key, value) in [
        ("rate_bits", serde_json::json!(f32::NAN.to_bits())),
        ("max_gap_micros", serde_json::json!(0)),
        ("extra", serde_json::json!(0)),
    ] {
        let mut wire = numeric();
        wire[key] = value;
        assert!(load(&wire).is_err());
    }
    let mut wire = numeric();
    wire["emission_bits"][0][0][0] = serde_json::json!(1);
    assert!(load(&wire).is_err());
    assert!(normalize([0.0; 4]).is_err());
    let config = checked(load(&numeric()));
    let (prior, _) = checked(config.step(
        &tick(/*sequence*/ 1, /*time*/ 10, [1, 0]),
        /*previous*/ None,
    ));
    let saved = prior.clone();
    for time in [9, 10, MAX_GAP + 11, u64::MAX] {
        assert!(
            config
                .step(&tick(/*sequence*/ 2, time, [0, 1]), Some(&prior))
                .is_err()
        );
    }
    for bits in [f64::NAN.to_bits(), (-0.0_f64).to_bits(), 2.0_f64.to_bits()] {
        let mut corrupt = prior.clone();
        corrupt.probability_bits[0] = bits;
        corrupt.digest = corrupt.calculate_digest();
        assert!(
            config
                .step(&tick(/*sequence*/ 2, /*time*/ 11, [0, 1]), Some(&corrupt))
                .is_err()
        );
    }
    assert_eq!(prior, saved);
    let mut edited = numeric();
    edited["rate_bits"] = serde_json::json!(2.0_f32.to_bits());
    assert!(
        checked(load(&edited))
            .step(&tick(/*sequence*/ 2, /*time*/ 11, [0, 1]), Some(&prior))
            .is_err()
    );
    let mut malformed = tick(/*sequence*/ 2, /*time*/ 11, [0, 1]);
    malformed.drive_q24[2] = 1;
    assert!(config.step(&malformed, Some(&prior)).is_err());
}

#[test]
fn phase_belief_horizon_is_readonly_and_phase_age_changes_future() {
    let future = checked(load(&numeric()));
    let mut zero = numeric();
    zero["forecast_horizon_micros"] = serde_json::json!(0);
    let current = checked(load(&zero));
    let mut left = None;
    let mut right = None;
    for (sequence, time, obs) in [(1, 10, [1, 0]), (2, 300010, [0, -1]), (3, 700010, [0, 0])] {
        let request = tick(sequence, time, obs);
        let (a, signal_a) = checked(future.step(&request, left.as_ref()));
        let (b, signal_b) = checked(current.step(&request, right.as_ref()));
        assert_eq!(a.probability_bits(), b.probability_bits());
        assert_ne!(signal_a.activation_q24, signal_b.activation_q24);
        left = Some(a);
        right = Some(b);
    }
    let young = checked(propagate(
        [1.0, 0.0, 0.0, 0.0],
        /*rate*/ 1.25,
        /*micros*/ 1_000_000,
    ));
    let old = checked(propagate(
        [0.0, 1.0, 0.0, 0.0],
        /*rate*/ 1.25,
        /*micros*/ 1_000_000,
    ));
    assert!((young[0] + young[1] - old[0] - old[1]).abs() > 0.1);
}

#[test]
fn phase_belief_valid_extreme_emissions_and_identity_fences() {
    let mut wire = numeric();
    let low = (FLOOR as f32).to_bits();
    let high = (1.0_f32 - FLOOR as f32).to_bits();
    let emissions = [[[low, low, high, high], [high, high, low, low]]; 2];
    wire["emission_bits"] = serde_json::json!(emissions);
    let config = checked(load(&wire));
    let (prior, _) = checked(config.step(
        &tick(/*sequence*/ 1, /*time*/ 10, [1, 1]),
        /*previous*/ None,
    ));
    let (after, _) =
        checked(config.step(&tick(/*sequence*/ 2, 10 + MAX_GAP, [1, 1]), Some(&prior)));
    assert_eq!(prior.probability_bits(), after.probability_bits());
    assert!(after.probabilities().iter().all(|&p| p > 0.0));
    assert!(after.probabilities()[2] < 1.0 / Q as f64);
    let (opposite, _) =
        checked(config.step(&tick(/*sequence*/ 2, 10 + MAX_GAP, [1, -1]), Some(&prior)));
    assert_eq!(opposite.probabilities(), [0.25; 4]);
    let last = u64::MAX - config.numeric.forecast_horizon_micros;
    assert!(
        config
            .step(&tick(/*sequence*/ 1, last, [0, 0]), /*previous*/ None)
            .is_ok()
    );
    assert!(
        config
            .step(
                &tick(/*sequence*/ 1, last + 1, [0, 0]),
                /*previous*/ None
            )
            .is_err()
    );
    let bytes = checked(serde_json::to_vec(&wire));
    for (generation, runtime, epoch) in [
        (
            checked(Generation::new(/*value*/ 2)),
            d("runtime"),
            d("clock-epoch"),
        ),
        (config.generation, d("changed-runtime"), d("clock-epoch")),
        (config.generation, d("runtime"), d("changed-clock")),
    ] {
        let other = checked(PhaseBeliefConfigV1::parse_numeric(
            &bytes,
            d("normalization"),
            generation,
            runtime,
            epoch,
        ));
        assert!(
            other
                .step(&tick(/*sequence*/ 2, /*time*/ 11, [0, 0]), Some(&prior))
                .is_err()
        );
    }
}
