use super::*;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

const NUMERIC: &[u8] = include_bytes!("../fixtures/phase_pair_numeric_v1.json");
const SELECTOR: &[u8] = include_bytes!("../fixtures/phase_pair_program_selector_v1.json");
const HEAD: &[u8] = include_bytes!("../fixtures/phase_pair_gate_value_v1.json");
const START: u64 = (1 << 63) + 17;
const Q: i64 = 1 << 24;
const TOLERANCE: f64 = 2.0e-11;
const MARGIN: f64 = 1.0 / 4_294_967_296.0;

fn config(epoch: &str, generation: u64) -> PhasePairProgramConfigV1 {
    checked(PhasePairProgramConfigV1::parse_numeric(
        NUMERIC,
        SELECTOR,
        d("normalization"),
        checked(Generation::new(generation)),
        d("runtime"),
        d(epoch),
    ))
}

fn tick(sequence: u64, time: u64, correlation_report: i8) -> CellKernelTickV1 {
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        body_digest: d("body"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: time,
        drive_q24: vec![0, i64::from(correlation_report) * Q, Q, 0, 0, 0],
        prediction_q24: vec![0; 6],
    }
}

// Independent mechanical world: enumerate initial physical gate positions,
// one noisy same-sign report, then independent Poisson jump counts modulo four.
// No production generator, propagator, emission helper, mask or weights are read.
// Here mu <= 2.5. Tail after n=64 is at most
// exp(-2.5) * (e*2.5/65)^65 < 2e-65; F64 error is checked only on these cases.
fn poisson_residues(mu: f64) -> [f64; 4] {
    assert!((0.0..=2.5).contains(&mu));
    let mut out = [0.0; 4];
    let mut term = (-mu).exp();
    out[0] = term;
    for n in 1..=64 {
        term *= mu / n as f64;
        out[n % 4] += term;
    }
    out
}

fn mechanical_world(report: i8, micros: u64) -> ([f64; 16], f64) {
    assert!(report == -1 || report == 1);
    let seconds = micros as f64 / 1_000_000.0;
    let fast_jumps = poisson_residues(1.25 * seconds);
    let slow_jumps = poisson_residues(0.125 * seconds);
    let mut out = [0.0; 16];
    let mut evidence = 0.0;
    for fast in 0..4 {
        for slow in 0..4 {
            let truth = if (fast < 2) == (slow < 2) { 1 } else { -1 };
            let likelihood = if report == truth {
                7.0 / 8.0
            } else {
                1.0 / 8.0
            };
            let mass = likelihood / 16.0;
            evidence += mass;
            for (nf, pf) in fast_jumps.into_iter().enumerate() {
                for (ns, ps) in slow_jumps.into_iter().enumerate() {
                    out[4 * ((fast + nf) % 4) + (slow + ns) % 4] += mass * pf * ps;
                }
            }
        }
    }
    (out.map(|p| p / evidence), evidence)
}

fn probability_of_success(p: [f64; 16]) -> f64 {
    p.into_iter()
        .enumerate()
        .filter_map(|(i, mass)| (i / 4 < 2 && i % 4 < 2).then_some(mass))
        .sum()
}

fn product_of_marginals(p: [f64; 16]) -> [f64; 16] {
    let mut fast = [0.0; 4];
    let mut slow = [0.0; 4];
    for (i, mass) in p.into_iter().enumerate() {
        fast[i / 4] += mass;
        slow[i % 4] += mass;
    }
    std::array::from_fn(|i| fast[i / 4] * slow[i % 4])
}

