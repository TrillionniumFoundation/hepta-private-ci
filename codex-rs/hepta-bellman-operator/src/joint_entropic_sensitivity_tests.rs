use super::*;

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 2e-12 * expected.abs(),
        "{actual:.17e} != {expected:.17e}"
    );
}

#[test]
fn two_point_laws_attain_the_modulus() {
    use crate::FrozenJointEntropicTargetV1;
    use crate::WorldModelSampleV1;
    use crate::evaluate_joint_entropic;
    use crate::fit_joint_transition_model;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::StableId;

    let id = |name| StableId::new(name).unwrap();
    for eta in [0.05, 1.0, 10.0] {
        let target = FrozenJointEntropicTargetV1::new(
            id("target"),
            Digest32::of_bytes(b"fixed-outcome-contract"),
            eta,
            vec![(id("terminal"), 0.0)],
        )
        .unwrap();
        for low_count in 1..8 {
            let rows = (0..8)
                .map(|sample| WorldModelSampleV1 {
                    sample_id: StableId::new(format!("sample-{sample}")).unwrap(),
                    state_id: id("state"),
                    action_id: id("action"),
                    next_state_id: id("terminal"),
                    outcome: if sample < low_count {
                        FixedQ32::ZERO
                    } else {
                        FixedQ32::ONE
                    },
                    evidence_digest: Digest32::of_bytes(format!("evidence-{sample}").as_bytes()),
                })
                .collect();
            let model = fit_joint_transition_model(
                id("model"),
                Digest32::of_bytes(b"dataset"),
                rows,
            )
            .unwrap();
            let estimate =
                evaluate_joint_entropic(&model, &id("state"), &id("action"), &target).unwrap();
            let delta = f64::from(low_count) / 8.0;
            let modulus = joint_entropic_tv_modulus_f64_v1(eta, /*payoff_range*/ 1.0, delta)
                .unwrap();
            close(1.0 - estimate.value_f64, modulus);
            assert_eq!(
                (estimate.population_error_bound, estimate.numerical_error_bound),
                (None, None)
            );
        }
    }
}

#[test]
fn bound_covers_all_small_three_point_count_laws() {
    let laws: Vec<[f64; 3]> = (0..=4)
        .flat_map(|first| {
            (0..=4 - first).map(move |second| {
                [
                    f64::from(first) / 4.0,
                    f64::from(second) / 4.0,
                    f64::from(4 - first - second) / 4.0,
                ]
            })
        })
        .collect();
    let payoffs = [-0.75, 0.3, 1.25];
    for eta in [0.1_f64, 1.0, 4.0] {
        let ce = |law: &[f64; 3]| {
            -law.iter()
                .zip(payoffs)
                .map(|(mass, payoff)| mass * (-eta * payoff).exp())
                .sum::<f64>()
                .ln()
                / eta
        };
        for first in &laws {
            for second in &laws {
                let delta = first
                    .iter()
                    .zip(second)
                    .map(|(left, right)| (left - right).abs())
                    .sum::<f64>()
                    / 2.0;
                let modulus = joint_entropic_tv_modulus_f64_v1(eta, /*payoff_range*/ 2.0, delta)
                    .unwrap();
                assert!((ce(first) - ce(second)).abs() <= modulus + 2e-14);
            }
        }
    }
}

#[test]
fn improves_the_previous_linear_bound_and_preserves_units() {
    let eta: f64 = 4.0;
    let range: f64 = 3.0;
    let delta: f64 = 0.01;
    let modulus = joint_entropic_tv_modulus_f64_v1(eta, range, delta).unwrap();
    let old_bound = (delta * (eta * range).exp_m1() / eta).min(range);
    assert!(modulus < 0.7 * old_bound);
    for scale in [1e-200, 0.01, 1.0, 100.0, 1e200] {
        let rescaled = joint_entropic_tv_modulus_f64_v1(eta / scale, range * scale, delta)
            .unwrap();
        close(rescaled, scale * modulus);
    }
}

#[test]
fn small_risk_limit_survives_scaled_range_underflow() {
    let delta = 0.2;
    let range = 3.0;
    let mut previous = range;
    for eta in [1e-2, 1e-4, 1e-8, 1e-12, 1e-300] {
        let modulus = joint_entropic_tv_modulus_f64_v1(eta, range, delta).unwrap();
        assert!(modulus >= delta * range);
        assert!(modulus <= previous);
        previous = modulus;
    }
    close(previous, delta * range);
    let smallest = f64::from_bits(/*v*/ 1);
    close(
        joint_entropic_tv_modulus_f64_v1(
            smallest,
            /*payoff_range*/ 0.5,
            /*total_variation_bound*/ 0.25,
        )
        .unwrap(),
        /*expected*/ 0.125,
    );
    assert_eq!(
        joint_entropic_tv_modulus_f64_v1(
            f64::MAX,
            smallest,
            /*total_variation_bound*/ 0.5,
        ),
        Ok(smallest)
    );
}

#[test]
fn large_risk_and_tiny_mass_do_not_overflow_intermediates() {
    let eta = 0.001;
    let range = 1e6;
    let delta: f64 = 0.01;
    close(
        joint_entropic_tv_modulus_f64_v1(eta, range, delta).unwrap(),
        range + delta.ln() / eta,
    );
    assert_eq!(
        joint_entropic_tv_modulus_f64_v1(
            f64::MAX,
            f64::MAX,
            /*total_variation_bound*/ 0.5,
        ),
        Ok(f64::MAX)
    );
    let smallest = f64::from_bits(/*v*/ 1);
    close(
        joint_entropic_tv_modulus_f64_v1(
            /*eta*/ 1e-300,
            /*payoff_range*/ 1e300,
            smallest,
        )
        .unwrap(),
        smallest / 1e-300 * 1.0_f64.exp_m1(),
    );
}

#[test]
fn exact_boundaries_and_invalid_domains_are_explicit() {
    for eta in [1e-300, 1.0, f64::MAX] {
        assert_eq!(
            (
                joint_entropic_tv_modulus_f64_v1(
                    eta,
                    /*payoff_range*/ 3.0,
                    /*total_variation_bound*/ 0.0,
                ),
                joint_entropic_tv_modulus_f64_v1(
                    eta,
                    /*payoff_range*/ 0.0,
                    /*total_variation_bound*/ 0.5,
                ),
                joint_entropic_tv_modulus_f64_v1(
                    eta,
                    /*payoff_range*/ 3.0,
                    /*total_variation_bound*/ 1.0,
                ),
            ),
            (Ok(0.0), Ok(0.0), Ok(3.0))
        );
    }
    for eta in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        assert_eq!(
            joint_entropic_tv_modulus_f64_v1(
                eta,
                /*payoff_range*/ 0.0,
                /*total_variation_bound*/ 0.0,
            ),
            Err(JointEntropicError::InvalidEta)
        );
    }
    for range in [-1.0, f64::NAN, f64::INFINITY] {
        assert!(
            joint_entropic_tv_modulus_f64_v1(
                /*eta*/ 1.0,
                range,
                /*total_variation_bound*/ 0.0,
            )
            .is_err()
        );
    }
    for delta in [-0.01, 1.01, f64::NAN, f64::INFINITY] {
        assert!(
            joint_entropic_tv_modulus_f64_v1(/*eta*/ 1.0, /*payoff_range*/ 0.0, delta)
                .is_err()
        );
    }
    assert!(
        joint_entropic_tv_modulus_f64_v1(
            /*eta*/ 1.0,
            f64::from_bits(/*v*/ 1),
            /*total_variation_bound*/ 0.25,
        )
        .is_err()
    );
}
