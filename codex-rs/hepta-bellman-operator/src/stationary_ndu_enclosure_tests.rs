use super::*;
use crate::MomentNduActionV1;
use crate::MomentNduError;
use crate::MomentNduParametersV1;
use crate::MomentNduTransitionV1;
use crate::WorkControlError;

fn model() -> FrozenMomentNduModelV1 {
    let profile = MomentNduProfileV1::new_monotone_range_v2(MomentNduParametersV1 {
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
        profile,
        vec![
            vec![action(-0.2, 0), action(-0.02, 1)],
            vec![action(-0.04, 1)],
        ],
    )
    .unwrap_or_else(|error| panic!("{error:?}"))
}

fn control() -> WorkControlV1 {
    WorkControlV1::new(
        /*max_duration_millis*/ 1_000, /*max_operations*/ 100_000,
    )
    .unwrap_or_else(|error| panic!("{error:?}"))
    .0
}

#[test]
fn closed_form_optimum_has_small_complete_error_bound() {
    let result =
        enclose_stationary_moment_ndu_controlled_v1(&model(), &[-0.03, -0.04], &[1, 0], &control())
            .unwrap_or_else(|error| panic!("{error:?}"));
    assert!(result.value_error_upper_f64 < 1e-11);
    assert!(result.policy_loss_upper_f64 < 1e-11);
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        result.action_enclosures.iter().map(Vec::len).sum::<usize>(),
        3
    );
    for (interval, expected) in result
        .optimal_value_intervals_f64
        .iter()
        .zip([-0.03, -0.04])
    {
        assert!(interval[0] <= expected && expected <= interval[1]);
    }
}

#[test]
fn wrong_policy_gap_is_retained_even_at_an_optimal_value_anchor() {
    let result =
        enclose_stationary_moment_ndu_controlled_v1(&model(), &[-0.03, -0.04], &[0, 0], &control())
            .unwrap_or_else(|error| panic!("{error:?}"));
    assert!(result.value_error_upper_f64 < 1e-11);
    // The wrong policy has V0=-.2; the optimal V0=-.03, a loss of .17.
    assert!(result.policy_loss_upper_f64 >= 0.17);
    assert!(result.policy_loss_upper_f64 < 0.17000000001);
    assert!(result.greedy_gap_upper_f64 >= 0.085);
}

#[test]
fn zero_anchor_bounds_its_nonzero_value_error() {
    let result =
        enclose_stationary_moment_ndu_controlled_v1(&model(), &[0.0, 0.0], &[1, 0], &control())
            .unwrap_or_else(|error| panic!("{error:?}"));
    assert!(result.value_error_upper_f64 >= 0.04);
    assert!(result.value_error_upper_f64 < 0.04000000001);
    assert!(result.bellman_residual_upper_f64 >= 0.02);
}

#[test]
fn invalid_anchor_or_policy_never_enters_backup_loop() {
    for (values, policy) in [
        (vec![-0.03], vec![1]),
        (vec![-0.03, -0.04], vec![2, 0]),
        (vec![f64::NAN, -0.04], vec![1, 0]),
        (vec![-1.01, 0.0], vec![1, 0]),
    ] {
        assert_eq!(
            enclose_stationary_moment_ndu_controlled_v1(&model(), &values, &policy, &control(),),
            Err(StationaryNduError::InvalidOptions)
        );
    }
}

#[test]
fn shared_counter_covers_all_point_and_interval_backups() {
    let full = model();
    let single =
        FrozenMomentNduModelV1::new(full.profile.clone(), vec![vec![full.states[0][0].clone()]])
            .unwrap_or_else(|error| panic!("{error:?}"));
    let one = enclose_stationary_moment_ndu_controlled_v1(&single, &[-0.03], &[0], &control())
        .unwrap_or_else(|error| panic!("{error:?}"));
    let (limited, _) = WorkControlV1::new(
        /*max_duration_millis*/ 1_000,
        one.completed_operations + 5,
    )
    .unwrap_or_else(|error| panic!("{error:?}"));
    assert_eq!(
        enclose_stationary_moment_ndu_controlled_v1(&full, &[-0.03, -0.04], &[1, 0], &limited,),
        Err(StationaryNduError::Backup(MomentNduError::WorkControl(
            WorkControlError::OperationBudgetExceeded,
        )))
    );
}