#[test]
fn phase_pair_gate_joint_and_time_advice_match_independent_world() {
    let config = config("clock", /*generation*/ 1);
    let head = checked(PhasePairGateValueHeadV1::parse_numeric(HEAD, &config));
    // Each time is a separate one-action trial, not repeated rewards on a path.
    for micros in [0, 125_000, 500_000, 2_000_000] {
        let mut full_gain = 0.0;
        let mut product_gain = 0.0;
        let mut frozen_clock_gain = 0.0;
        for report in [-1, 1] {
            let (initial, _) =
                checked(config.step(&tick(/*sequence*/ 1, START, report), /*previous*/ None));
            let original = initial.clone();
            let initial_advice = checked(head.advise(&initial, d("clock"), START));
            let current = if micros == 0 {
                initial.clone()
            } else {
                checked(config.step(
                    &tick(
                        /*sequence*/ 2,
                        START + micros,
                        /*correlation_report*/ 0,
                    ),
                    Some(&initial),
                ))
                .0
            };
            let advice = checked(head.advise(&current, d("clock"), START + micros));
            checked(head.revalidate(&advice, &current, d("clock"), START + micros));
            let (world, evidence) = mechanical_world(report, micros);
            let actual = current.probabilities();
            for (a, e) in actual.into_iter().zip(world) {
                assert!((a - e).abs() < TOLERANCE, "{a} != {e}");
            }
            let world_q = probability_of_success(world);
            let seconds = micros as f64 / 1_000_000.0;
            let delta = (3.0 / 16.0)
                * (-1.375 * seconds).exp()
                * (1.25 * seconds).cos()
                * (0.125 * seconds).cos();
            let analytic_q = 0.25 + f64::from(report) * delta;
            let value = f64::from_bits(advice.expected_net_value_bits);
            assert!((world_q - analytic_q).abs() < TOLERANCE);
            assert!((value - (world_q - 0.25)).abs() < TOLERANCE);
            assert_eq!(evidence, 0.5);
            assert_eq!(
                advice.choice,
                if world_q - 0.25 > MARGIN {
                    PhasePairGateChoiceV1::Act
                } else {
                    PhasePairGateChoiceV1::Abstain
                }
            );
            let projected_value = checked(head.evaluate(product_of_marginals(actual)));
            assert!(projected_value.abs() <= MARGIN);
            if advice.choice == PhasePairGateChoiceV1::Act {
                full_gain += evidence * (world_q - 0.25);
            }
            if projected_value > MARGIN {
                product_gain += evidence * (world_q - 0.25);
            }
            // The old choice is only a labelled ablation. A stale checkpoint is
            // never relabelled with a current time or accepted by the actual API.
            if initial_advice.choice == PhasePairGateChoiceV1::Act {
                frozen_clock_gain += evidence * (world_q - 0.25);
            }
            if micros != 0 {
                assert!(head.advise(&initial, d("clock"), START + micros).is_err());
                assert!(
                    head.revalidate(&initial_advice, &current, d("clock"), START + micros)
                        .is_err()
                );
            }
            assert_eq!(initial, original);
            println!(
                "PHASE_PAIR_GATE_CASE {}",
                serde_json::json!({
                    "elapsed_micros": micros, "report": report, "one_action_budget": 1,
                    "checkpoint": advice.checkpoint_digest.as_array(),
                    "config": advice.config_digest.as_array(), "clock": advice.clock_epoch.as_array(),
                    "head": advice.head_digest.as_array(), "artifact": advice.artifact_digest.as_array(),
                    "checkpoint_sequence": advice.checkpoint_sequence, "time": advice.monotonic_micros,
                    "posterior_bits": actual.map(f64::to_bits), "world_bits": world.map(f64::to_bits),
                    "world_success": world_q, "analytic_success": analytic_q,
                    "net_value": value, "choice": format!("{:?}", advice.choice),
                    "product_value": projected_value,
                })
            );
        }
        assert_eq!(product_gain, 0.0);
        if micros == 0 {
            assert!((full_gain - 3.0 / 32.0).abs() < TOLERANCE);
        }
        if micros == 2_000_000 {
            assert!(full_gain > 0.0);
            assert!(frozen_clock_gain < 0.0);
            assert!((full_gain + frozen_clock_gain).abs() < TOLERANCE);
        }
        println!(
            "PHASE_PAIR_GATE_GAIN {}",
            serde_json::json!({"elapsed_micros": micros, "full": full_gain,
                "product": product_gain, "frozen_clock": frozen_clock_gain})
        );
    }
}

#[test]
fn phase_pair_gate_rejects_stale_config_clock_and_altered_advice() {
    let config = config("clock", /*generation*/ 1);
    let head = checked(PhasePairGateValueHeadV1::parse_numeric(HEAD, &config));
    let (checkpoint, _) = checked(config.step(
        &tick(/*sequence*/ 1, START, /*correlation_report*/ 1),
        /*previous*/ None,
    ));
    let advice = checked(head.advise(&checkpoint, d("clock"), START));
    assert!(head.advise(&checkpoint, d("other-clock"), START).is_err());
    for now in [0, START - 1, START + 1] {
        assert!(head.advise(&checkpoint, d("clock"), now).is_err());
    }
    let (other_checkpoint, _) = checked(config.step(
        &tick(/*sequence*/ 1, START, /*correlation_report*/ -1),
        /*previous*/ None,
    ));
    assert!(
        head.revalidate(&advice, &other_checkpoint, d("clock"), START)
            .is_err()
    );
    let changed_config = self::config("clock", /*generation*/ 2);
    let changed_head = checked(PhasePairGateValueHeadV1::parse_numeric(
        HEAD,
        &changed_config,
    ));
    assert!(changed_head.advise(&checkpoint, d("clock"), START).is_err());
    let mut changed = advice.clone();
    changed.expected_net_value_bits = f64::NAN.to_bits();
    assert!(
        head.revalidate(&changed, &checkpoint, d("clock"), START)
            .is_err()
    );
    changed = advice.clone();
    changed.choice = PhasePairGateChoiceV1::Abstain;
    assert!(
        head.revalidate(&changed, &checkpoint, d("clock"), START)
            .is_err()
    );
    let mut respelled = HEAD.to_vec();
    respelled.push(b'\n');
    let changed_head = checked(PhasePairGateValueHeadV1::parse_numeric(&respelled, &config));
    assert!(
        changed_head
            .revalidate(&advice, &checkpoint, d("clock"), START)
            .is_err()
    );
    checked(head.revalidate(&advice, &checkpoint, d("clock"), START));
}

