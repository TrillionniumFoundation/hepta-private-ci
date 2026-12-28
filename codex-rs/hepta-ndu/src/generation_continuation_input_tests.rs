use codex_hepta_types::Digest32;

use super::GenerationContinuationInputError;
use super::GenerationContinuationPayoffsV1;
use super::GenerationContinuationScopeV1;
use super::start_generation_continuation_v1;
use crate::GenerationActionV1;
use crate::GenerationCompletionEvidenceV1;
use crate::GenerationCompletionModelV1;
use crate::GenerationCompletionStateV1;
use crate::GenerationControlError;
use crate::GenerationEmissionV1;
use crate::GenerationExecutionConfigV1;
use crate::GenerationExecutionError;
use crate::GenerationExecutionPhaseV1;
use crate::GenerationExecutionSessionV1;
use crate::GenerationOutcomeV1;
use crate::GenerationRefinementV1;
use crate::GenerationUtilityV1;

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn config() -> GenerationExecutionConfigV1 {
    GenerationExecutionConfigV1 {
        session_id: 17,
        task_digest: digest("fixed-task"),
        validator_digest: digest("caller-validator"),
        initial_state: 0,
        initial_observation_digest: digest("initial-observation"),
    }
}

fn scope(utility: GenerationUtilityV1) -> GenerationContinuationScopeV1 {
    GenerationContinuationScopeV1 {
        objective_digest: digest("same-terminal-utility-minus-charges"),
        utility_unit_digest: digest("one-fixed-utility-unit"),
        physical_profile_digest: digest("two-state-physical-program"),
        value_model_digest: digest("declared-numerical-producer"),
        task_digest: config().task_digest,
        observation_digest: config().initial_observation_digest,
        utility,
    }
}

fn base() -> GenerationCompletionModelV1 {
    GenerationCompletionModelV1 {
        states: vec![
            GenerationCompletionStateV1 {
                emission: Some(GenerationEmissionV1 {
                    utility: 0.25,
                    cost_units: 1,
                }),
                refinements: vec![GenerationRefinementV1 {
                    cost_units: 2,
                    utility_charge: 0.125,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: 1,
                    }],
                }],
            },
            GenerationCompletionStateV1 {
                emission: Some(GenerationEmissionV1 {
                    utility: 0.0,
                    cost_units: 1,
                }),
                refinements: vec![],
            },
        ],
        budget_units: 3,
        horizon: 1,
        utility: GenerationUtilityV1::ExpectedValue,
    }
}

fn payoffs() -> GenerationContinuationPayoffsV1 {
    GenerationContinuationPayoffsV1 {
        scope: scope(GenerationUtilityV1::ExpectedValue),
        terminal_utilities: vec![Some(0.25), Some(0.875)],
        refinement_charges: vec![vec![0.125], vec![]],
    }
}

#[test]
fn continuation_complete_payoffs_change_original_dp_selection() {
    let original = GenerationExecutionSessionV1::new(config(), base()).unwrap();
    std::assert_eq!(
        original.plan(original.snapshot()).unwrap().action,
        GenerationActionV1::Emit
    );
    let (mut owner, receipt) =
        start_generation_continuation_v1(config(), base(), payoffs().scope, payoffs()).unwrap();
    let before = owner.snapshot();
    let planned = owner.plan(before).unwrap();
    std::assert_eq!(planned.action, GenerationActionV1::Refine(0));
    std::assert_eq!(planned.value, 0.75);
    std::assert_eq!(planned.cost_units, 2);
    std::assert_eq!(owner.begin(before).unwrap(), planned);
    std::assert_eq!(owner.snapshot().remaining_units, 1);
    std::assert_eq!(owner.snapshot().remaining_refinements, 0);
    std::assert_eq!(receipt.initial(), before);
    std::assert_eq!(receipt.terminal_values(), 2);
    std::assert_eq!(receipt.refinement_charges(), 1);
    std::assert_ne!(
        receipt.admitted_model_digest(),
        original.observed_path().finite_model_projection_digest()
    );
    std::assert_eq!(
        receipt.admitted_model_digest(),
        owner.observed_path().finite_model_projection_digest()
    );
}

