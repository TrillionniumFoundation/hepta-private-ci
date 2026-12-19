use pretty_assertions::assert_eq;

use super::GenerationActionV1;
use super::GenerationActionValueV1;
use super::GenerationCompletionModelV1;
use super::GenerationCompletionStateV1;
use super::GenerationControlError;
use super::GenerationEmissionV1;
use super::GenerationRefinementV1;
use super::GenerationUtilityV1;
use super::solve_generation_completion_v1;
use crate::GenerationOutcomeV1;

fn edge(next_state: usize) -> GenerationRefinementV1 {
    GenerationRefinementV1 {
        cost_units: 1,
        utility_charge: 0.1,
        outcomes: vec![GenerationOutcomeV1 {
            probability: 1.0,
            next_state,
        }],
    }
}

fn chain() -> GenerationCompletionModelV1 {
    GenerationCompletionModelV1 {
        states: vec![
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![edge(/*next_state*/ 1)],
            },
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![edge(/*next_state*/ 2)],
            },
            GenerationCompletionStateV1 {
                emission: Some(GenerationEmissionV1 {
                    utility: 0.8,
                    cost_units: 2,
                }),
                refinements: vec![],
            },
        ],
        budget_units: 4,
        horizon: 2,
        utility: GenerationUtilityV1::ExpectedValue,
    }
}

#[test]
fn completion_requires_both_remaining_steps_and_pathwise_budget() {
    let solution = solve_generation_completion_v1(chain()).unwrap();
    let decision = solution
        .decision(/*steps*/ 2, /*budget*/ 4, /*state*/ 0)
        .unwrap()
        .unwrap();
    assert_eq!(
        (decision.action, decision.cost_units),
        (GenerationActionV1::Refine(0), 1)
    );
    assert!((decision.value - 0.6).abs() < 1e-12);
    assert_eq!(
        solution
            .decision(/*steps*/ 1, /*budget*/ 4, /*state*/ 0)
            .unwrap(),
        None
    );
    assert_eq!(
        solution
            .decision(/*steps*/ 2, /*budget*/ 3, /*state*/ 0)
            .unwrap(),
        None
    );
    assert_eq!(
        solution
            .decision(/*steps*/ 0, /*budget*/ 2, /*state*/ 2)
            .unwrap(),
        Some(GenerationActionValueV1 {
            action: GenerationActionV1::Emit,
            value: 0.8,
            cost_units: 2
        })
    );
    assert_eq!(
        solution.decision(/*steps*/ 3, /*budget*/ 4, /*state*/ 0),
        Err(GenerationControlError::InvalidQuery)
    );
}

#[test]
fn unaffordable_current_emission_does_not_hide_cheaper_future_completion() {
    let mut model = chain();
    model.states[0].emission = Some(GenerationEmissionV1 {
        utility: 0.9,
        cost_units: 5,
    });
    let solution = solve_generation_completion_v1(model).unwrap();
    let actions = solution
        .action_values(/*steps*/ 2, /*budget*/ 4, /*state*/ 0)
        .unwrap();
    assert_eq!(actions.len(), 1);
    assert_eq!(actions[0].action, GenerationActionV1::Refine(0));
    assert!((actions[0].value - 0.6).abs() < 1e-12);
}

#[test]
fn rare_dead_end_and_incomplete_cycle_are_infeasible() {
    let mut model = chain();
    model.states[1].refinements = vec![edge(/*next_state*/ 1)];
    model.states[0].refinements[0].outcomes = vec![
        GenerationOutcomeV1 {
            probability: 0.999,
            next_state: 2,
        },
        GenerationOutcomeV1 {
            probability: 0.001,
            next_state: 1,
        },
    ];
    let solution = solve_generation_completion_v1(model).unwrap();
    for state in 0..2 {
        assert_eq!(
            solution.decision(/*steps*/ 2, /*budget*/ 4, state).unwrap(),
            None
        );
    }
}

