use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use crate::ResearchHistoryExtraErrorV1;
use crate::ResearchOccupancyBindingsV1;
use crate::ResearchOccupancyRadiusV1;
use crate::WorkControlError;
use crate::WorkControlV1;
use super::ResearchTerminalKernelErrorV1 as E;
use super::solve_research_terminal_kernel_history_controlled_v1;
use fixtures::fixture;
use fixtures::solve;

#[test]
fn actual_controller_result_and_full_identity_are_bound() {
    let (task, calibration, second) = fixture();
    let result = solve(&task, &calibration, &second).unwrap();
    let proof = result.compatibility();
    assert_eq!((proof.task_identity(), proof.calibration_input_identity()),
        (result.plan().task_identity, result.plan().calibration_input_identity));
    assert_eq!((proof.units(), proof.checked_rows(), proof.history_masses()[0][0],
        proof.terminal_joint_masses()[0][0][0][0]), ([16, 2], [1, 0, 1], 16, 32));
    assert_ne!(proof.input_identity(), Digest32::ZERO);
    assert_eq!((result.plan().authority, result.plan().physical_calibration_verified,
        result.plan().full_host_cost), (AuthorityPosture::DENY_ALL, None, None));
    let work = result.work();
    assert_eq!((work.scope_calls(), work.controller_calls()), ([1, 1], [1, 1]));
    assert_eq!(work.budgeted_operations(), work.local_operations()
        + work.scope_reserved_operations() + work.controller_reserved_operations());
    assert_eq!(work.controller_reported_operations(), result.plan().work.budgeted_operations);
    assert!(work.controller_reported_operations() <= work.controller_reserved_operations());
}

#[test]
fn non_dyadic_conditional_count_law_is_exact() {
    let (mut task, mut calibration, mut second) = fixture();
    calibration.latent_states = 2;
    calibration.initial = [1, 3, 0, 0];
    calibration.actions[0].joint = [[[0; 4]; 4]; 4];
    calibration.actions[0].joint[0][0][0] = 1;
    calibration.actions[0].joint[0][1][0] = 2;
    calibration.actions[0].joint[0][0][1] = 1;
    calibration.actions[0].joint[1][0][1] = 4;
    let mut other = task.actions[0].observations[0].clone();
    other.observation_id = StableId::new("other").unwrap();
    task.actions[0].observations.push(other);
    for (y, counts) in [[1, 2], [1, 0]].into_iter().enumerate() {
        let history = &mut task.actions[0].observations[y];
        history.count = [3, 13][y];
        let mut terminal = history.actions[0].outcomes[0].clone();
        terminal.observation_id = StableId::new("terminal-1").unwrap();
        terminal.terminal_loss_ticks = 0;
        history.actions[0].outcomes.push(terminal);
        second.rows[0][y][0] = second.rows[0][0][0].clone();
        for (z, count) in counts.into_iter().enumerate() {
            history.actions[0].outcomes[z].count = count;
            second.rows[0][y][0].labels[z] = Some(history.actions[0].outcomes[z].clone());
        }
        second.rows[0][y][0].joint[0][0][0] = 2;
        second.rows[0][y][0].joint[1][0][1] = 2;
    }
    let result = solve(&task, &calibration, &second).unwrap();
    let proof = result.compatibility();
    assert_eq!((proof.history_masses()[0], proof.terminal_joint_masses()[0][0][0],
        proof.terminal_joint_masses()[0][1][0], proof.checked_rows()),
        ([3, 13, 0, 0], [2, 4, 0, 0], [26, 0, 0, 0], [2, 0, 4]));
}

#[test]
fn normalized_incompatible_terminal_law_is_rejected_before_controller() {
    let (mut task, calibration, mut second) = fixture();
    let mut terminal = task.actions[0].observations[0].actions[0].outcomes[0].clone();
    terminal.observation_id = StableId::new("terminal-1").unwrap();
    task.actions[0].observations[0].actions[0].outcomes.push(terminal.clone());
    second.rows[0][0][0].labels[1] = Some(terminal);
    let failure = solve(&task, &calibration, &second).unwrap_err();
    assert_eq!(failure.error(), &E::TerminalLawMismatch([0, 0, 0, 0]));
    assert_eq!(failure.work().controller_calls(), [0, 0]);
}

