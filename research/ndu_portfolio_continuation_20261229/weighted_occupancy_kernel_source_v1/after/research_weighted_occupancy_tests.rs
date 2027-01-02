use super::*;
use crate::MomentNduParametersV1;
use crate::ResearchMomentFirstActionV1;
use crate::ResearchMomentObservationV1;
use crate::ResearchMomentSecondActionV1;
use crate::ResearchMomentTerminalV1;
use codex_hepta_types::StableId;
use ResearchOccupancyRadiusV1::Known as K;
use ResearchOccupancyRadiusV1::Unknown as U;

fn control() -> WorkControlV1 {
    WorkControlV1::new(3_000, 10_000).unwrap().0
}
fn fixture() -> (ResearchMomentTaskV1, ResearchOccupancyRequestV1) {
    let digest = Digest32::of_bytes(b"occupancy-fixture");
    let observations = [("left", 255), ("right", 1)].into_iter().map(|(name, count)| {
        ResearchMomentObservationV1 {
            observation_id: StableId::new(name).unwrap(), count, context_digest: digest,
            actions: ["text", "audio"].into_iter().map(|name| ResearchMomentSecondActionV1 {
                action_id: StableId::new(name).unwrap(), loss_rate_ticks: 0,
                outcomes: vec![ResearchMomentTerminalV1 {
                    observation_id: StableId::new("terminal").unwrap(), count: 1,
                    terminal_loss_ticks: 0, output_contract_digest: digest,
                }],
            }).collect(),
        }
    }).collect();
    let task = ResearchMomentTaskV1 {
        parameters: MomentNduParametersV1 {
            delta: 1.0, rho: 1.0, lambda: 0.0, beta: 0.0, bound: 1.0, reward_bound: 0.0,
        },
        objective_digest: digest, generator_digest: digest, observation_schema_digest: digest,
        cost_contract_digest: digest, initial_context: digest,
        actions: vec![ResearchMomentFirstActionV1 {
            action_id: StableId::new("observe").unwrap(), loss_rate_ticks: 0, observations,
        }],
    };
    let mut joint = [[[0; 4]; 4]; 4];
    joint[0][0][0] = 16;
    joint[1][0][0] = 15;
    joint[1][1][1] = 1;
    let model = ResearchOccupancyModelV1::new([2, 2], [4, 4], [15, 1, 0, 0], joint);
    let policy = ResearchOccupancyPolicyV1::new(0, [[0, 1, 0, 0], [0; 4], [0; 4], [0; 4]]);
    let bindings = ResearchOccupancyBindingsV1::new(
        [digest; 2], digest, [digest; 2], digest, (digest, 0), [digest; 2], [100, 2],
    );
    let scope = bind_research_occupancy_scope_controlled_v1(
        &task, &policy, &model, bindings, &control(),
    ).unwrap();
    let radii = ResearchOccupancyRadiiV1::new(
        K(0), [K(0), K(1), K(0), K(0)],
        [[K(0), U, K(0), K(0)], [U, U, K(0), K(0)], [K(0); 4], [K(0); 4]],
    );
    (task, ResearchOccupancyRequestV1::new(scope, policy, model, radii))
}
fn rebind(task: &ResearchMomentTaskV1, request: &mut ResearchOccupancyRequestV1) -> Result<(), E> {
    request.scope = bind_research_occupancy_scope_controlled_v1(
        task, &request.policy, &request.model, request.scope.bindings, &control(),
    )?;
    Ok(())
}
fn evaluate(task: &ResearchMomentTaskV1, request: &ResearchOccupancyRequestV1)
    -> Result<ResearchOccupancyResultV1, E>
{
    evaluate_research_occupancy_controlled_v1(task, request, &request.scope, &control())
}

#[test]
fn exact_anchor_and_initial_law_only_are_separate_terms() {
    let (task, mut request) = fixture();
    let result = evaluate(&task, &request).unwrap();
    assert_eq!((result.ratio(), result.unclipped_numerator()), ([32, 4096], 32));
    assert_eq!(result.unknown_mask(), (1 << 6) | (1 << 9) | (1 << 10));
    request.radii = ResearchOccupancyRadiiV1::new(K(4), [K(0); 4], [[K(0); 4]; 4]);
    let initial = evaluate(&task, &request).unwrap();
    assert_eq!((initial.ratio(), initial.unknown_mask()), ([1024, 4096], 0));
    assert_ne!(result.input_identity(), initial.input_identity());
}

