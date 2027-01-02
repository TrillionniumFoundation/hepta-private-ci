use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

const NUMERIC: &[u8] = include_bytes!("../fixtures/phase_pair_numeric_v1.json");
const TOLERANCE: f64 = 2.0e-11;
const START: u64 = (1 << 63) + 17;

fn config(horizon: u64) -> PhasePairProgramConfigV1 {
    let mut value: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    value["forecast_horizon_micros"] = horizon.into();
    let bytes = if horizon == 0 {
        NUMERIC.to_vec()
    } else {
        checked(serde_json::to_vec(&value))
    };
    checked(PhasePairProgramConfigV1::parse_numeric(
        &bytes,
        SELECTOR,
        d("normalization"),
        checked(Generation::new(/*value*/ 1)),
        d("runtime"),
        d("clock"),
    ))
}

#[derive(Clone, Copy)]
enum Goal {
    Keep,
    Fast,
    Slow,
}

fn tick(sequence: u64, time: u64, observations: [i8; 2], goal: Goal) -> CellKernelTickV1 {
    let mut drive = vec![
        i64::from(observations[0]) * Q,
        i64::from(observations[1]) * Q,
        0,
        0,
        0,
        0,
    ];
    drive[match goal {
        Goal::Keep => 2,
        Goal::Fast => 3,
        Goal::Slow => 4,
    }] = Q;
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        body_digest: d("body"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: time,
        drive_q24: drive,
        prediction_q24: vec![0; WIDTH],
    }
}

fn marginals(p: [f64; 16]) -> [[f64; 4]; 2] {
    let mut out = [[0.0; 4]; 2];
    for (index, value) in p.into_iter().enumerate() {
        out[0][index / 4] += value;
        out[1][index % 4] += value;
    }
    out
}

// Independent full 16x16 generator uniformization, not the candidate axis helper.
// Every listed interval has mu<=88. Truncation after n=256 has Poisson tail
// <= exp(-88)*(e*88/257)^257 < 1e-45; F64 error is separately covered by tolerance.
fn joint_oracle(prior: [f64; 16], rates: [f64; 2], micros: u64) -> [f64; 16] {
    if micros == 0 {
        return prior;
    }
    let lambda = rates[0] + rates[1];
    let mu = lambda * micros as f64 / 1_000_000.0;
    assert!(mu <= 88.0);
    let mut generator = [[0.0; 16]; 16];
    for (index, row) in generator.iter_mut().enumerate() {
        let (i, j) = (index / 4, index % 4);
        row[index] = -lambda;
        row[4 * ((i + 1) % 4) + j] = rates[0];
        row[4 * i + (j + 1) % 4] = rates[1];
    }
    let mut embedded = [[0.0; 16]; 16];
    for i in 0..16 {
        for j in 0..16 {
            embedded[i][j] = generator[i][j] / lambda + if i == j { 1.0 } else { 0.0 };
        }
    }
    let mut power = prior;
    let mut term = (-mu).exp();
    let mut out = prior.map(|v| term * v);
    for n in 1..=256 {
        let mut next = [0.0; 16];
        for i in 0..16 {
            for j in 0..16 {
                next[j] += power[i] * embedded[i][j];
            }
        }
        power = next;
        term *= mu / f64::from(n);
        for i in 0..16 {
            out[i] += term * power[i];
        }
    }
    out
}

fn oracle_observe(
    numeric: &PhasePairNumeric,
    prior: [f64; 16],
    observations: [i8; 2],
    dt: u64,
) -> ([f64; 16], f64) {
    let rates = numeric.rate_bits.map(|b| f64::from(f32::from_bits(b)));
    let mut out = joint_oracle(prior, rates, dt);
    for (index, mass) in out.iter_mut().enumerate() {
        let f = if index / 4 < 2 { 1 } else { -1 };
        let s = if index % 4 < 2 { 1 } else { -1 };
        for (channel, measured) in observations.into_iter().enumerate() {
            if measured != 0 {
                let truth = [f, f * s][channel];
                *mass *= f64::from(f32::from_bits(
                    numeric.correct_wrong_bits[channel][usize::from(measured != truth)],
                ));
            }
        }
    }
    let evidence: f64 = out.iter().sum();
    assert!(evidence > 0.0);
    (out.map(|v| v / evidence), evidence)
}