#[test]
fn zero_mass_is_not_a_posterior_but_still_validates_rows() {
    let (mut task, mut calibration, mut second) = fixture();
    let mut unseen = task.actions[0].observations[0].clone();
    unseen.observation_id = StableId::new("unseen").unwrap();
    unseen.count = 0;
    task.actions[0].observations.push(unseen);
    second.rows[0][1][0] = second.rows[0][0][0].clone();
    calibration.actions[0].second_radii[1][0][0] = ResearchOccupancyRadiusV1::Unknown;
    let result = solve(&task, &calibration, &second).unwrap();
    assert_eq!((result.compatibility().checked_rows(), result.compatibility().history_masses()[0]),
        ([1, 1, 1], [16, 0, 0, 0]));
    assert_eq!((result.plan().policies[0].path_radius.ratio(),
        result.plan().policies[0].path_radius.unknown_mask()), ([0, 4096], 1 << 6));
    second.rows[0][1][0].joint[0][0][0] = 3;
    let failure = solve(&task, &calibration, &second).unwrap_err();
    assert_eq!(failure.error(), &E::InvalidInput("second-kernel normalization"));
    assert_eq!(failure.work().controller_calls(), [0, 0]);
}

#[test]
fn full_label_contract_is_compared() {
    for changed in 0..4 {
        let (task, calibration, mut second) = fixture();
        let label = second.rows[0][0][0].labels[0].as_mut().unwrap();
        match changed {
            0 => label.count += 1,
            1 => label.terminal_loss_ticks += 1,
            2 => label.observation_id = StableId::new("different").unwrap(),
            3 => label.output_contract_digest = Digest32::of_bytes(b"different"),
            _ => unreachable!(),
        }
        let failure = solve(&task, &calibration, &second).unwrap_err();
        assert_eq!(failure.error(), &E::LabelMismatch([0, 0, 0, 0]));
        assert_eq!(failure.work().controller_calls(), [0, 0]);
    }
}

#[test]
fn padding_and_unreached_latent_rows_cannot_hide_bad_mass() {
    let (task, calibration, mut second) = fixture();
    second.rows[0][0][1].joint[0][0][0] = 1;
    assert_eq!(solve(&task, &calibration, &second).unwrap_err().error(),
        &E::InvalidInput("second-kernel padding"));
    let (task, mut calibration, second) = fixture();
    calibration.latent_states = 2;
    calibration.actions[0].joint[1][1][0] = 4;
    assert_eq!(solve(&task, &calibration, &second).unwrap_err().error(),
        &E::InvalidInput("second-kernel normalization"));
}

#[test]
fn invalid_dimensions_and_first_law_are_rejected() {
    for changed in 0..6 {
        let (task, mut calibration, mut second) = fixture();
        match changed {
            0 => second.probability_bits = 21,
            1 => second.next_latent_states = 0,
            2 => calibration.probability_bits = 0,
            3 => calibration.latent_states = 0,
            4 => calibration.actions[0].joint[0][0][0] = 5,
            5 => calibration.initial[0] = 5,
            _ => unreachable!(),
        }
        let failure = solve(&task, &calibration, &second).unwrap_err();
        assert_eq!(failure.work().controller_calls(), [0, 0]);
        assert!(matches!(failure.error(), E::InvalidInput(_) | E::Occupancy(_)));
    }
}

#[test]
fn a_different_declared_clock_is_rejected() {
    let (task, calibration, mut second) = fixture();
    let digest = task.objective_digest;
    second.bindings = ResearchOccupancyBindingsV1::new(
        [digest; 2], digest, [digest; 2], digest, (digest, 0),
        [digest, Digest32::of_bytes(b"different-clock")], [0; 2],
    );
    let failure = solve(&task, &calibration, &second).unwrap_err();
    assert_eq!((failure.error(), failure.work().scope_calls(), failure.work().controller_calls()),
        (&E::BindingMismatch, [0, 0], [0, 0]));
}

#[test]
fn raw_hidden_joint_is_retained_when_visible_law_agrees() {
    let (task, calibration, mut second) = fixture();
    second.next_latent_states = 2;
    let first = solve(&task, &calibration, &second).unwrap();
    second.rows[0][0][0].joint[0][0][0] = 0;
    second.rows[0][0][0].joint[0][1][0] = 2;
    let other = solve(&task, &calibration, &second).unwrap();
    assert_eq!(first.plan().policies, other.plan().policies);
    assert_eq!(first.compatibility().calibration_input_identity(),
        other.compatibility().calibration_input_identity());
    assert_eq!(first.compatibility().terminal_joint_masses(), other.compatibility().terminal_joint_masses());
    assert_ne!(first.compatibility().raw_second_kernel_identity(),
        other.compatibility().raw_second_kernel_identity());
    assert_ne!(first.compatibility().input_identity(), other.compatibility().input_identity());
}

#[test]
fn maximum_width_products_use_u128() {
    let (mut task, mut calibration, mut second) = fixture();
    calibration.probability_bits = 20;
    calibration.initial = [1 << 20, 0, 0, 0];
    calibration.actions[0].joint[0][0][0] = 1 << 20;
    second.probability_bits = 20;
    second.rows[0][0][0].joint[0][0][0] = 1 << 20;
    task.actions[0].observations[0].actions[0].outcomes[0].count = 1_000_000_000;
    second.rows[0][0][0].labels[0] = Some(task.actions[0].observations[0].actions[0].outcomes[0].clone());
    let result = solve(&task, &calibration, &second).unwrap();
    assert_eq!((result.compatibility().history_masses()[0][0],
        result.compatibility().terminal_joint_masses()[0][0][0][0],
        result.compatibility().largest_cross_product()),
        (1 << 40, 1 << 60, (1_u128 << 60) * 1_000_000_000));
    assert!(result.compatibility().largest_cross_product() > u128::from(u64::MAX));
}

