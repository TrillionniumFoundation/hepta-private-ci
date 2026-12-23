use pretty_assertions::assert_eq;

use super::GenerationActionV1;
use super::GenerationActionValueV1;
use super::GenerationControlError;
use super::GenerationControlModelV1;
use super::GenerationOutcomeV1;
use super::GenerationRefinementV1;
use super::GenerationStateV1;
use super::GenerationUtilityV1;
use super::solve_generation_control_v1;

fn chain() -> GenerationControlModelV1 {
    let mut states: Vec<_> = [-0.2, -0.3, 0.8]
        .into_iter()
        .map(|emit_utility| GenerationStateV1 {
            emit_utility,
            emit_units: 4,
            refinements: vec![],
        })
        .collect();
    for (i, state) in states.iter_mut().enumerate().take(/*n*/ 2) {
        state.refinements.push(GenerationRefinementV1 {
            cost_units: 1,
            utility_charge: 0.05,
            outcomes: vec![GenerationOutcomeV1 {
                probability: 1.0,
                next_state: i + 1,
            }],
        });
    }
    GenerationControlModelV1 {
        states,
        budget_units: 6,
        horizon: 2,
        utility: GenerationUtilityV1::ExpectedValue,
    }
}

#[test]
fn two_step_complementarity_overcomes_negative_immediate_gain() {
    let solution = solve_generation_control_v1(chain()).expect("valid model");
    assert_eq!(
        solution
            .decision(/*steps*/ 1, /*budget*/ 6, /*state*/ 0)
            .unwrap(),
        Some(GenerationActionValueV1 {
            action: GenerationActionV1::Emit,
            value: -0.2,
            cost_units: 4,
        })
    );
    let best = solution
        .decision(/*steps*/ 2, /*budget*/ 6, /*state*/ 0)
        .unwrap()
        .unwrap();
    assert_eq!(
        (best.action, best.cost_units),
        (GenerationActionV1::Refine(0), 1)
    );
    assert!((best.value - 0.7).abs() < 1e-12);
    assert_eq!(
        solution
            .decision(/*steps*/ 2, /*budget*/ 5, /*state*/ 0)
            .unwrap()
            .unwrap()
            .action,
        GenerationActionV1::Emit
    );
}

#[test]
fn rare_infeasible_successor_is_not_hidden_by_mean_budget() {
    let mut model = chain();
    model.budget_units = 5;
    model.states[2].emit_units = 5;
    model.states[0].refinements[0].outcomes = vec![
        GenerationOutcomeV1 {
            probability: 0.999,
            next_state: 1,
        },
        GenerationOutcomeV1 {
            probability: 0.001,
            next_state: 2,
        },
    ];
    let solution = solve_generation_control_v1(model).unwrap();
    assert_eq!(
        solution
            .action_values(/*steps*/ 2, /*budget*/ 5, /*state*/ 0)
            .unwrap(),
        vec![GenerationActionValueV1 {
            action: GenerationActionV1::Emit,
            value: -0.2,
            cost_units: 4
        }]
    );
    assert_eq!(
        solution
            .decision(/*steps*/ 2, /*budget*/ 3, /*state*/ 0)
            .unwrap(),
        None
    );
}

#[test]
fn entropic_utility_changes_action_and_has_stable_mean_limit() {
    let mut model = chain();
    model.states[0].emit_utility = 0.1;
    model.states[1].emit_utility = 1.0;
    model.states[1].refinements.clear();
    model.states[2].emit_utility = -0.5;
    model.states[0].refinements[0].utility_charge = 0.0;
    model.states[0].refinements[0].outcomes = vec![
        GenerationOutcomeV1 {
            probability: 0.5,
            next_state: 1,
        },
        GenerationOutcomeV1 {
            probability: 0.5,
            next_state: 2,
        },
    ];
    for eta in [1e-9, 2.0, 1000.0] {
        model.utility = GenerationUtilityV1::Entropic { risk_aversion: eta };
        let solution = solve_generation_control_v1(model.clone()).unwrap();
        let actions = solution
            .action_values(/*steps*/ 1, /*budget*/ 5, /*state*/ 0)
            .unwrap();
        assert!(actions.iter().all(|a| a.value.is_finite()));
        let best = solution
            .decision(/*steps*/ 1, /*budget*/ 5, /*state*/ 0)
            .unwrap()
            .unwrap();
        if eta < 1e-8 {
            assert_eq!(best.action, GenerationActionV1::Refine(0));
            assert!((best.value - 0.25).abs() < 1e-8);
        } else {
            assert_eq!(best.action, GenerationActionV1::Emit);
            let expected = if eta == 2.0 {
                -(0.5 * (-2.0_f64).exp() + 0.5 * 1.0_f64.exp()).ln() / 2.0
            } else {
                -0.5 + 2.0_f64.ln() / 1000.0
            };
            assert!((actions[1].value - expected).abs() < 1e-12);
        }
    }
}

