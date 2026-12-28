use super::*;

fn id(label: &str) -> StableId {
    StableId::new(label).unwrap()
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 2e-13 * expected.abs().max(1.0),
        "{actual} != {expected}"
    );
}

fn frozen(
    shape: RiskFilterShapeV1,
    eta: f64,
    atoms: Vec<RiskObservationAtomV1>,
) -> FrozenRiskObservationModelV1 {
    FrozenRiskObservationModelV1::new(
        id("finite-filter-model"),
        digest("state-action-observation-encoding-and-net-reward-v1"),
        shape,
        eta,
        atoms,
    )
    .unwrap()
}

fn alias_model(eta: f64) -> FrozenRiskObservationModelV1 {
    let mut atoms = Vec::new();
    for state in 0..2 {
        for tag in 0..2 {
            atoms.push(RiskObservationAtomV1 {
                state,
                action: 0,
                successor: state,
                observation: tag,
                count: 1,
                net_reward: if state == tag { 0.0 } else { 2.0 },
            });
        }
        for action in 1..=2 {
            atoms.push(RiskObservationAtomV1 {
                state,
                action,
                successor: state,
                observation: 0,
                count: 1,
                net_reward: f64::from(u8::from(state == action - 1)),
            });
        }
    }
    frozen(
        RiskFilterShapeV1 {
            states: 2,
            actions: 3,
            observations: 2,
        },
        eta,
        atoms,
    )
}

#[test]
fn hidden_reward_correlation_changes_risk_belief_and_retains_root_mass() {
    let model = alias_model(std::f64::consts::LN_2);
    let prior = model.initial_state(&[1.0, 1.0]).unwrap();
    let unchanged = prior.clone();
    let mut root_moment = 0.0;
    for tag in 0..2 {
        let observed = model.observe(&prior, /*action*/ 0, tag).unwrap();
        for state in 0..2 {
            close(observed.ordinary_posterior()[state], 0.5);
            close(
                observed.risk_posterior()[state],
                if state == tag { 0.8 } else { 0.2 },
            );
        }
        close(observed.log_history_probability().exp(), 0.5);
        close(observed.log_risk_mass().exp(), 5.0 / 16.0);
        let finished = model
            .observe(&observed, tag + 1, /*observation*/ 0)
            .unwrap();
        root_moment += finished.log_risk_mass().exp();
        close(finished.log_history_probability().exp(), 0.5);
    }
    // Independently enumerate X/tag physical paths with the full reward at once.
    let expected: f64 = (0..2)
        .flat_map(|state| {
            (0..2).map(move |tag| {
                let total_reward = if state == tag { 1.0 } else { 2.0 };
                0.25 * 2.0_f64.powf(-total_reward)
            })
        })
        .sum();
    close(root_moment, expected);
    close(root_moment, 3.0 / 8.0);
    assert_eq!(prior, unchanged);
}

#[test]
fn per_state_action_counts_and_observed_reward_use_the_correct_normalizers() {
    let atoms = [(0, 0, 1), (0, 1, 1), (1, 0, 3), (1, 1, 1)]
        .into_iter()
        .map(|(state, observation, count)| RiskObservationAtomV1 {
            state,
            action: 0,
            successor: state,
            observation,
            count,
            net_reward: if observation == 0 { 0.0 } else { 2.0 },
        })
        .collect();
    let model = frozen(
        RiskFilterShapeV1 {
            states: 2,
            actions: 1,
            observations: 2,
        },
        std::f64::consts::LN_2,
        atoms,
    );
    let prior = model.initial_state(&[0.5, 0.5]).unwrap();
    let zero = model
        .observe(&prior, /*action*/ 0, /*observation*/ 0)
        .unwrap();
    close(zero.ordinary_posterior()[0], 0.4);
    close(zero.ordinary_posterior()[1], 0.6);
    close(zero.log_history_probability().exp(), 5.0 / 8.0);
    let paid = model
        .observe(&prior, /*action*/ 0, /*observation*/ 1)
        .unwrap();
    for (ordinary, risk) in paid.ordinary_posterior().iter().zip(paid.risk_posterior()) {
        close(*ordinary, *risk);
    }
    close(paid.ordinary_posterior()[0], 2.0 / 3.0);
    close(paid.log_history_probability().exp(), 3.0 / 8.0);
    close(paid.log_risk_mass().exp(), 3.0 / 32.0);
    close(
        paid.log_risk_mass() - paid.log_history_probability(),
        -2.0 * std::f64::consts::LN_2,
    );
}