#[test]
fn zero_occupancy_keeps_unknown_and_complete_visible_history() {
    let (mut task, mut request) = fixture();
    request.model.initial = [16, 0, 0, 0];
    task.actions[0].observations[0].count = 1;
    task.actions[0].observations[1].count = 0;
    request.radii.first[1] = U;
    rebind(&task, &mut request).unwrap();
    let unknown = evaluate(&task, &request).unwrap();
    assert_eq!(unknown.ratio(), [0, 4096]);
    assert_ne!(unknown.unknown_mask(), 0);
    request.radii.first[1] = K(16);
    let known = evaluate(&task, &request).unwrap();
    assert_eq!(known.ratio(), unknown.ratio());
    assert_ne!(known.unknown_mask(), unknown.unknown_mask());
    assert_ne!(known.input_identity(), unknown.input_identity());
    request.policy.second[0][1] = 2;
    assert_eq!(rebind(&task, &mut request), Err(E::InvalidInput("occupancy visible policy")));
}

#[test]
fn full_unknown_clips_at_one_and_maximum_width_stays_exact() {
    let (mut task, mut request) = fixture();
    let mut observation = task.actions[0].observations[0].clone();
    observation.actions.truncate(1);
    task.actions[0].observations = (0..4).map(|i| {
        let mut item = observation.clone();
        item.observation_id = StableId::new(format!("visible-{i}")).unwrap();
        item.count = u32::from(i == 0);
        item
    }).collect();
    request.policy = ResearchOccupancyPolicyV1::new(0, [[0; 4]; 4]);
    request.model = ResearchOccupancyModelV1::new([4, 4], [20, 20], [1 << 20, 0, 0, 0], {
        let mut rows = [[[0; 4]; 4]; 4];
        for row in &mut rows { row[0][0] = 1 << 20; }
        rows
    });
    request.radii = ResearchOccupancyRadiiV1::new(U, [U; 4], [[U; 4]; 4]);
    rebind(&task, &mut request).unwrap();
    let result = evaluate(&task, &request).unwrap();
    assert_eq!(result.ratio(), [1 << 60, 1 << 60]);
    assert_eq!(result.unclipped_numerator(), 3_u64 << 60);
    assert_eq!(result.unknown_mask(), (1 << 21) - 1);
    assert_eq!(result.contraction_operations(), [135, 70]);
}

#[test]
fn minimum_probability_and_radius_bits_are_admitted_without_rounding() {
    let (mut task, mut request) = fixture();
    task.actions[0].observations[0].count = 1;
    task.actions[0].observations[1].count = 0;
    let mut joint = [[[0; 4]; 4]; 4];
    joint[0][0][0] = 2;
    request.model = ResearchOccupancyModelV1::new([1, 2], [1, 0], [2, 0, 0, 0], joint);
    request.radii = ResearchOccupancyRadiiV1::new(K(1), [K(0); 4], [[K(0); 4]; 4]);
    rebind(&task, &mut request).unwrap();
    assert_eq!(evaluate(&task, &request).unwrap().ratio(), [4, 4]);
}

#[test]
fn full_subtractive_normalization_rejects_large_and_hidden_bad_rows() {
    let (task, request) = fixture();
    for case in 0..6 {
        let mut bad = request.clone();
        match case {
            0 => bad.model.initial[0] = u64::MAX,
            1 => bad.model.initial[0] = 14,
            2 => bad.model.initial[2] = 1,
            3 => bad.model.joint[1][0][0] = u64::MAX,
            4 => {
                bad.model.initial = [16, 0, 0, 0];
                bad.model.joint[1][0][0] = 14;
            }
            _ => bad.model.joint[3][3][3] = 1,
        }
        assert!(matches!(rebind(&task, &mut bad), Err(E::InvalidInput(_))));
    }
}

