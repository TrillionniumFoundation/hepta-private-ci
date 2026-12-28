use super::*;
use codex_hepta_types::FixedQ32;

use crate::WorldModelSampleV1;
use crate::fit_joint_transition_model;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn model(name: &str, rows: &[(&str, &str, &str, f64)]) -> JointWorldModelV1 {
    let samples = rows
        .iter()
        .enumerate()
        .map(|(index, (state, action, next, reward))| {
            let source = format!("{name}-sample-{index}");
            WorldModelSampleV1 {
                sample_id: id(&source),
                state_id: id(state),
                action_id: id(action),
                next_state_id: id(next),
                outcome: FixedQ32::from_raw((reward * FixedQ32::ONE.raw() as f64) as i64),
                evidence_digest: digest(&source),
            }
        })
        .collect();
    fit_joint_transition_model(id(name), digest(&format!("{name}-dataset")), samples).unwrap()
}

fn state(name: &str, actions: &[&str]) -> JointFiniteStateActionsV1 {
    JointFiniteStateActionsV1 {
        state_id: id(name),
        actions: actions.iter().map(|action| id(action)).collect(),
    }
}

fn recourse_models() -> [JointWorldModelV1; 2] {
    [
        model(
            "first",
            &[
                ("root", "quick", "spent", 0.25),
                ("root", "inspect", "left", -0.125),
                ("root", "inspect", "right", -0.125),
            ],
        ),
        model(
            "second",
            &[
                ("left", "text", "done", 0.875),
                ("left", "image", "done", -0.5),
                ("right", "text", "done", -0.5),
                ("right", "image", "done", 0.875),
                ("spent", "text", "done", 0.0),
                ("spent", "image", "done", 0.0),
            ],
        ),
    ]
}

fn recourse_plan(models: &[JointWorldModelV1; 2]) -> JointFiniteHorizonPlanV1<'_> {
    JointFiniteHorizonPlanV1 {
        plan_id: id("plan"),
        contract_digest: digest("net-reward"),
        eta: 1.0,
        stages: vec![
            JointFiniteHorizonStageV1 {
                model: &models[0],
                states: vec![state("root", &["quick", "inspect"])],
            },
            JointFiniteHorizonStageV1 {
                model: &models[1],
                states: vec![
                    state("left", &["text", "image"]),
                    state("right", &["text", "image"]),
                    state("spent", &["text", "image"]),
                ],
            },
        ],
        terminal_values: vec![(id("done"), 0.0)],
    }
}

fn run(
    plan: &JointFiniteHorizonPlanV1<'_>,
) -> Result<JointFiniteHorizonReceiptV1, JointFiniteHorizonError> {
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 1_000_000,
    )
    .unwrap();
    solve_joint_finite_horizon_controlled_v1(plan, &control)
}

// Independent fixed-policy oracle: multiply exponential rewards along complete
// paths and sum count/N masses. It never performs a Bellman/max/CE backup.
fn exponential_moment(
    plan: &JointFiniteHorizonPlanV1<'_>,
    depth: usize,
    current: &StableId,
    policy: &[Vec<usize>],
) -> f64 {
    if depth == plan.stages.len() {
        let value = plan
            .terminal_values
            .iter()
            .find(|(state, _)| state == current)
            .unwrap()
            .1;
        return (-plan.eta * value).exp();
    }
    let stage = &plan.stages[depth];
    let index = stage
        .states
        .iter()
        .position(|state| &state.state_id == current)
        .unwrap();
    let action = &stage.states[index].actions[policy[depth][index]];
    let prediction = predict_joint_transition(stage.model, current, action).unwrap();
    prediction
        .atoms
        .iter()
        .map(|atom| {
            let reward = atom.outcome.raw() as f64 / FixedQ32::ONE.raw() as f64;
            f64::from(atom.count) / f64::from(prediction.sample_count)
                * (-plan.eta * reward).exp()
                * exponential_moment(plan, depth + 1, &atom.next_state_id, policy)
        })
        .sum()
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() < 1e-12,
        "actual={actual}, expected={expected}"
    );
}