fn close(actual: [f64; 16], expected: [f64; 16]) {
    assert!(
        actual
            .iter()
            .all(|v| v.is_finite() && (0.0..=1.0).contains(v))
    );
    assert!((actual.iter().sum::<f64>() - 1.0).abs() < TOLERANCE);
    for (a, e) in actual.into_iter().zip(expected) {
        assert!((a - e).abs() < TOLERANCE, "{a} != {e}");
    }
}

#[test]
fn phase_pair_full_joint_matches_independent_generator_and_forecast() {
    let config = config(/*horizon*/ 0);
    let numeric = &config.numeric;
    let rates = numeric.rate_bits.map(|b| f64::from(f32::from_bits(b)));
    let mut actual_prior = [1.0 / 16.0; 16];
    let mut oracle_prior = actual_prior;
    for (index, (dt, observations, horizon)) in [
        (0, [1, -1], 0),
        (1, [0, 0], 1_600_000),
        (125_000, [1, 0], 1_600_000),
        (400_000, [0, 1], 0),
        (1_600_000, [-1, 1], 125_000),
        (32_000_000, [0, 0], 0),
        (64_000_000, [-1, 0], 64_000_000),
    ]
    .into_iter()
    .enumerate()
    {
        let (actual, evidence) = checked(numeric.observe(actual_prior, observations, dt));
        let (expected, expected_evidence) = oracle_observe(numeric, oracle_prior, observations, dt);
        let forecast = checked(numeric.propagate(actual, horizon));
        let expected_forecast = joint_oracle(expected, rates, horizon);
        close(actual, expected);
        close(forecast, expected_forecast);
        assert!((evidence - expected_evidence).abs() < TOLERANCE);
        println!(
            "PHASE_PAIR_NUMERIC_CASE {}",
            serde_json::json!({
                "case": index, "elapsed_micros": dt, "horizon_micros": horizon,
                "posterior_bits": actual.map(f64::to_bits), "oracle_bits": expected.map(f64::to_bits),
                "evidence_bits": evidence.to_bits(), "oracle_evidence_bits": expected_evidence.to_bits(),
                "forecast_bits": forecast.map(f64::to_bits), "oracle_forecast_bits": expected_forecast.map(f64::to_bits),
            })
        );
        actual_prior = actual;
        oracle_prior = expected;
    }
}

#[test]
fn phase_pair_cross_tick_projection_loses_information_but_same_tick_marginals_match() {
    let config = config(/*horizon*/ 0);
    let numeric = &config.numeric;
    let (same_tick, _) = checked(numeric.observe([1.0 / 16.0; 16], [1, -1], /*micros*/ 0));
    let margins = marginals(same_tick);
    assert_eq!(
        (margins[0][0] + margins[0][1], margins[1][0] + margins[1][1]),
        (0.75, 0.3125)
    );
    let product = std::array::from_fn(|k| margins[0][k / 4] * margins[1][k % 4]);
    assert_eq!(marginals(product), margins);
    assert_ne!(product, same_tick);

    let (first, _) = checked(numeric.observe([1.0 / 16.0; 16], [0, -1], /*micros*/ 0));
    assert_eq!(marginals(first), [[0.25; 4]; 2]);
    let projected = [1.0 / 16.0; 16];
    let dt = 125_000;
    let (joint, _) = checked(numeric.observe(first, [1, 0], dt));
    let (factorized, _) = checked(numeric.observe(projected, [1, 0], dt));
    let m = marginals(joint);
    let naive = marginals(factorized);
    let expected = 0.5
        - 0.5
            * 0.5
            * 0.75
            * (-1.375_f64 * 0.125).exp()
            * (1.25_f64 * 0.125).cos()
            * (0.125_f64 * 0.125).cos();
    assert!((m[1][0] + m[1][1] - expected).abs() < TOLERANCE);
    assert!((naive[1][0] + naive[1][1] - 0.5).abs() < TOLERANCE);
    assert!(expected < 0.4);
    println!(
        "PHASE_PAIR_CORRELATION {}",
        serde_json::json!({
            "elapsed_micros": dt, "first_bits": first.map(f64::to_bits),
            "joint_bits": joint.map(f64::to_bits), "projected_bits": factorized.map(f64::to_bits),
            "slow_plus": m[1][0] + m[1][1], "factorized_slow_plus": naive[1][0] + naive[1][1],
        })
    );
}

