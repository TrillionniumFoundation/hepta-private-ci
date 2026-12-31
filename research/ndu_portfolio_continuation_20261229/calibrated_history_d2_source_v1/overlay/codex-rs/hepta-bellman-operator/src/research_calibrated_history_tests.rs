use super::*;
use codex_hepta_types::StableId;
#[path = "research_calibrated_history_test_fixtures.rs"]
mod fixtures;
use fixtures::*;
use ResearchOccupancyRadiusV1::Known as K;
use ResearchOccupancyRadiusV1::Unknown as U;

#[test]
fn exact_linear_values_select_one_complete_visible_policy() {
    let (task, calibration) = fixture(&[&[&[5_000_000_000, 2_500_000_000]]], &[&[1]]);
    let plan = solve(&task, &calibration);
    assert_eq!((plan.policies.len(), selected(&plan).second_actions[0]), (2, [1, 0, 0, 0]));
    contains(plan.policies[0].model_value_interval_f64, -0.125);
    contains(plan.policies[1].model_value_interval_f64, -0.0625);
    assert_eq!(
        (plan.work.mathematical_backups_completed, plan.work.point_calls_completed,
         plan.work.enclosure_calls_completed, plan.work.scope_calls_completed,
         plan.work.occupancy_calls_completed),
        (4, 8, 8, 2, 2),
    );
    assert_eq!(
        (plan.authority, plan.physical_calibration_verified, plan.full_host_cost),
        (AuthorityPosture::DENY_ALL, None, None),
    );
}

#[test]
fn root_bound_beats_the_local_scalar_lcb_counterexample() {
    let (task, mut calibration) = fixture(&[&[&[2_000_000_000, 2_400_000_000]]], &[&[1]]);
    calibration.actions[0].second_radii[0][0][0] = K(1);
    let plan = solve(&task, &calibration);
    // Local -1/10-(7/2)/256 exceeds -3/25, but the complete root order reverses.
    assert_eq!(selected(&plan).second_actions[0][0], 1);
    assert_eq!(
        (plan.policies[0].uncapped_occupancy_error_ratio,
         plan.policies[1].uncapped_occupancy_error_ratio),
        ([16, 4096], [0, 4096]),
    );
    assert!(plan.policies[1].conditional_value_interval_f64[0]
        > plan.policies[0].conditional_value_interval_f64[0]);
}

#[test]
fn global_upper_retains_the_policy_discarded_by_a_lower_frontier() {
    let (task, mut calibration) = fixture(
        &[&[&[9_960_937_500]], &[&[10_000_000_000]]], &[&[1], &[1]],
    );
    calibration.actions[1].first_radii[0] = K(8);
    let plan = solve(&task, &calibration);
    assert_eq!((plan.policies.len(), selected(&plan).first_action), (2, 0));
    contains(plan.policies[0].model_value_interval_f64, -255.0 / 1024.0);
    contains(plan.policies[1].model_value_interval_f64, -0.25);
    assert_eq!(plan.global_upper_bound_f64, plan.policies[1].conditional_value_interval_f64[1]);
    // The theorem's true alternative -31/128 is covered; the real gap 7/1024 is not lost.
    assert!(plan.global_upper_bound_f64 >= -31.0 / 128.0);
    assert!(plan.regret_upper_bound_f64 >= 7.0 / 1024.0);
}

#[test]
fn zero_mass_histories_remain_complete_and_unknown_is_not_relabelled() {
    let (task, mut calibration) = fixture(
        &[&[&[5_000_000_000, 2_500_000_000], &[10_000_000_000, 0]]], &[&[1, 0]],
    );
    calibration.actions[0].second_radii[1][0][0] = U;
    calibration.actions[0].second_radii[1][1][0] = U;
    let unknown = solve(&task, &calibration);
    assert_eq!(
        unknown.policies.iter().map(|p| p.second_actions[0]).collect::<Vec<_>>(),
        vec![[0, 0, 0, 0], [0, 1, 0, 0], [1, 0, 0, 0], [1, 1, 0, 0]],
    );
    for policy in &unknown.policies {
        assert_eq!(policy.path_radius.ratio(), [0, 4096]);
        assert_ne!(policy.path_radius.unknown_mask(), 0);
        assert_eq!(&policy.second_actions[1..], &[[0; 4]; 3]);
    }
    calibration.actions[0].second_radii[1][0][0] = K(256);
    calibration.actions[0].second_radii[1][1][0] = K(256);
    let known = solve(&task, &calibration);
    assert_ne!(unknown.calibration_input_identity, known.calibration_input_identity);
    assert_eq!(
        unknown.policies.iter().map(|p| p.path_radius.ratio()).collect::<Vec<_>>(),
        known.policies.iter().map(|p| p.path_radius.ratio()).collect::<Vec<_>>(),
    );
    assert!(known.policies.iter().all(|p| p.path_radius.unknown_mask() == 0));
}