#[test]
fn two_step_recourse_beats_myopic_and_fixed_schedule_and_matches_all_policies() {
    let models = recourse_models();
    let plan = recourse_plan(&models);
    let actual = run(&plan).unwrap();
    assert_eq!(
        (
            actual.stages[0].states[0].selected_action_id.clone(),
            actual.stages[0].states[0].value_f64,
            actual.stages[1]
                .states
                .iter()
                .map(|state| state.selected_action_id.clone())
                .collect::<Vec<_>>(),
            actual.structural_work_units,
            actual.authority,
            actual.numerical_error_bound,
            actual.population_error_bound
        ),
        (
            id("inspect"),
            0.75,
            vec![id("text"), id("image"), id("text")],
            27,
            AuthorityPosture::DENY_ALL,
            None,
            None
        ),
    );
    // The myopic root selects quick: .25 immediate versus -.125 for inspect.
    let myopic =
        -exponential_moment(&plan, 0, &id("root"), &[vec![0], vec![0, 0, 0]]).ln() / plan.eta;
    close(myopic, 0.25);
    let mut exhaustive_best = f64::NEG_INFINITY;
    let mut fixed_best = f64::NEG_INFINITY;
    for root_action in 0..2 {
        for left in 0..2 {
            for right in 0..2 {
                for spent in 0..2 {
                    let policy = [vec![root_action], vec![left, right, spent]];
                    let value = -exponential_moment(&plan, 0, &id("root"), &policy).ln() / plan.eta;
                    exhaustive_best = exhaustive_best.max(value);
                    if left == right && right == spent {
                        fixed_best = fixed_best.max(value);
                    }
                }
            }
        }
    }
    close(exhaustive_best, actual.stages[0].states[0].value_f64);
    close(fixed_best, 0.25);
    assert!(actual.stages[0].states[0].value_f64 > fixed_best);
    assert_eq!(actual, run(&plan).unwrap());
}

#[test]
fn risk_changes_the_optimal_action_and_nonuniform_mass_matches_path_moments() {
    let fitted = model(
        "risk",
        &[
            ("root", "safe", "done", 0.125),
            ("root", "risky", "done", -0.5),
            ("root", "risky", "done", 1.0),
            ("root", "risky", "done", 1.0),
        ],
    );
    let mut plan = JointFiniteHorizonPlanV1 {
        plan_id: id("risk-plan"),
        contract_digest: digest("net-reward"),
        eta: 0.1,
        stages: vec![JointFiniteHorizonStageV1 {
            model: &fitted,
            states: vec![state("root", &["safe", "risky"])],
        }],
        terminal_values: vec![(id("done"), 0.0)],
    };
    let low = run(&plan).unwrap();
    assert_eq!(low.stages[0].states[0].selected_action_id, id("risky"));
    close(
        low.stages[0].states[0].value_f64,
        -((0.05_f64.exp() + 2.0 * (-0.1_f64).exp()) / 3.0).ln() / 0.1,
    );
    plan.eta = 4.0;
    let high = run(&plan).unwrap();
    assert_eq!(high.stages[0].states[0].selected_action_id, id("safe"));
    close(high.stages[0].states[0].value_f64, 0.125);
    let brute = (0..2)
        .map(|action| -exponential_moment(&plan, 0, &id("root"), &[vec![action]]).ln() / plan.eta)
        .fold(f64::NEG_INFINITY, f64::max);
    close(high.stages[0].states[0].value_f64, brute);
    assert_ne!(low.input_digest, high.input_digest);
}

#[test]
fn stochastic_continuation_matches_flattened_joint_path_moments() {
    let first = model(
        "branching-first",
        &[
            ("root", "quick", "spent", 0.25),
            ("root", "probe", "left", -0.25),
            ("root", "probe", "left", -0.25),
            ("root", "probe", "right", 0.125),
        ],
    );
    let second = model(
        "branching-second",
        &[
            ("left", "text", "done", 0.75),
            ("left", "text", "done", 0.75),
            ("left", "text", "done", -0.125),
            ("left", "image", "done", 0.25),
            ("right", "text", "done", 0.25),
            ("right", "image", "done", 0.875),
            ("spent", "text", "done", 0.0),
            ("spent", "image", "done", 0.0),
        ],
    );
    let models = [first, second];
    let mut plan = recourse_plan(&models);
    plan.stages[0].states[0].actions[1] = id("probe");
    let receipt = run(&plan).unwrap();
    let actual = &receipt.stages[0].states[0];
    assert_eq!(actual.selected_action_id, id("probe"));
    // Optimal total rewards are .5, -.375, 1 with exact masses 4/9, 2/9, 1/3.
    let expected = -(4.0 / 9.0 * (-0.5_f64).exp()
        + 2.0 / 9.0 * 0.375_f64.exp()
        + 1.0 / 3.0 * (-1.0_f64).exp())
    .ln();
    close(actual.value_f64, expected);
    let mut exhaustive_best = f64::NEG_INFINITY;
    for root_action in 0..2 {
        for left in 0..2 {
            for right in 0..2 {
                for spent in 0..2 {
                    let policy = [vec![root_action], vec![left, right, spent]];
                    let value = -exponential_moment(&plan, 0, &id("root"), &policy).ln();
                    exhaustive_best = exhaustive_best.max(value);
                }
            }
        }
    }
    close(actual.value_f64, exhaustive_best);
}