#[test]
fn finite_tree_matches_exhaustive_contingent_policies_at_each_budget_and_horizon() {
    let refinement =
        |cost_units, utility_charge, outcomes: Vec<(f64, usize)>| GenerationRefinementV1 {
            cost_units,
            utility_charge,
            outcomes: outcomes
                .into_iter()
                .map(|(probability, next_state)| GenerationOutcomeV1 {
                    probability,
                    next_state,
                })
                .collect(),
        };
    let mut states: Vec<_> = [0.0, 0.2, 0.1, 0.8, 0.9]
        .into_iter()
        .map(|emit_utility| GenerationStateV1 {
            emit_utility,
            emit_units: 2,
            refinements: Vec::new(),
        })
        .collect();
    states[0].refinements = vec![
        refinement(
            /*cost_units*/ 1,
            /*utility_charge*/ 0.02,
            vec![(0.25, 1), (0.75, 2)],
        ),
        refinement(
            /*cost_units*/ 2,
            /*utility_charge*/ 0.15,
            vec![(1.0, 3)],
        ),
    ];
    states[1].refinements = vec![refinement(
        /*cost_units*/ 1,
        /*utility_charge*/ 0.1,
        vec![(1.0, 3)],
    )];
    states[2].refinements = vec![refinement(
        /*cost_units*/ 2,
        /*utility_charge*/ 0.05,
        vec![(1.0, 4)],
    )];
    for utility in [
        GenerationUtilityV1::ExpectedValue,
        GenerationUtilityV1::Entropic { risk_aversion: 2.0 },
    ] {
        let solution = solve_generation_control_v1(GenerationControlModelV1 {
            states: states.clone(),
            budget_units: 5,
            horizon: 2,
            utility,
        })
        .unwrap();
        for steps in 0..=2 {
            for budget in 2..=5 {
                let mut expected = if steps > 0 && budget >= 4 {
                    0.65_f64
                } else {
                    0.0
                };
                if steps > 0 && budget >= 3 {
                    // Enumerate all four complete contingent policies, including
                    // suboptimal child actions. No Bellman backup/table is reused.
                    for policy in 0..4 {
                        if (policy & 1 != 0 && (steps < 2 || budget < 4))
                            || (policy & 2 != 0 && (steps < 2 || budget < 5))
                        {
                            continue;
                        }
                        let left = if policy & 1 == 0 { 0.2 } else { 0.7 };
                        let right = if policy & 2 == 0 { 0.1 } else { 0.85 };
                        let value = match utility {
                            GenerationUtilityV1::ExpectedValue => 0.25 * left + 0.75 * right,
                            GenerationUtilityV1::Entropic { risk_aversion } => {
                                -(0.25 * (-risk_aversion * left).exp()
                                    + 0.75 * (-risk_aversion * right).exp())
                                .ln()
                                    / risk_aversion
                            }
                        };
                        expected = expected.max(value - 0.02);
                    }
                }
                let actual = solution
                    .decision(steps, budget, /*state*/ 0)
                    .unwrap()
                    .unwrap()
                    .value;
                assert!(
                    (actual - expected).abs() < 1e-12,
                    "steps={steps}, budget={budget}: {actual} != {expected}"
                );
            }
        }
    }
}

#[test]
fn malformed_laws_and_unbounded_work_fail_before_solving() {
    for probability in [0.0, 0.9, f64::NAN, f64::INFINITY] {
        let mut model = chain();
        model.states[0].refinements[0].outcomes[0].probability = probability;
        assert_eq!(
            solve_generation_control_v1(model).unwrap_err(),
            GenerationControlError::InvalidTransition
        );
    }
    let mut model = chain();
    model.states = vec![model.states[0].clone(); 256];
    model.budget_units = 4096;
    model.horizon = 32;
    assert_eq!(
        solve_generation_control_v1(model).unwrap_err(),
        GenerationControlError::WorkLimit
    );
    let mut model = chain();
    model.utility = GenerationUtilityV1::Entropic {
        risk_aversion: f64::NAN,
    };
    assert_eq!(
        solve_generation_control_v1(model).unwrap_err(),
        GenerationControlError::InvalidUtility
    );
}

#[test]
fn tied_refinement_keeps_emit_and_queries_do_not_extrapolate() {
    let mut model = chain();
    model.states[0].emit_utility = 0.75;
    model.states[0].refinements[0].outcomes[0].next_state = 2;
    let solution = solve_generation_control_v1(model).unwrap();
    assert_eq!(
        solution
            .decision(/*steps*/ 1, /*budget*/ 5, /*state*/ 0)
            .unwrap()
            .unwrap()
            .action,
        GenerationActionV1::Emit
    );
    assert_eq!(
        solution.decision(/*steps*/ 3, /*budget*/ 5, /*state*/ 0),
        Err(GenerationControlError::InvalidQuery)
    );
}