#[test]
fn deterministic_q2_zero_is_admitted() {
    let (task, calibration, mut second) = fixture();
    second.probability_bits = 0;
    second.rows[0][0][0].joint[0][0][0] = 1;
    let result = solve(&task, &calibration, &second).unwrap();
    assert_eq!((result.compatibility().units(),
        result.compatibility().terminal_joint_masses()[0][0][0][0]), ([16, 1], 16));
}

#[test]
fn global_reservation_failure_and_precancel_never_enter_controller() {
    let (task, calibration, second) = fixture();
    let (control, _) = WorkControlV1::new(/*max_duration_millis*/ 30_000, /*max_operations*/ 10_000).unwrap();
    let failure = solve_research_terminal_kernel_history_controlled_v1(
        &task, &calibration, &second, &control,
    ).unwrap_err();
    assert_eq!((failure.error(), failure.work().scope_calls(), failure.work().controller_calls(),
        failure.work().controller_reserved_operations()),
        (&E::WorkControl(WorkControlError::OperationBudgetExceeded), [1, 1], [0, 0], 0));
    let (control, cancel) = WorkControlV1::new(
        /*max_duration_millis*/ 30_000, /*max_operations*/ 2_100_000,
    ).unwrap();
    cancel.cancel();
    let failure = solve_research_terminal_kernel_history_controlled_v1(
        &task, &calibration, &second, &control,
    ).unwrap_err();
    assert_eq!((failure.error(), failure.work().budgeted_operations(), failure.work().scope_calls(),
        failure.work().controller_calls()),
        (&E::WorkControl(WorkControlError::Cancelled), 0, [0, 0], [0, 0]));
}

#[test]
fn controller_failure_preserves_global_reservation() {
    let (task, mut calibration, second) = fixture();
    calibration.extra_error = ResearchHistoryExtraErrorV1::DeclaredUpper(f64::NAN);
    let failure = solve(&task, &calibration, &second).unwrap_err();
    assert!(matches!(failure.error(), E::Controller(_)));
    let work = failure.work();
    assert_eq!(work.controller_calls(), [1, 0]);
    assert!(work.controller_reserved_operations() >= work.controller_reported_operations());
    assert_eq!(work.budgeted_operations(), work.local_operations()
        + work.scope_reserved_operations() + work.controller_reserved_operations());
}

#[test]
fn full_declared_shape_checks_every_terminal_atom() {
    let (mut task, mut calibration, mut second) = fixture();
    let template = task.actions[0].clone();
    task.actions = (0..4).map(|a| {
        let mut first = template.clone();
        first.action_id = StableId::new(format!("first-{a}")).unwrap();
        first.observations = (0..4).map(|y| {
            let mut history = template.observations[0].clone();
            history.observation_id = StableId::new(format!("seen-{y}")).unwrap();
            history.actions = (0..4).map(|b| {
                let mut action = template.observations[0].actions[0].clone();
                action.action_id = StableId::new(format!("second-{b}")).unwrap();
                let mut terminal = action.outcomes[0].clone();
                terminal.observation_id = StableId::new("terminal-1").unwrap();
                terminal.terminal_loss_ticks = 0;
                action.outcomes.push(terminal);
                action
            }).collect();
            history
        }).collect();
        first
    }).collect();
    calibration.latent_states = 4;
    calibration.initial = [1; 4];
    calibration.actions[0].joint = [[[0; 4]; 4]; 4];
    for i in 0..4 {
        for y in 0..4 { calibration.actions[0].joint[i][y][y] = 1; }
    }
    calibration.actions = vec![calibration.actions[0].clone(); 4];
    second.next_latent_states = 4;
    for a in 0..4 {
        for y in 0..4 {
            for b in 0..4 {
                let row = &mut second.rows[a][y][b];
                row.labels = std::array::from_fn(|z| task.actions[a].observations[y].actions[b].outcomes.get(z).cloned());
                row.joint = [[[0; 4]; 4]; 4];
                for j in 0..4 { row.joint[j][j][0] = 1; row.joint[j][(j + 1) % 4][1] = 1; }
            }
        }
    }
    let result = solve(&task, &calibration, &second).unwrap();
    assert_eq!((result.plan().policies.len(), result.compatibility().checked_rows(),
        result.compatibility().history_masses()), (1024, [64, 0, 128], &[[4; 4]; 4]));
}

#[path = "research_terminal_kernel_test_fixtures.rs"]
mod fixtures;
