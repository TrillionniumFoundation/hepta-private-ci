use super::*;
use crate::MomentNduParametersV1;
use crate::WorkControlError;

fn profile() -> MomentNduProfileV1 {
    MomentNduProfileV1::new(MomentNduParametersV1 {
        delta: 0.5,
        rho: 0.5,
        lambda: 0.0,
        beta: 0.0,
        bound: 2.0,
        reward_bound: 0.2,
    })
    .unwrap_or_else(|error| panic!("{error:?}"))
}

fn action(reward: f64, next_state: usize) -> MomentNduActionV1 {
    MomentNduActionV1 {
        reward,
        transitions: vec![MomentNduTransitionV1 {
            count: 1,
            next_state,
        }],
    }
}

fn model() -> FrozenMomentNduModelV1 {
    FrozenMomentNduModelV1::new(
        profile(),
        vec![
            vec![
                action(/*reward*/ -0.1, /*next_state*/ 0),
                action(/*reward*/ -0.04, /*next_state*/ 1),
            ],
            vec![
                action(/*reward*/ -0.02, /*next_state*/ 1),
                action(/*reward*/ -0.09, /*next_state*/ 0),
            ],
        ],
    )
    .unwrap_or_else(|error| panic!("{error:?}"))
}

#[test]
fn coupled_stationary_solution_matches_closed_form_selected_policy() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 100_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let result = solve_stationary_moment_ndu_controlled_v1(
        &model(),
        StationaryNduOptionsV1 {
            maximum_sweeps: 1_000,
            bellman_tolerance: 1e-12,
        },
        &control,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    // Policy [1,0] gives rho*V1=-.02 and (1+delta*rho)*V0=V1-delta*.04.
    assert_eq!(result.greedy_action_indices, vec![1, 0]);
    assert_eq!(result.status, StationaryNduStatusV1::ObservedToleranceMet);
    for (value, expected) in result.values_f64.iter().zip([-0.048, -0.04]) {
        assert!((value - expected).abs() < 1e-11);
    }
    assert!(
        result
            .residual_history_f64
            .last()
            .unwrap_or_else(|| panic!("missing residual history"))
            <= &1e-12
    );
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(result.numerical_error_bound, None);
}

#[test]
fn sweep_limit_preserves_residual_of_the_returned_iterate() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 1_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let result = solve_stationary_moment_ndu_controlled_v1(
        &model(),
        StationaryNduOptionsV1 {
            maximum_sweeps: 1,
            bellman_tolerance: 1e-12,
        },
        &control,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(result.values_f64, vec![0.0, 0.0]);
    assert_eq!(result.status, StationaryNduStatusV1::SweepLimitReached);
    assert_eq!(result.greedy_action_indices, vec![1, 0]);
    let direct = result
        .bellman_values_f64
        .iter()
        .map(|value| value.abs())
        .fold(0.0_f64, f64::max);
    assert_eq!(result.residual_history_f64, vec![direct]);
    assert!((direct - 0.016).abs() < 2e-15);
}

#[test]
fn shared_budget_cannot_be_reset_between_actions_or_sweeps() {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 150,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let result = solve_stationary_moment_ndu_controlled_v1(
        &model(),
        StationaryNduOptionsV1 {
            maximum_sweeps: 1_000,
            bellman_tolerance: 1e-12,
        },
        &control,
    );
    assert_eq!(
        result,
        Err(StationaryNduError::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded,
        )))
    );
}

#[test]
fn exact_tie_keeps_first_legal_action() {
    let same = action(/*reward*/ -0.02, /*next_state*/ 0);
    let tied = FrozenMomentNduModelV1::new(profile(), vec![vec![same.clone(), same]])
        .unwrap_or_else(|error| panic!("{error:?}"));
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 100_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    let result = solve_stationary_moment_ndu_controlled_v1(
        &tied,
        StationaryNduOptionsV1 {
            maximum_sweeps: 1_000,
            bellman_tolerance: 1e-12,
        },
        &control,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(result.greedy_action_indices, vec![0]);
}

#[test]
fn invalid_transition_and_empty_action_sets_are_not_admitted() {
    let wrong = vec![vec![action(/*reward*/ -0.02, /*next_state*/ 1)]];
    assert_eq!(
        FrozenMomentNduModelV1::new(profile(), wrong),
        Err(StationaryNduError::InvalidModel)
    );
    assert_eq!(
        FrozenMomentNduModelV1::new(profile(), vec![vec![]]),
        Err(StationaryNduError::InvalidModel)
    );
    let reward = vec![vec![action(/*reward*/ -0.21, /*next_state*/ 0)]];
    assert_eq!(
        FrozenMomentNduModelV1::new(profile(), reward),
        Err(StationaryNduError::InvalidModel)
    );
}

#[test]
fn equal_mean_actions_change_order_when_complete_variance_is_penalized() {
    for beta in [0.0, 0.25] {
        let mut p = profile().parameters;
        p.beta = beta;
        let profile = MomentNduProfileV1::new(p).unwrap_or_else(|error| panic!("{error:?}"));
        let risky = MomentNduActionV1 {
            reward: 0.0,
            transitions: vec![
                MomentNduTransitionV1 {
                    count: 1,
                    next_state: 1,
                },
                MomentNduTransitionV1 {
                    count: 1,
                    next_state: 3,
                },
            ],
        };
        let states = vec![
            vec![risky, action(/*reward*/ 0.0, /*next_state*/ 2)],
            vec![action(/*reward*/ 0.0, /*next_state*/ 1)],
            vec![action(/*reward*/ -0.1, /*next_state*/ 2)],
            vec![action(/*reward*/ -0.2, /*next_state*/ 3)],
        ];
        let model = FrozenMomentNduModelV1::new(profile, states)
            .unwrap_or_else(|error| panic!("{error:?}"));
        let (control, _) = WorkControlV1::new(
            /*max_duration_millis*/ 1_000, /*max_operations*/ 500_000,
        )
        .unwrap_or_else(|error| panic!("{error:?}"));
        let result = solve_stationary_moment_ndu_controlled_v1(
            &model,
            StationaryNduOptionsV1 {
                maximum_sweeps: 1_000,
                bellman_tolerance: 1e-12,
            },
            &control,
        )
        .unwrap_or_else(|error| panic!("{error:?}"));
        // Fixed states have values0,-.2,-.4. Both choices have mean-.2;
        // only the first has variance .04. With beta0 their F64 backups tie.
        assert_eq!(result.greedy_action_indices[0], usize::from(beta > 0.0));
        for (value, expected) in result.values_f64.iter().zip([-0.16, 0.0, -0.2, -0.4]) {
            assert!((value - expected).abs() < 1e-11);
        }
        assert_eq!(result.status, StationaryNduStatusV1::ObservedToleranceMet);
    }
}