#[test]
fn impossible_observation_and_lost_positive_mass_have_distinct_errors() {
    let model = alias_model(/*eta*/ 1.0);
    let prior = model.initial_state(&[0.5, 0.5]).unwrap();
    assert_eq!(
        model.observe(&prior, /*action*/ 1, /*observation*/ 1),
        Err(RiskFilterError::ImpossibleObservation)
    );
    let shape = RiskFilterShapeV1 {
        states: 2,
        actions: 1,
        observations: 1,
    };
    let atoms = (0..2)
        .map(|state| RiskObservationAtomV1 {
            state,
            action: 0,
            successor: state,
            observation: 0,
            count: 1,
            net_reward: if state == 0 { 0.0 } else { 1000.0 },
        })
        .collect();
    let extreme = frozen(shape, /*eta*/ 1.0, atoms);
    let prior = extreme.initial_state(&[0.5, 0.5]).unwrap();
    let unchanged = prior.clone();
    assert_eq!(
        extreme.observe(&prior, /*action*/ 0, /*observation*/ 0),
        Err(RiskFilterError::PositiveMassUnderflow)
    );
    assert_eq!(prior, unchanged);
}

#[test]
fn log_mass_retains_large_deterministic_reward_without_exponentiating_it() {
    let model = frozen(
        RiskFilterShapeV1 {
            states: 1,
            actions: 1,
            observations: 1,
        },
        /*eta*/ 1.0,
        vec![RiskObservationAtomV1 {
            state: 0,
            action: 0,
            successor: 0,
            observation: 0,
            count: 1,
            net_reward: 1000.0,
        }],
    );
    let first = model
        .observe(
            &model.initial_state(&[1.0]).unwrap(),
            /*action*/ 0,
            /*observation*/ 0,
        )
        .unwrap();
    let second = model
        .observe(&first, /*action*/ 0, /*observation*/ 0)
        .unwrap();
    assert_eq!(second.ordinary_posterior(), &[1.0]);
    assert_eq!(second.risk_posterior(), &[1.0]);
    close(first.log_risk_mass(), -1000.0);
    close(second.log_risk_mass(), -2000.0);
    close(second.log_history_probability(), 0.0);
}

#[test]
fn complete_observation_preserves_history_scale_and_constant_reward_identity() {
    let base = alias_model(std::f64::consts::LN_2);
    let mut rows = base.atoms.clone();
    for state in 0..2 {
        rows.push(RiskObservationAtomV1 {
            state,
            action: 3,
            successor: state,
            observation: 0,
            count: 1,
            net_reward: 0.0,
        });
    }
    let model = frozen(
        RiskFilterShapeV1 {
            actions: 4,
            ..base.shape
        },
        base.eta,
        rows,
    );
    let observed = model
        .observe(
            &model.initial_state(&[0.5, 0.5]).unwrap(),
            /*action*/ 0,
            /*observation*/ 0,
        )
        .unwrap();
    close(observed.risk_posterior()[0], 0.8);
    close(observed.log_risk_mass().exp(), 5.0 / 16.0);
    let unchanged = observed.clone();
    let noop = model
        .observe(&observed, /*action*/ 3, /*observation*/ 0)
        .unwrap();
    assert_eq!(
        (noop.log_history_probability(), noop.log_risk_mass()),
        (observed.log_history_probability(), observed.log_risk_mass()),
    );
    for (actual, expected) in noop.risk_posterior().iter().zip(observed.risk_posterior()) {
        close(*actual, *expected);
    }
    assert_eq!(observed, unchanged);

    // A physically certain label has log probability zero even when its reward
    // is not constant; the risk update must still apply the nonconstant reward.
    let unequal = model
        .observe(
            &model.initial_state(&[2.0, 1.0]).unwrap(),
            /*action*/ 0,
            /*observation*/ 0,
        )
        .unwrap();
    let rewarded = model
        .observe(&unequal, /*action*/ 1, /*observation*/ 0)
        .unwrap();
    assert_eq!(
        rewarded.log_history_probability(),
        unequal.log_history_probability()
    );
    close(rewarded.log_risk_mass().exp(), 5.0 / 24.0);
    close(rewarded.ordinary_posterior()[0], 2.0 / 3.0);
}