#[test]
fn whole_plan_budget_rejects_even_when_each_table_fits_and_input_is_unchanged() {
    let models = recourse_models();
    let before = models.clone();
    let plan = recourse_plan(&models);
    // Every individual table has at most nine units, but the plan needs 27.
    for limit in [9, 26] {
        let (control, _) = WorkControlV1::new(/*max_duration_millis*/ 60_000, limit).unwrap();
        assert_eq!(
            solve_joint_finite_horizon_controlled_v1(&plan, &control),
            Err(JointFiniteHorizonError::WorkControl(
                WorkControlError::OperationBudgetExceeded
            ))
        );
    }
    let (control, _) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 27,
    )
    .unwrap();
    assert_eq!(
        solve_joint_finite_horizon_controlled_v1(&plan, &control).unwrap(),
        run(&plan).unwrap()
    );
    assert_eq!(models, before);
}

#[test]
fn cancellation_and_original_absolute_deadline_reject_the_plan() {
    let models = recourse_models();
    let plan = recourse_plan(&models);
    let (control, cancel) = WorkControlV1::new(
        /*max_duration_millis*/ 60_000, /*max_operations*/ 27,
    )
    .unwrap();
    cancel.cancel();
    assert_eq!(
        solve_joint_finite_horizon_controlled_v1(&plan, &control),
        Err(JointFiniteHorizonError::WorkControl(
            WorkControlError::Cancelled
        ))
    );
    let (expired, _) =
        WorkControlV1::new(/*max_duration_millis*/ 1, /*max_operations*/ 27).unwrap();
    std::thread::sleep(std::time::Duration::from_millis(5));
    assert_eq!(
        solve_joint_finite_horizon_controlled_v1(&plan, &expired),
        Err(JointFiniteHorizonError::WorkControl(
            WorkControlError::DeadlineExceeded
        ))
    );
}

#[test]
fn missing_next_layer_support_and_unsupported_actions_reject_all_results() {
    let models = recourse_models();
    let mut plan = recourse_plan(&models);
    plan.stages[1].states.remove(0);
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::MissingSuccessor {
            stage: 0,
            state: "root".into(),
            action: "inspect".into(),
            successor: "left".into(),
        })
    );
    plan = recourse_plan(&models);
    plan.terminal_values = vec![(id("other-terminal"), 0.0)];
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::MissingSuccessor {
            stage: 1,
            state: "left".into(),
            action: "text".into(),
            successor: "done".into(),
        })
    );
    plan = recourse_plan(&models);
    plan.stages[0].states[0].actions[0] = id("unsupported");
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::Model {
            stage: 0,
            state: "root".into(),
            action: "unsupported".into(),
            source: WorldModelError::UnsupportedStateAction,
        })
    );
    // Presence in the terminal layer cannot excuse skipping the next layer.
    let skipping = model("skip-layer", &[("root", "skip", "done", 0.0)]);
    let mut skipped_plan = recourse_plan(&models);
    skipped_plan.stages[0] = JointFiniteHorizonStageV1 {
        model: &skipping,
        states: vec![state("root", &["skip"])],
    };
    assert_eq!(
        run(&skipped_plan),
        Err(JointFiniteHorizonError::MissingSuccessor {
            stage: 0,
            state: "root".into(),
            action: "skip".into(),
            successor: "done".into(),
        })
    );
}

#[test]
fn invalid_shapes_duplicates_and_risk_are_rejected_before_planning() {
    let models = recourse_models();
    let valid = recourse_plan(&models);
    for eta in [0.0, -1.0, f64::NAN, f64::INFINITY] {
        let mut plan = valid.clone();
        plan.eta = eta;
        assert_eq!(run(&plan), Err(JointFiniteHorizonError::InvalidEta));
    }
    let mut plan = valid.clone();
    plan.stages.clear();
    assert_eq!(run(&plan), Err(JointFiniteHorizonError::Horizon));
    plan = valid.clone();
    plan.stages = vec![valid.stages[0].clone(); 65];
    assert_eq!(run(&plan), Err(JointFiniteHorizonError::Horizon));
    plan = valid.clone();
    plan.contract_digest = Digest32::ZERO;
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::EmptyContractDigest)
    );
    for count in [0, 1_025] {
        plan = valid.clone();
        plan.terminal_values = vec![(id("done"), 0.0); count];
        assert_eq!(run(&plan), Err(JointFiniteHorizonError::TerminalCount));
        plan = valid.clone();
        plan.stages[0].states = vec![state("root", &["quick"]); count];
        assert_eq!(
            run(&plan),
            Err(JointFiniteHorizonError::StateCount { stage: 0 })
        );
    }
    plan = valid.clone();
    plan.terminal_values.push((id("done"), 0.25));
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::DuplicateTerminal("done".into()))
    );
    plan = valid.clone();
    plan.terminal_values[0].1 = f64::NAN;
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::NonfiniteTerminal("done".into()))
    );
    plan = valid.clone();
    plan.stages[0].states.push(state("root", &["quick"]));
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::DuplicateState {
            stage: 0,
            state: "root".into()
        })
    );
    for count in [0, 65] {
        plan = valid.clone();
        plan.stages[0].states[0].actions = vec![id("quick"); count];
        assert_eq!(
            run(&plan),
            Err(JointFiniteHorizonError::ActionCount {
                stage: 0,
                state: "root".into()
            })
        );
    }
    plan = valid.clone();
    plan.stages[0].states[0].actions = vec![id("quick"), id("quick")];
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::DuplicateAction {
            stage: 0,
            state: "root".into(),
            action: "quick".into(),
        })
    );
}