#[test]
fn phase_pair_fast_mixing_preserves_slow_information() {
    let config = config(/*horizon*/ 0);
    let numeric = &config.numeric;
    let (prior, _) = checked(numeric.observe([1.0 / 16.0; 16], [1, -1], /*micros*/ 0));
    let actual = checked(numeric.propagate(prior, /*micros*/ 32_000_000));
    let expected = joint_oracle(prior, [1.25, 0.125], /*micros*/ 32_000_000);
    close(actual, expected);
    let margins = marginals(actual);
    for mass in margins[0] {
        assert!((mass - 0.25).abs() < TOLERANCE);
    }
    assert!((margins[1][0] + margins[1][1] - 0.5).abs() > 0.001);
    assert!(
        actual
            .iter()
            .zip([1.0 / 16.0; 16])
            .any(|(a, b)| (a - b).abs() > 0.0001)
    );
}

#[test]
fn phase_pair_goal_is_causal_nondecaying_and_forecast_is_read_only() {
    let config = config(/*horizon*/ 0);
    let (fast, fast_signal) = checked(config.step(
        &tick(/*sequence*/ 1, START, [1, -1], Goal::Fast),
        /*previous*/ None,
    ));
    let (mut slow, slow_signal) = checked(config.step(
        &tick(/*sequence*/ 1, START, [1, -1], Goal::Slow),
        /*previous*/ None,
    ));
    assert_eq!(fast.probability_bits(), slow.probability_bits());
    assert_eq!(
        (fast.program_state_bits(), slow.program_state_bits()),
        (&[0][..], &[1][..])
    );
    assert_eq!(
        fast_signal,
        CellKernelSignalV1 {
            activation_q24: vec![3 * Q / 4, Q / 4, 0, 0, Q, 0],
            active_fraction_ppm: 500_000,
            prediction_error_q24: Q / 4,
            projection_count: 0,
        }
    );
    assert_eq!(
        slow_signal,
        CellKernelSignalV1 {
            activation_q24: vec![5 * Q / 16, 11 * Q / 16, 0, Q, Q, 0],
            active_fraction_ppm: 666_666,
            prediction_error_q24: 5 * Q / 16,
            projection_count: 0,
        }
    );
    let delayed = self::config(/*horizon*/ 1_600_000);
    let (future, future_signal) = checked(delayed.step(
        &tick(/*sequence*/ 1, START, [1, -1], Goal::Fast),
        /*previous*/ None,
    ));
    assert_eq!(future.probability_bits(), fast.probability_bits());
    assert_eq!(future.program_state_bits(), fast.program_state_bits());
    let expected = joint_oracle(
        fast.probabilities(),
        [1.25, 0.125],
        /*micros*/ 1_600_000,
    );
    let plus = (expected[..8].iter().sum::<f64>() * Q as f64).round() as i64;
    assert_eq!(
        future_signal,
        CellKernelSignalV1 {
            activation_q24: vec![plus, Q - plus, 0, 0, Q, 0],
            active_fraction_ppm: 500_000,
            prediction_error_q24: plus.min(Q - plus),
            projection_count: 0,
        }
    );
    assert!(plus < Q / 2);
    assert_ne!(future, fast);
    for sequence in 2..=4 {
        let time = slow.monotonic_micros() + 64_000_000;
        let (next, _) =
            checked(config.step(&tick(sequence, time, [0, 0], Goal::Keep), Some(&slow)));
        assert_eq!(next.program_state_bits(), &[1]);
        slow = next;
    }
    let saved = slow.clone();
    let forecast = checked(
        config
            .numeric
            .propagate(slow.probabilities(), /*micros*/ 1_600_000),
    );
    assert!(forecast.iter().all(|v| v.is_finite()));
    assert_eq!(slow, saved);
    assert_eq!(
        (slow.sequence(), slow.monotonic_micros()),
        (4, START + 192_000_000)
    );
}

