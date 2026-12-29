//! Synthetic owner transitions only: no model backend, decoder, MAC, or full law.
use codex_hepta_types::Digest32;

use crate::GenerationActionV1;
use crate::GenerationCompletionEvidenceV1;
use crate::GenerationCompletionModelV1;
use crate::GenerationCompletionStateV1;
use crate::GenerationEmissionV1;
use crate::GenerationExecutionConfigV1;
use crate::GenerationExecutionError;
use crate::GenerationExecutionPhaseV1;
use crate::GenerationExecutionSessionV1;
use crate::GenerationExecutionStopV1;
use crate::GenerationOutcomeV1;
use crate::GenerationOwnerEventKindV1;
use crate::GenerationOwnerTraceGapV1;
use crate::GenerationRefinementV1;
use crate::GenerationUtilityV1;

fn digest(label: &[u8]) -> Digest32 {
    Digest32::of_bytes(label)
}

fn config() -> GenerationExecutionConfigV1 {
    GenerationExecutionConfigV1 {
        session_id: 1,
        task_digest: digest(b"synthetic-task"),
        validator_digest: digest(b"declared-validator-only"),
        initial_state: 0,
        initial_observation_digest: digest(b"declared-initial-observation"),
    }
}

fn chain(steps: usize) -> GenerationCompletionModelV1 {
    let states = (0..=steps)
        .map(|index| GenerationCompletionStateV1 {
            emission: (index == steps).then_some(GenerationEmissionV1 {
                utility: 0.8,
                cost_units: 1,
            }),
            refinements: if index == steps {
                vec![]
            } else {
                vec![GenerationRefinementV1 {
                    cost_units: 1,
                    utility_charge: 0.0,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: index + 1,
                    }],
                }]
            },
        })
        .collect();
    GenerationCompletionModelV1 {
        states,
        budget_units: steps as u32 + 1,
        horizon: steps as u16,
        utility: GenerationUtilityV1::ExpectedValue,
    }
}

fn evidence(owner: &GenerationExecutionSessionV1) -> GenerationCompletionEvidenceV1 {
    let current = owner.snapshot();
    let original = owner.observed_path().config();
    GenerationCompletionEvidenceV1 {
        session_id: current.session_id,
        version: current.version,
        task_digest: original.task_digest,
        validator_digest: original.validator_digest,
        output_digest: digest(b"caller-output-declaration-not-a-decoder"),
    }
}

#[test]
fn readonly_plan_does_not_fabricate_an_event() {
    let owner = GenerationExecutionSessionV1::new(config(), chain(/*steps*/ 2)).unwrap();
    let initial = owner.snapshot();
    let a = owner.plan(initial).unwrap();
    let b = owner.plan(initial).unwrap();
    assert_eq!(a, b);
    assert_eq!(owner.snapshot(), initial);
    let path = owner.observed_path();
    assert_eq!(path.initial(), initial);
    assert_eq!(path.utility(), GenerationUtilityV1::ExpectedValue);
    assert_eq!(path.tail(), initial);
    assert!(path.events().is_empty());
    assert_eq!(path.spent_modeled_units(), 0);
    assert_eq!(path.caller_completion(), None);
    assert_eq!(path.missing_complete_policy_evidence().len(), 8);
}

#[test]
fn begin_records_the_returned_decision_and_actual_post_state() {
    let mut owner = GenerationExecutionSessionV1::new(config(), chain(/*steps*/ 2)).unwrap();
    let initial = owner.snapshot();
    let returned = owner.begin(initial).unwrap();
    let path = owner.observed_path();
    let event = &path.events()[0];
    assert_eq!(event.before(), initial);
    assert_eq!(event.after(), owner.snapshot());
    assert_eq!(
        event.phase_after(),
        GenerationExecutionPhaseV1::AwaitRefinement
    );
    let GenerationOwnerEventKindV1::Begun(saved) = event.kind() else {
        panic!("begin event expected");
    };
    assert_eq!(saved, returned);
    assert_eq!(saved.value.to_bits(), returned.value.to_bits());
    assert_eq!(path.spent_modeled_units(), returned.cost_units);
    assert_eq!(path.tail().remaining_refinements, 1);
}

#[test]
fn completed_handshake_retains_all_transitions_but_not_decoder_authority() {
    let mut owner = GenerationExecutionSessionV1::new(config(), chain(/*steps*/ 2)).unwrap();
    for next in 1..=2 {
        let d = owner.begin(owner.snapshot()).unwrap();
        assert_eq!(d.action, GenerationActionV1::Refine(0));
        owner
            .observe_refinement(d.version, next, digest(&[next as u8]))
            .unwrap();
    }
    let emit = owner.begin(owner.snapshot()).unwrap();
    assert_eq!(emit.action, GenerationActionV1::Emit);
    let completion = evidence(&owner);
    owner.observe_emission(completion).unwrap();
    let path = owner.observed_path();
    assert_eq!(path.events().len(), 6);
    for pair in path.events().windows(2) {
        assert_eq!(pair[0].after(), pair[1].before());
    }
    assert_eq!(path.phase(), GenerationExecutionPhaseV1::Sealed);
    assert_eq!(path.caller_completion(), Some(completion));
    assert_eq!(path.spent_modeled_units(), 3);
    assert!(
        path.missing_complete_policy_evidence()
            .contains(&GenerationOwnerTraceGapV1::ValidatedDecoderBundle)
    );
    assert!(
        path.missing_complete_policy_evidence()
            .contains(&GenerationOwnerTraceGapV1::ActualPhysicalMacAndPathBudget)
    );
}