#[test]
fn continuation_forecast_keeps_original_observe_and_completion_gates() {
    let (mut owner, _) =
        start_generation_continuation_v1(config(), base(), payoffs().scope, payoffs()).unwrap();
    let first = owner.begin(owner.snapshot()).unwrap();
    std::assert_eq!(owner.phase(), GenerationExecutionPhaseV1::AwaitRefinement);
    std::assert_eq!(
        owner.plan(owner.snapshot()).unwrap_err(),
        GenerationExecutionError::PendingExecution
    );
    std::assert_eq!(
        owner
            .observe_refinement(first.version, 0, digest("wrong-output"))
            .unwrap_err(),
        GenerationExecutionError::UnsupportedSuccessor
    );
    owner
        .observe_refinement(first.version, 1, digest("real-caller-refinement"))
        .unwrap();
    let emission = owner.begin(owner.snapshot()).unwrap();
    std::assert_eq!(emission.action, GenerationActionV1::Emit);
    std::assert_eq!(owner.phase(), GenerationExecutionPhaseV1::AwaitOutputs);
    std::assert_eq!(owner.completion(), None);
    owner
        .observe_emission(GenerationCompletionEvidenceV1 {
            session_id: config().session_id,
            version: emission.version,
            task_digest: config().task_digest,
            validator_digest: config().validator_digest,
            output_digest: digest("separately-observed-caller-output"),
        })
        .unwrap();
    std::assert_eq!(owner.phase(), GenerationExecutionPhaseV1::Sealed);
    std::assert_eq!(owner.observed_path().events().len(), 4);
}

#[test]
fn continuation_scope_and_fresh_initial_observation_are_required() {
    for field in 0..6 {
        let mut supplied = payoffs();
        match field {
            0 => supplied.scope.objective_digest = digest("changed"),
            1 => supplied.scope.utility_unit_digest = digest("changed"),
            2 => supplied.scope.physical_profile_digest = digest("changed"),
            3 => supplied.scope.value_model_digest = digest("changed"),
            4 => supplied.scope.task_digest = digest("changed"),
            5 => supplied.scope.observation_digest = digest("changed"),
            _ => unreachable!(),
        }
        std::assert_eq!(
            start_generation_continuation_v1(config(), base(), payoffs().scope, supplied)
                .unwrap_err(),
            GenerationContinuationInputError::ScopeMismatch
        );
    }
    let mut stale = config();
    stale.initial_observation_digest = digest("another-current-output");
    std::assert_eq!(
        start_generation_continuation_v1(stale, base(), payoffs().scope, payoffs()).unwrap_err(),
        GenerationContinuationInputError::ScopeMismatch
    );
}

#[test]
fn continuation_complete_ordered_slots_cannot_create_an_emit() {
    let mut missing = payoffs();
    missing.terminal_utilities.pop();
    std::assert_eq!(
        start_generation_continuation_v1(config(), base(), payoffs().scope, missing).unwrap_err(),
        GenerationContinuationInputError::IncompletePayoffs
    );
    let mut extra = payoffs();
    extra.refinement_charges[1].push(0.0);
    std::assert_eq!(
        start_generation_continuation_v1(config(), base(), payoffs().scope, extra).unwrap_err(),
        GenerationContinuationInputError::IncompletePayoffs
    );
    let mut model = base();
    model.states[0].emission = None;
    std::assert_eq!(
        start_generation_continuation_v1(config(), model, payoffs().scope, payoffs()).unwrap_err(),
        GenerationContinuationInputError::IllegalEmissionSlot
    );
}