#[test]
fn phase_pair_frontier_and_numeric_edits_reject_without_state_relabeling() {
    let config = config(/*horizon*/ 0);
    let (prior, _) = checked(config.step(
        &tick(/*sequence*/ 1, START, [1, -1], Goal::Slow),
        /*previous*/ None,
    ));
    let saved = prior.clone();
    let good = tick(/*sequence*/ 2, START + 1, [0, 0], Goal::Keep);
    let (next, _) = checked(config.step(&good, Some(&prior)));
    assert_eq!(next.monotonic_micros(), START + 1);
    for kind in 0..5 {
        let mut bad = good.clone();
        match kind {
            0 => bad.monotonic_micros = START,
            1 => bad.monotonic_micros = START + 64_000_001,
            2 => bad.drive_q24[3] = Q,
            3 => bad.prediction_q24[0] = 1,
            4 => bad.scope_digest = d("different"),
            _ => unreachable!(),
        }
        assert!(config.step(&bad, Some(&prior)).is_err());
        assert_eq!(prior, saved);
    }
    let mut wrong = config.clone();
    wrong.clock_epoch = d("different-clock");
    assert!(wrong.step(&good, Some(&prior)).is_err());
    for kind in 0..3 {
        let mut edited: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
        match kind {
            0 => edited["rate_bits"][0] = 2.0_f32.to_bits().into(),
            1 => {
                edited["correct_wrong_bits"][0] =
                    serde_json::json!([0.875_f32.to_bits(), 0.125_f32.to_bits(),])
            }
            2 => edited["forecast_horizon_micros"] = 1_600_000_u64.into(),
            _ => unreachable!(),
        }
        let bytes = checked(serde_json::to_vec(&edited));
        let changed = checked(PhasePairProgramConfigV1::parse_numeric(
            &bytes,
            SELECTOR,
            d("normalization"),
            checked(Generation::new(/*value*/ 1)),
            d("runtime"),
            d("clock"),
        ));
        assert!(changed.step(&good, Some(&prior)).is_err());
        assert_eq!(prior, saved);
    }
    let mut malformed = prior.clone();
    let p = malformed.probabilities();
    malformed.probability_bits[1] = (p[0] + p[1]).to_bits();
    malformed.probability_bits[0] = (-0.0_f64).to_bits();
    malformed.digest = malformed.calculate_digest();
    assert!(config.step(&good, Some(&malformed)).is_err());
    let delayed = self::config(/*horizon*/ 1_600_000);
    assert!(
        delayed
            .step(
                &tick(/*sequence*/ 1, u64::MAX, [0, 0], Goal::Keep),
                /*previous*/ None
            )
            .is_err()
    );
    let mut selector = SELECTOR.to_vec();
    selector.push(b' ');
    assert!(
        PhasePairProgramConfigV1::parse_numeric(
            NUMERIC,
            &selector,
            d("normalization"),
            checked(Generation::new(/*value*/ 1)),
            d("runtime"),
            d("clock")
        )
        .is_err()
    );
    assert_eq!(prior, saved);
}