#[test]
fn numerical_failure_after_a_valid_action_never_returns_a_partial_policy() {
    let fitted = model(
        "numerical",
        &[
            ("root", "safe", "done", 0.0),
            ("root", "risky", "done", -1.0),
            ("root", "risky", "done", 1.0),
        ],
    );
    let plan = JointFiniteHorizonPlanV1 {
        plan_id: id("numerical-plan"),
        contract_digest: digest("net-reward"),
        eta: 1_000.0,
        stages: vec![JointFiniteHorizonStageV1 {
            model: &fitted,
            states: vec![state("root", &["safe", "risky"])],
        }],
        terminal_values: vec![(id("done"), 0.0)],
    };
    assert_eq!(
        run(&plan),
        Err(JointFiniteHorizonError::Evaluation {
            stage: 0,
            state: "root".into(),
            source: JointActionTableError::Entropic(JointEntropicError::NumericalFailure(
                "positive weight underflow"
            )),
        })
    );
}

#[test]
fn ties_use_caller_order_and_bindings_cover_terminal_contract_model_and_plan() {
    let fitted = model(
        "ties",
        &[
            ("root", "first", "done", 0.25),
            ("root", "second", "done", 0.25),
        ],
    );
    let replacement = model(
        "same-law-new-source",
        &[
            ("root", "first", "done", 0.25),
            ("root", "second", "done", 0.25),
        ],
    );
    let valid = JointFiniteHorizonPlanV1 {
        plan_id: id("tie-plan"),
        contract_digest: digest("net-reward"),
        eta: 1.0,
        stages: vec![JointFiniteHorizonStageV1 {
            model: &fitted,
            states: vec![state("root", &["second", "first"])],
        }],
        terminal_values: vec![(id("done"), 0.0)],
    };
    let original = run(&valid).unwrap();
    assert_eq!(
        original.stages[0].states[0].selected_action_id,
        id("second")
    );
    for variant in 0..6 {
        let mut plan = valid.clone();
        match variant {
            0 => plan.plan_id = id("different-plan"),
            1 => plan.contract_digest = digest("other-net-reward-contract"),
            2 => plan.terminal_values[0].1 = 0.125,
            3 => plan.stages[0].model = &replacement,
            4 => plan.stages[0].states[0].actions.reverse(),
            5 => plan.eta = 2.0,
            _ => unreachable!(),
        }
        let changed = run(&plan).unwrap();
        assert_ne!(original.input_digest, changed.input_digest);
        assert_ne!(original.output_digest, changed.output_digest);
        if variant == 4 {
            assert_eq!(changed.stages[0].states[0].selected_action_id, id("first"));
            assert_eq!(
                changed.stages[0].states[0].value_f64,
                original.stages[0].states[0].value_f64
            );
        }
    }
}

#[test]
fn explicit_absorption_supports_sixty_four_stages_with_terminal_utility_once() {
    let fitted = model("absorption", &[("absorbed", "hold", "absorbed", 0.0)]);
    let plan = JointFiniteHorizonPlanV1 {
        plan_id: id("absorption-plan"),
        contract_digest: digest("net-reward"),
        eta: 1.0,
        stages: vec![
            JointFiniteHorizonStageV1 {
                model: &fitted,
                states: vec![state("absorbed", &["hold"])]
            };
            64
        ],
        terminal_values: vec![(id("absorbed"), 0.75)],
    };
    let receipt = run(&plan).unwrap();
    assert_eq!(receipt.structural_work_units, 192);
    for (index, stage) in receipt.stages.iter().enumerate() {
        assert_eq!(
            (
                stage.stage_index,
                stage.states[0].selected_action_id.clone(),
                stage.states[0].value_f64
            ),
            (index, id("hold"), 0.75)
        );
    }
}