#[test]
fn rejected_api_calls_do_not_become_success_events_or_erase_spending() {
    let mut owner = GenerationExecutionSessionV1::new(config(), chain(/*steps*/ 1)).unwrap();
    let mut wrong = owner.snapshot();
    wrong.version = 1;
    assert_eq!(
        owner.begin(wrong),
        Err(GenerationExecutionError::SnapshotMismatch)
    );
    assert!(owner.observed_path().events().is_empty());
    let d = owner.begin(owner.snapshot()).unwrap();
    let charged = owner.snapshot();
    assert_eq!(
        owner.observe_refinement(d.version, /*next_state*/ 99, digest(b"unsupported")),
        Err(GenerationExecutionError::UnsupportedSuccessor)
    );
    assert_eq!(
        owner.observe_refinement(
            d.version + 1,
            /*next_state*/ 1,
            digest(b"wrong-version")
        ),
        Err(GenerationExecutionError::SnapshotMismatch)
    );
    assert_eq!(owner.snapshot(), charged);
    assert_eq!(owner.observed_path().events().len(), 1);
    assert_eq!(owner.observed_path().spent_modeled_units(), 1);
    owner
        .observe_refinement(d.version, /*next_state*/ 1, digest(b"supported"))
        .unwrap();
    owner.begin(owner.snapshot()).unwrap();
    let mut wrong_evidence = evidence(&owner);
    wrong_evidence.task_digest = digest(b"different-task");
    assert_eq!(
        owner.observe_emission(wrong_evidence),
        Err(GenerationExecutionError::InvalidObservation)
    );
    assert_eq!(owner.observed_path().events().len(), 3);
    assert_eq!(
        owner.observed_path().phase(),
        GenerationExecutionPhaseV1::AwaitOutputs
    );
    assert_eq!(owner.observed_path().caller_completion(), None);
}

#[test]
fn indeterminate_stop_preserves_begun_charge_and_has_no_completion() {
    let mut owner = GenerationExecutionSessionV1::new(config(), chain(/*steps*/ 1)).unwrap();
    let d = owner.begin(owner.snapshot()).unwrap();
    let charged = owner.snapshot();
    owner
        .stop(d.version, GenerationExecutionStopV1::Indeterminate)
        .unwrap();
    let path = owner.observed_path();
    assert_eq!(path.events().len(), 2);
    assert_eq!(
        path.events()[1].kind(),
        GenerationOwnerEventKindV1::Stopped(GenerationExecutionStopV1::Indeterminate)
    );
    assert_eq!(path.tail(), charged);
    assert_eq!(path.spent_modeled_units(), 1);
    assert_eq!(path.caller_completion(), None);
    assert_eq!(
        owner.plan(owner.snapshot()),
        Err(GenerationExecutionError::Stopped)
    );
}

#[test]
fn admitted_model_projection_preserves_float_words_and_separates_context() {
    let mut plus = chain(/*steps*/ 0);
    plus.states[0].emission.as_mut().unwrap().utility = 0.0;
    let mut minus = plus.clone();
    minus.states[0].emission.as_mut().unwrap().utility = -0.0;
    let a = GenerationExecutionSessionV1::new(config(), plus.clone()).unwrap();
    let b = GenerationExecutionSessionV1::new(config(), minus).unwrap();
    assert_ne!(
        a.observed_path().finite_model_projection_digest(),
        b.observed_path().finite_model_projection_digest()
    );
    let mut other = config();
    other.session_id = 2;
    other.task_digest = digest(b"another-declared-task");
    let c = GenerationExecutionSessionV1::new(other, plus).unwrap();
    assert_eq!(
        a.observed_path().finite_model_projection_digest(),
        c.observed_path().finite_model_projection_digest()
    );
    assert_ne!(a.observed_path().config(), c.observed_path().config());
}

#[test]
fn maximum_admitted_horizon_has_exactly_66_successful_transitions() {
    let mut owner = GenerationExecutionSessionV1::new(config(), chain(/*steps*/ 32)).unwrap();
    for next in 1..=32 {
        let d = owner.begin(owner.snapshot()).unwrap();
        owner
            .observe_refinement(d.version, next, digest(&[next as u8]))
            .unwrap();
    }
    owner.begin(owner.snapshot()).unwrap();
    owner.observe_emission(evidence(&owner)).unwrap();
    assert_eq!(owner.observed_path().events().len(), 66);
    assert_eq!(owner.observed_path().spent_modeled_units(), 33);
    assert_eq!(owner.observed_path().tail().remaining_units, 0);
    assert_eq!(
        owner.begin(owner.snapshot()),
        Err(GenerationExecutionError::Sealed)
    );
    assert_eq!(owner.observed_path().events().len(), 66);
}

#[test]
fn one_realized_branch_never_becomes_counterfactual_support() {
    let mut model = chain(/*steps*/ 1);
    model.states.push(model.states[1].clone());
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
    let mut owner = GenerationExecutionSessionV1::new(config(), model).unwrap();
    let d = owner.begin(owner.snapshot()).unwrap();
    owner
        .observe_refinement(
            d.version,
            /*next_state*/ 1,
            digest(b"observed-one-branch"),
        )
        .unwrap();
    owner.begin(owner.snapshot()).unwrap();
    owner.observe_emission(evidence(&owner)).unwrap();
    let path = owner.observed_path();
    assert_eq!(path.events().len(), 4);
    assert!(
        path.missing_complete_policy_evidence()
            .contains(&GenerationOwnerTraceGapV1::CompleteCounterfactualJointCountLaw)
    );
    assert!(
        path.missing_complete_policy_evidence()
            .contains(&GenerationOwnerTraceGapV1::AuthenticatedPublicObservationProjection)
    );
}