#[test]
fn initial_law_error_is_charged_once_not_again_as_occupancy_error() {
    let (task, mut calibration) = fixture(&[&[&[5_000_000_000]]], &[&[1]]);
    calibration.initial_radius = K(32);
    let plan = solve(&task, &calibration);
    let row = selected(&plan);
    assert_eq!(
        (row.path_radius.unclipped_numerator(), row.path_radius.ratio(),
         row.uncapped_occupancy_error_ratio),
        (512, [512, 4096], [0, 4096]),
    );
    assert!(row.total_error_upper_f64 >= 7.0 / 16.0);
    assert!(row.total_error_upper_f64 < 0.5);
}

#[test]
fn uncapped_errors_and_unknown_extra_error_remain_explicit() {
    let (task, mut calibration) = fixture(&[&[&[5_000_000_000]]], &[&[1]]);
    calibration.initial_radius = U;
    calibration.actions[0].first_radii[0] = U;
    calibration.actions[0].second_radii[0][0][0] = U;
    let raw = solve(&task, &calibration);
    let row = selected(&raw);
    assert_eq!(
        (row.path_radius.unclipped_numerator(), row.path_radius.ratio(),
         row.uncapped_occupancy_error_ratio, row.conditional_value_interval_f64),
        (12288, [4096, 4096], [8192, 4096], [-1.0, 0.0]),
    );
    let (task, mut calibration) = fixture(&[&[&[5_000_000_000]]], &[&[1]]);
    calibration.extra_error = ResearchHistoryExtraErrorV1::Unknown;
    let extra = solve(&task, &calibration);
    assert_eq!(
        (extra.common_extra_error, selected(&extra).conditional_value_interval_f64),
        (ResearchHistoryExtraErrorV1::Unknown, [-1.0, 0.0]),
    );
    assert_eq!(selected(&extra).path_radius.ratio(), [0, 4096]);
}

#[test]
fn exact_loss_domain_checks_reject_even_an_unreachable_history() {
    let (mut task, calibration) = fixture(&[&[&[0], &[0]]], &[&[1, 0]]);
    task.parameters.bound = 0.5;
    task.actions[0].observations[1].actions[0].outcomes[0].terminal_loss_ticks = 5_000_000_001;
    let failure = solve_research_calibrated_history_controlled_v1(
        &task, &calibration, &control(),
    ).unwrap_err();
    assert_eq!(
        (failure.error, failure.work.point_calls_started, failure.work.occupancy_calls_started),
        (E::InvalidInput("history exact rational loss outside bound"), 0, 0),
    );
    let (mut task, calibration) = fixture(&[&[&[0]]], &[&[1]]);
    task.actions[0].loss_rate_ticks = 1;
    let failure = solve_research_calibrated_history_controlled_v1(
        &task, &calibration, &control(),
    ).unwrap_err();
    assert_eq!(failure.error, E::InvalidInput("history exact rational loss outside bound"));
}

#[test]
fn visible_projection_and_radius_padding_cannot_change_the_common_law() {
    let (task, mut calibration) = fixture(&[&[&[0], &[0]]], &[&[1, 0]]);
    calibration.actions[0].joint[0][0][0] = 3;
    calibration.actions[0].joint[0][0][1] = 1;
    let mismatch = solve_research_calibrated_history_controlled_v1(
        &task, &calibration, &control(),
    ).unwrap_err();
    assert_eq!(mismatch.error, E::Occupancy(crate::ResearchOccupancyErrorV1::VisibleLawMismatch));
    assert_eq!(mismatch.work.point_calls_started, 0);
    let (task, mut calibration) = fixture(&[&[&[0]]], &[&[1]]);
    calibration.actions[0].second_radii[3][3][3] = U;
    let padding = solve_research_calibrated_history_controlled_v1(
        &task, &calibration, &control(),
    ).unwrap_err();
    assert_eq!(padding.error, E::InvalidInput("history radius padding"));
}