#[test]
fn continuation_nonfinite_and_out_of_unit_payoffs_reject() {
    for value in [f64::NAN, f64::INFINITY, -1.25, 1.25] {
        let mut supplied = payoffs();
        supplied.terminal_utilities[1] = Some(value);
        std::assert_eq!(
            start_generation_continuation_v1(config(), base(), payoffs().scope, supplied)
                .unwrap_err(),
            GenerationContinuationInputError::InvalidPayoff
        );
    }
    for charge in [f64::NAN, f64::NEG_INFINITY, -0.125, 1.125] {
        let mut supplied = payoffs();
        supplied.refinement_charges[0][0] = charge;
        std::assert_eq!(
            start_generation_continuation_v1(config(), base(), payoffs().scope, supplied)
                .unwrap_err(),
            GenerationContinuationInputError::InvalidPayoff
        );
    }
}

#[test]
fn continuation_original_transition_and_budget_validation_remains() {
    let mut bad_law = base();
    bad_law.states[0].refinements[0].outcomes[0].probability = 0.0;
    std::assert_eq!(
        start_generation_continuation_v1(config(), bad_law, payoffs().scope, payoffs())
            .unwrap_err(),
        GenerationContinuationInputError::Execution(GenerationExecutionError::Model(
            GenerationControlError::InvalidTransition
        ))
    );
    let mut model = base();
    model.budget_units = 1;
    let (owner, _) =
        start_generation_continuation_v1(config(), model, payoffs().scope, payoffs()).unwrap();
    std::assert_eq!(
        owner.plan(owner.snapshot()).unwrap().action,
        GenerationActionV1::Emit
    );
}

#[test]
fn continuation_fixed_entropic_profile_differs_from_mean_of_values() {
    for (utility, expected) in [
        (
            GenerationUtilityV1::ExpectedValue,
            GenerationActionV1::Refine(0),
        ),
        (
            GenerationUtilityV1::Entropic { risk_aversion: 5.0 },
            GenerationActionV1::Emit,
        ),
    ] {
        let mut model = base();
        model.utility = utility;
        model.budget_units = 2;
        model.states[0].refinements[0].cost_units = 1;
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
        model.states.push(model.states[1].clone());
        let supplied = GenerationContinuationPayoffsV1 {
            scope: scope(utility),
            terminal_utilities: vec![Some(0.125), Some(-0.5), Some(1.0)],
            refinement_charges: vec![vec![0.0], vec![], vec![]],
        };
        let (owner, receipt) =
            start_generation_continuation_v1(config(), model, supplied.scope, supplied).unwrap();
        std::assert_eq!(owner.plan(owner.snapshot()).unwrap().action, expected);
        std::assert_eq!(receipt.scope().utility, utility);
    }
    let mut changed = payoffs();
    changed.scope.utility = GenerationUtilityV1::Entropic { risk_aversion: 5.0 };
    std::assert_eq!(
        start_generation_continuation_v1(config(), base(), changed.scope, changed).unwrap_err(),
        GenerationContinuationInputError::ScopeMismatch
    );
}

#[test]
fn continuation_finite_rank_requires_a_real_legal_terminal_slot() {
    let mut model = base();
    for state in &mut model.states {
        state.emission = None;
    }
    model.states[1].refinements = vec![GenerationRefinementV1 {
        cost_units: 1,
        utility_charge: 0.0,
        outcomes: vec![GenerationOutcomeV1 {
            probability: 1.0,
            next_state: 1,
        }],
    }];
    let supplied = GenerationContinuationPayoffsV1 {
        scope: payoffs().scope,
        terminal_utilities: vec![None, None],
        refinement_charges: vec![vec![0.0], vec![0.0]],
    };
    std::assert_eq!(
        start_generation_continuation_v1(config(), model, supplied.scope, supplied).unwrap_err(),
        GenerationContinuationInputError::Execution(GenerationExecutionError::NoFeasibleCompletion)
    );
}
