use super::*;
use crate::MomentNduActionV1;
use crate::MomentNduError;
use crate::MomentNduParametersV1;
use crate::MomentNduTransitionV1;
use crate::WorkControlError;

fn model() -> FrozenMomentNduModelV1 {
    let p = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
        delta: 1.0,
        rho: 1.0,
        lambda: 0.0,
        beta: 0.0,
        bound: 1.0,
        reward_bound: 0.25,
    })
    .unwrap_or_else(|error| panic!("{error:?}"));
    let action = |reward, next_state| MomentNduActionV1 {
        reward,
        transitions: vec![MomentNduTransitionV1 {
            count: 1,
            next_state,
        }],
    };
    FrozenMomentNduModelV1::new(
        p,
        vec![
            vec![
                action(/*reward*/ -0.25, /*next_state*/ 0),
                action(/*reward*/ -0.03125, /*next_state*/ 1),
            ],
            vec![action(/*reward*/ -0.0625, /*next_state*/ 1)],
        ],
    )
    .unwrap_or_else(|error| panic!("{error:?}"))
}
fn options() -> StationaryPolicyIntervalOptionsV1 {
    StationaryPolicyIntervalOptionsV1 {
        maximum_sweeps: 512,
        target_width: 1e-10,
        minimum_advantage: 1e-12,
    }
}
fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"))
    .0
}

#[test]
fn exact_dyadic_baseline_is_enclosed_and_strictly_improved() {
    let x =
        improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], options(), &control())
            .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        x.status,
        StationaryPolicyIntervalStatusV1::TargetWidthReached
    );
    assert_eq!(x.proposed_action_indices, vec![1, 0]);
    for (i, value) in x.baseline_value_intervals_f64.iter().zip([-0.25, -0.0625]) {
        assert!(i[0] <= value && value <= i[1]);
    }
    assert!(x.selected_gain_lower_f64[0] > 0.20312499);
    assert!(x.selected_gain_lower_f64[0] <= 0.203125);
    assert_eq!(x.advantage_intervals_f64[0][0], [0.0, 0.0]);
    assert!(x.width_upper_history_f64.windows(2).all(|w| w[1] <= w[0]));
    assert_eq!(
        x.width_upper_history_f64.len(),
        x.backup_width_upper_history_f64.len() + 1
    );
    assert_eq!(x.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn strict_margin_retains_the_baseline_at_equality() {
    let mut o = options();
    o.minimum_advantage = 0.203125;
    let x = improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &control())
        .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(x.proposed_action_indices, vec![0, 0]);
    assert_eq!(x.selected_gain_lower_f64, vec![0.0, 0.0]);
}

#[test]
fn sweep_limit_returns_valid_brackets_without_a_precision_claim() {
    let mut o = options();
    o.maximum_sweeps = 1;
    o.target_width = 0.0;
    let x = improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &control())
        .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        x.status,
        StationaryPolicyIntervalStatusV1::SweepLimitReached
    );
    assert_eq!(x.width_upper_history_f64.len(), 2);
    for (i, value) in x.baseline_value_intervals_f64.iter().zip([-0.25, -0.0625]) {
        assert!(i[0] <= value && value <= i[1]);
    }
}

#[test]
fn zero_target_stops_at_floating_endpoint_stagnation() {
    let mut o = options();
    o.target_width = 0.0;
    let x = improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &control())
        .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        x.status,
        StationaryPolicyIntervalStatusV1::EndpointStagnation
    );
    assert!(
        x.width_upper_history_f64
            .last()
            .is_some_and(|value| *value > 0.0)
    );
    assert!(x.backup_width_upper_history_f64.len() < 512);
}

#[test]
fn one_counter_covers_repeated_endpoint_and_candidate_backups() {
    let mut o = options();
    o.maximum_sweeps = 1;
    o.target_width = 0.0;
    let first = improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &control())
        .unwrap_or_else(|error| panic!("{error:?}"));
    let (limited, _) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000,
        first.completed_operations + 1,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    o.maximum_sweeps = 2;
    assert_eq!(
        improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &limited),
        Err(StationaryNduError::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded
        )))
    );
    let (cancelled, token) = WorkControlV1::new(
        /*max_duration_millis*/ 2_000, /*max_operations*/ 2_000_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    token.cancel();
    assert_eq!(
        improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &cancelled),
        Err(StationaryNduError::Backup(MomentNduError::WorkControl(
            WorkControlError::Cancelled
        )))
    );
}

#[test]
fn invalid_policy_and_options_return_no_candidate() {
    for b in [vec![0], vec![2, 0], vec![0, 1]] {
        assert_eq!(
            improve_stationary_policy_interval_controlled_v1(&model(), &b, options(), &control()),
            Err(StationaryNduError::InvalidOptions)
        );
    }
    for (sweeps, width, margin) in [
        (0, 0.0, 0.0),
        (4097, 0.0, 0.0),
        (1, f64::NAN, 0.0),
        (1, -1.0, 0.0),
        (1, 0.0, -1.0),
        (1, 0.0, 1.1),
    ] {
        let o = StationaryPolicyIntervalOptionsV1 {
            maximum_sweeps: sweeps,
            target_width: width,
            minimum_advantage: margin,
        };
        assert_eq!(
            improve_stationary_policy_interval_controlled_v1(&model(), &[0, 0], o, &control()),
            Err(StationaryNduError::InvalidOptions)
        );
    }
}