// Enumerate complete contingent policy trees, then their terminal payout laws.
// There is no Bellman maximization, value table, or shared CE helper in this oracle.
fn policies(
    model: &GenerationCompletionModelV1,
    steps: u16,
    budget: u32,
    state: usize,
) -> Vec<Vec<(f64, f64)>> {
    let current = &model.states[state];
    let mut result = Vec::new();
    if let Some(emission) = current.emission
        && emission.cost_units <= budget
    {
        result.push(vec![(1.0, emission.utility)]);
    }
    if steps == 0 {
        return result;
    }
    for refinement in &current.refinements {
        let Some(remaining) = budget.checked_sub(refinement.cost_units) else {
            continue;
        };
        let mut products: Vec<Vec<(f64, f64)>> = vec![vec![]];
        let mass: f64 = refinement
            .outcomes
            .iter()
            .map(|outcome| outcome.probability)
            .sum();
        for outcome in &refinement.outcomes {
            let children = policies(model, steps - 1, remaining, outcome.next_state);
            let mut expanded = Vec::new();
            for prefix in &products {
                for child in &children {
                    let mut law = prefix.clone();
                    law.extend(child.iter().map(|(probability, value)| {
                        (
                            probability * outcome.probability / mass,
                            value - refinement.utility_charge,
                        )
                    }));
                    expanded.push(law);
                }
            }
            products = expanded;
        }
        result.extend(products);
    }
    result
}

#[test]
fn finite_solver_matches_exhaustive_contingent_policy_trees() {
    let mut model = chain();
    model.states[1].emission = Some(GenerationEmissionV1 {
        utility: -0.2,
        cost_units: 2,
    });
    model.states.push(GenerationCompletionStateV1 {
        emission: Some(GenerationEmissionV1 {
            utility: -0.4,
            cost_units: 1,
        }),
        refinements: vec![edge(/*next_state*/ 2)],
    });
    model.states[0].refinements[0].outcomes = vec![
        GenerationOutcomeV1 {
            probability: 0.25,
            next_state: 1,
        },
        GenerationOutcomeV1 {
            probability: 0.75,
            next_state: 3,
        },
    ];
    model.states[0].refinements.push(edge(/*next_state*/ 2));
    model.states[0].refinements[1].cost_units = 3;
    model.horizon = 3;
    model.budget_units = 6;
    for utility in [
        GenerationUtilityV1::ExpectedValue,
        GenerationUtilityV1::Entropic { risk_aversion: 0.5 },
        GenerationUtilityV1::Entropic { risk_aversion: 3.0 },
    ] {
        model.utility = utility;
        let solution = solve_generation_completion_v1(model.clone()).unwrap();
        for steps in 0..=model.horizon {
            for budget in 0..=model.budget_units {
                for state in 0..model.states.len() {
                    let laws = policies(&model, steps, budget, state);
                    let expected = laws
                        .iter()
                        .map(|law| match utility {
                            GenerationUtilityV1::ExpectedValue => {
                                law.iter().map(|(p, v)| p * v).sum()
                            }
                            GenerationUtilityV1::Entropic { risk_aversion } => {
                                -law.iter()
                                    .map(|(p, v)| p * (-risk_aversion * v).exp())
                                    .sum::<f64>()
                                    .ln()
                                    / risk_aversion
                            }
                        })
                        .reduce(f64::max);
                    let actual = solution.decision(steps, budget, state).unwrap();
                    match (expected, actual) {
                        (None, None) => {}
                        (Some(expected), Some(actual)) => assert!(
                            (expected - actual.value).abs() < 1e-12,
                            "steps={steps} budget={budget} state={state}"
                        ),
                        other => panic!("completion feasibility differs: {other:?}"),
                    }
                }
            }
        }
    }
}

#[test]
fn invalid_inputs_fail_before_building_a_table() {
    let mut model = chain();
    model.states[0].refinements[0].cost_units = 0;
    assert!(matches!(
        solve_generation_completion_v1(model),
        Err(GenerationControlError::InvalidTransition)
    ));
    let mut model = chain();
    model.states[0].refinements[0].outcomes[0].next_state = usize::MAX;
    assert!(matches!(
        solve_generation_completion_v1(model),
        Err(GenerationControlError::InvalidTransition)
    ));
    let mut model = chain();
    model.states[0].refinements[0].outcomes[0].probability = f64::NAN;
    assert!(matches!(
        solve_generation_completion_v1(model),
        Err(GenerationControlError::InvalidTransition)
    ));
    let mut model = chain();
    model.states.push(model.states[2].clone());
    model.horizon = 32;
    model.budget_units = 4096;
    assert!(matches!(
        solve_generation_completion_v1(model),
        Err(GenerationControlError::WorkLimit)
    ));
}