#[test]
fn frozen_identity_rejects_risk_or_encoding_changes_and_is_permutation_invariant() {
    let model = alias_model(/*eta*/ 1.0);
    let prior = model.initial_state(&[0.5, 0.5]).unwrap();
    assert_eq!(
        alias_model(/*eta*/ 2.0).observe(&prior, /*action*/ 0, /*observation*/ 0),
        Err(RiskFilterError::ModelMismatch)
    );
    let changed = FrozenRiskObservationModelV1::new(
        id("finite-filter-model"),
        digest("another-state-encoding-or-reward-unit"),
        model.shape,
        model.eta,
        model.atoms.clone(),
    )
    .unwrap();
    assert_eq!(
        changed.observe(&prior, /*action*/ 0, /*observation*/ 0),
        Err(RiskFilterError::ModelMismatch)
    );
    let mut permuted = model.atoms.clone();
    permuted.reverse();
    let rebuilt = frozen(model.shape, model.eta, permuted);
    assert_eq!(
        rebuilt.observe(&prior, /*action*/ 0, /*observation*/ 0),
        model.observe(&prior, /*action*/ 0, /*observation*/ 0)
    );
}

#[test]
fn invalid_support_prior_and_numeric_domains_are_rejected() {
    let model = alias_model(/*eta*/ 1.0);
    let construct = |rows| {
        FrozenRiskObservationModelV1::new(
            id("bad-model"),
            digest("contract"),
            model.shape,
            /*eta*/ 1.0,
            rows,
        )
    };
    let missing = model
        .atoms
        .iter()
        .filter(|atom| atom.state != 1 || atom.action != 2)
        .cloned()
        .collect();
    assert_eq!(
        construct(missing),
        Err(RiskFilterError::IncompleteSupport {
            state: 1,
            action: 2
        })
    );
    for reward in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut rows = model.atoms.clone();
        rows[0].net_reward = reward;
        assert_eq!(construct(rows), Err(RiskFilterError::InvalidAtom));
    }
    let mut zero_count = model.atoms.clone();
    zero_count[0].count = 0;
    assert_eq!(construct(zero_count), Err(RiskFilterError::InvalidAtom));
    for prior in [
        [0.0, 0.0],
        [-1.0, 2.0],
        [f64::NAN, 1.0],
        [f64::INFINITY, 1.0],
    ] {
        assert_eq!(
            model.initial_state(&prior),
            Err(RiskFilterError::InvalidPrior)
        );
    }
    let prior = model.initial_state(&[0.5, 0.5]).unwrap();
    assert_eq!(
        model.observe(&prior, /*action*/ 3, /*observation*/ 0),
        Err(RiskFilterError::UnknownAction)
    );
    assert_eq!(
        model.observe(&prior, /*action*/ 0, /*observation*/ 2),
        Err(RiskFilterError::UnknownObservation)
    );
    let huge = frozen(
        RiskFilterShapeV1 {
            states: 1,
            actions: 1,
            observations: 1,
        },
        f64::MAX,
        vec![RiskObservationAtomV1 {
            state: 0,
            action: 0,
            successor: 0,
            observation: 0,
            count: 1,
            net_reward: 2.0,
        }],
    );
    assert_eq!(
        huge.observe(
            &huge.initial_state(&[1.0]).unwrap(),
            /*action*/ 0,
            /*observation*/ 0
        ),
        Err(RiskFilterError::NumericalFailure("absolute risk exponent"))
    );
}