#[test]
fn phase_pair_gate_tie_and_roundoff_deadband_abstain() {
    let config = config("clock", /*generation*/ 1);
    let head = checked(PhasePairGateValueHeadV1::parse_numeric(HEAD, &config));
    let (initial, _) = checked(config.step(
        &tick(/*sequence*/ 1, START, /*correlation_report*/ 0),
        /*previous*/ None,
    ));
    let (later, _) = checked(config.step(
        &tick(
            /*sequence*/ 2,
            START + 2_000_000,
            /*correlation_report*/ 0,
        ),
        Some(&initial),
    ));
    for checkpoint in [&initial, &later] {
        let advice = checked(head.advise(checkpoint, d("clock"), checkpoint.monotonic_micros()));
        assert!(f64::from_bits(advice.expected_net_value_bits).abs() <= MARGIN);
        assert_eq!(advice.choice, PhasePairGateChoiceV1::Abstain);
    }
}

#[test]
fn phase_pair_gate_payoff_edit_changes_loaded_value_without_mutating_pair() {
    let config = config("clock", /*generation*/ 1);
    let head = checked(PhasePairGateValueHeadV1::parse_numeric(HEAD, &config));
    let (checkpoint, _) = checked(config.step(
        &tick(/*sequence*/ 1, START, /*correlation_report*/ 1),
        /*previous*/ None,
    ));
    let original = checkpoint.clone();
    let mut edited: serde_json::Value = checked(serde_json::from_slice(HEAD));
    edited["cost_bits"] = 0.5_f32.to_bits().into();
    edited["coefficient_bits"][16] = (-0.5_f32).to_bits().into();
    let bytes = checked(serde_json::to_vec(&edited));
    let changed = checked(PhasePairGateValueHeadV1::parse_numeric(&bytes, &config));
    let before = checked(head.advise(&checkpoint, d("clock"), START));
    let after = checked(changed.advise(&checkpoint, d("clock"), START));
    assert_eq!(before.choice, PhasePairGateChoiceV1::Act);
    assert_eq!(after.choice, PhasePairGateChoiceV1::Abstain);
    assert_eq!(f64::from_bits(after.expected_net_value_bits), -1.0 / 16.0);
    assert_ne!(before.head_digest, after.head_digest);
    assert_eq!(checkpoint, original);
}

#[test]
fn phase_pair_gate_invalid_artifacts_and_probability_domains_are_rejected() {
    let config = config("clock", /*generation*/ 1);
    let head = checked(PhasePairGateValueHeadV1::parse_numeric(HEAD, &config));
    for bits in [
        f32::NAN.to_bits(),
        f32::INFINITY.to_bits(),
        (-1.0_f32).to_bits(),
    ] {
        let mut value: serde_json::Value = checked(serde_json::from_slice(HEAD));
        value["coefficient_bits"][0] = bits.into();
        assert!(
            PhasePairGateValueHeadV1::parse_numeric(&checked(serde_json::to_vec(&value)), &config)
                .is_err()
        );
    }
    for (field, bits) in [
        ("benefit_bits", f32::NAN.to_bits()),
        ("cost_bits", (-1.0_f32).to_bits()),
        ("abstain_margin_bits", 0.0_f32.to_bits()),
    ] {
        let mut value: serde_json::Value = checked(serde_json::from_slice(HEAD));
        value[field] = bits.into();
        assert!(
            PhasePairGateValueHeadV1::parse_numeric(&checked(serde_json::to_vec(&value)), &config)
                .is_err()
        );
    }
    let mut value: serde_json::Value = checked(serde_json::from_slice(HEAD));
    value["success_indices"][0] = 2.into();
    assert!(
        PhasePairGateValueHeadV1::parse_numeric(&checked(serde_json::to_vec(&value)), &config)
            .is_err()
    );
    assert!(PhasePairGateValueHeadV1::parse_numeric(&vec![b' '; 4097], &config).is_err());
    for invalid in [f64::NAN, f64::INFINITY, -0.01, -0.0, 1.01] {
        let mut p = [1.0 / 16.0; 16];
        p[0] = invalid;
        assert!(head.evaluate(p).is_err());
    }
    assert!(head.evaluate([0.0; 16]).is_err());
}