#[test]
fn the_shared_operation_budget_reserves_before_each_public_subcall() {
    let (task, calibration) = fixture(&[&[&[0]], &[&[0]]], &[&[1], &[1]]);
    let short = WorkControlV1::new(/*max_duration_millis*/ 30_000, /*max_operations*/ 700).unwrap().0;
    let failure = solve_research_calibrated_history_controlled_v1(
        &task, &calibration, &short,
    ).unwrap_err();
    assert_eq!(
        (failure.error, failure.work.scope_calls_started, failure.work.scope_calls_completed,
         failure.work.mathematical_backups_started, failure.work.occupancy_calls_started),
        (E::WorkControl(WorkControlError::OperationBudgetExceeded), 1, 1, 0, 0),
    );
    assert!(failure.work.budgeted_operations <= 700);
}

#[test]
fn cancellation_returns_no_partial_policy_table() {
    let (task, calibration) = fixture(&[&[&[0]]], &[&[1]]);
    let (control, cancellation) = WorkControlV1::new(
        /*max_duration_millis*/ 30_000, /*max_operations*/ 2_100_000,
    ).unwrap();
    cancellation.cancel();
    let failure = solve_research_calibrated_history_controlled_v1(
        &task, &calibration, &control,
    ).unwrap_err();
    assert_eq!(
        (failure.error, failure.work),
        (E::WorkControl(WorkControlError::Cancelled), ResearchHistoryEnumerationWorkV1::default()),
    );
}

#[test]
fn all_1024_behaviors_keep_1088_mathematical_backups_separate_from_endpoints() {
    let row: &[&[u64]] = &[
        &[5_000_000_000; 4], &[5_000_000_000; 4],
        &[5_000_000_000; 4], &[5_000_000_000; 4],
    ];
    let (task, calibration) = fixture(
        &[row, row, row, row], &[&[1, 1, 1, 1], &[1, 1, 1, 1], &[1, 1, 1, 1], &[1, 1, 1, 1]],
    );
    let plan = solve(&task, &calibration);
    assert_eq!(
        (plan.policies.len(), plan.work.mathematical_backups_completed,
         plan.work.point_calls_completed, plan.work.enclosure_calls_completed,
         plan.work.scope_calls_completed, plan.work.occupancy_calls_completed),
        (1024, 1088, 2176, 2176, 1024, 1024),
    );
    assert_eq!(plan.selected_ordinal, 0);
    assert!(plan.work.budgeted_operations <= 2_100_000);
    for (ordinal, policy) in plan.policies.iter().enumerate() {
        assert_eq!(policy.ordinal, ordinal);
        contains(policy.model_value_interval_f64, -0.125);
        assert_eq!(policy.path_radius.ratio(), [0, 4096]);
    }
}

#[test]
fn conditional_risk_changes_the_order_from_terminal_mean() {
    let (mut task, calibration) = fixture(
        &[&[&[10_000_000_000]], &[&[6_000_000_000]]], &[&[1], &[1]],
    );
    task.parameters.beta = 1.0;
    let mut zero = task.actions[0].observations[0].actions[0].outcomes[0].clone();
    zero.observation_id = StableId::new("zero").unwrap();
    zero.terminal_loss_ticks = 0;
    task.actions[0].observations[0].actions[0].outcomes.push(zero);
    let plan = solve(&task, &calibration);
    // Risky root=1/8-sqrt(5)/8 < -0.152; deterministic root=-3/20 > -0.152.
    assert_eq!(selected(&plan).first_action, 1);
    assert!(plan.policies[0].model_value_interval_f64[1] < -0.152);
    assert!(plan.policies[1].model_value_interval_f64[0] > -0.152);
}