#[test]
fn dimensions_bits_radius_bounds_and_padding_are_checked() {
    let (task, request) = fixture();
    for dimensions in [[0, 2], [5, 2], [2, 0], [2, 5]] {
        let mut bad = request.clone();
        bad.model.dimensions = dimensions;
        assert!(matches!(rebind(&task, &mut bad), Err(E::InvalidInput(_))));
    }
    for bits in [[0, 4], [21, 4], [4, 21]] {
        let mut bad = request.clone();
        bad.model.bits = bits;
        assert!(matches!(rebind(&task, &mut bad), Err(E::InvalidInput(_))));
    }
    for (slot, radius) in [(0, K(17)), (2, U)] {
        let mut bad = request.clone();
        bad.radii.first[slot] = radius;
        assert!(matches!(evaluate(&task, &bad), Err(E::InvalidInput(_))));
    }
}

#[test]
fn task_policy_model_and_every_external_binding_reject_stale_scope() {
    let (task, request) = fixture();
    for case in 0..13 {
        let mut bad = request.clone();
        let changed = Digest32::of_bytes(b"changed");
        let b = &mut bad.scope.bindings;
        match case {
            0 => b.cell[0] = changed,
            1 => b.cell[1] = changed,
            2 => b.encoder = changed,
            3 => b.models[0] = changed,
            4 => b.models[1] = changed,
            5 => b.joint_outcomes = changed,
            6 => b.calibration.0 = changed,
            7 => b.calibration.1 = 1,
            8 => b.clocks[0] = changed,
            9 => b.clocks[1] = changed,
            10 => b.at[0] += 1,
            11 => b.at[1] += 1,
            _ => bad.policy.second[0][0] = 1,
        }
        assert_eq!(
            evaluate_research_occupancy_controlled_v1(&task, &bad, &request.scope, &control()),
            Err(E::BindingMismatch),
        );
    }
    let mut changed_task = task.clone();
    changed_task.parameters.delta = 0.5;
    assert_eq!(evaluate(&changed_task, &request), Err(E::BindingMismatch));
    let mut changed_model = request.clone();
    changed_model.model.joint[0][0][0] = 15;
    changed_model.model.joint[0][1][0] = 1;
    assert_eq!(evaluate(&task, &changed_model), Err(E::BindingMismatch));
}

#[test]
fn visible_law_mismatch_and_unrepresentable_dyadic_law_refuse() {
    let (mut task, mut request) = fixture();
    task.actions[0].observations[0].count = 254;
    assert_eq!(rebind(&task, &mut request), Err(E::VisibleLawMismatch));
    task.actions[0].observations[0].count = 255;
    request.model.bits[0] = 20;
    request.model.initial = [(1 << 20) - 1, 1, 0, 0];
    request.model.joint[0][0][0] = 1 << 20;
    request.model.joint[1][0][0] = (1 << 20) - 1;
    assert_eq!(rebind(&task, &mut request), Err(E::VisibleLawMismatch));
}

#[test]
fn zero_mass_cannot_hide_invalid_moment_terminal_or_empty_binding() {
    let (mut task, mut request) = fixture();
    request.scope.bindings.models[1] = Digest32::ZERO;
    assert!(matches!(rebind(&task, &mut request), Err(E::InvalidInput(_))));
    task.actions[0].observations[1].count = 0;
    let terminal = &mut task.actions[0].observations[1].actions[1].outcomes[0];
    terminal.count = 0;
    terminal.terminal_loss_ticks = u64::MAX;
    assert_eq!(
        rebind(&task, &mut request),
        Err(E::Moment(StochasticFiniteNduErrorV1::InvalidInput("history tick bound"))),
    );
}

#[test]
fn all_phases_share_final_use_budget_and_monotonic_cancellation() {
    let (task, request) = fixture();
    let result = evaluate(&task, &request).unwrap();
    let exact = WorkControlV1::new(3_000, result.completed_operations()).unwrap().0;
    assert_eq!(
        evaluate_research_occupancy_controlled_v1(&task, &request, &request.scope, &exact),
        Ok(result.clone()),
    );
    let short = WorkControlV1::new(3_000, result.completed_operations() - 1).unwrap().0;
    assert_eq!(
        evaluate_research_occupancy_controlled_v1(&task, &request, &request.scope, &short),
        Err(E::WorkControl(WorkControlError::OperationBudgetExceeded)),
    );
    let (cancelled, handle) = WorkControlV1::new(3_000, 10_000).unwrap();
    handle.cancel();
    assert_eq!(
        evaluate_research_occupancy_controlled_v1(&task, &request, &request.scope, &cancelled),
        Err(E::WorkControl(WorkControlError::Cancelled)),
    );
}
