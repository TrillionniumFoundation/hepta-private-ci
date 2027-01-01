use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionEvidenceV1;
use codex_hepta_ndu::GenerationCompletionModelV1;
use codex_hepta_ndu::GenerationCompletionStateV1;
use codex_hepta_ndu::GenerationControlError;
use codex_hepta_ndu::GenerationEmissionV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionError;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationExecutionSessionV1;
use codex_hepta_ndu::GenerationExecutionStopV1;
use codex_hepta_ndu::GenerationOutcomeV1;
use codex_hepta_ndu::GenerationRefinementV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn config() -> GenerationExecutionConfigV1 {
    GenerationExecutionConfigV1 {
        session_id: 7,
        task_digest: Digest32::of_bytes(b"task"),
        validator_digest: Digest32::of_bytes(b"validator"),
        initial_state: 0,
        initial_observation_digest: Digest32::of_bytes(b"initial"),
    }
}

fn model() -> GenerationCompletionModelV1 {
    let refine = |cost_units, successors: &[(f64, usize)]| GenerationRefinementV1 {
        cost_units,
        utility_charge: 0.0,
        outcomes: successors
            .iter()
            .map(|&(probability, next_state)| GenerationOutcomeV1 {
                probability,
                next_state,
            })
            .collect(),
    };
    let emit = |utility| GenerationCompletionStateV1 {
        emission: Some(GenerationEmissionV1 {
            utility,
            cost_units: 1,
        }),
        refinements: vec![],
    };
    GenerationCompletionModelV1 {
        states: vec![
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![
                    refine(/*cost_units*/ 1, &[(1.0, 3)]),
                    refine(/*cost_units*/ 2, &[(0.5, 1), (0.5, 2)]),
                ],
            },
            emit(/*utility*/ 0.4),
            GenerationCompletionStateV1 {
                emission: None,
                refinements: vec![refine(/*cost_units*/ 1, &[(1.0, 4)])],
            },
            emit(/*utility*/ 0.2),
            emit(/*utility*/ 0.9),
        ],
        budget_units: 4,
        horizon: 2,
        utility: GenerationUtilityV1::ExpectedValue,
    }
}

fn completion(version: u64) -> GenerationCompletionEvidenceV1 {
    GenerationCompletionEvidenceV1 {
        session_id: config().session_id,
        version,
        task_digest: config().task_digest,
        validator_digest: config().validator_digest,
        output_digest: Digest32::of_bytes(b"validated output bundle"),
    }
}

#[test]
fn exact_action_and_observed_successor_drive_the_next_dispatch()
-> Result<(), Box<dyn std::error::Error>> {
    for next_state in [1, 2] {
        let mut owner = GenerationExecutionSessionV1::new(config(), model())?;
        let initial = owner.snapshot();
        let planned = owner.plan(initial)?;
        assert_eq!(
            (planned.action, planned.cost_units),
            (GenerationActionV1::Refine(1), 2)
        );
        assert_eq!(owner.snapshot(), initial);
        assert_eq!(owner.begin(initial)?, planned);
        assert_eq!(
            owner.plan(owner.snapshot()),
            Err(GenerationExecutionError::PendingExecution)
        );
        owner.observe_refinement(
            planned.version,
            next_state,
            Digest32::of_bytes(b"first result"),
        )?;
        assert_eq!(
            owner.plan(initial),
            Err(GenerationExecutionError::SnapshotMismatch)
        );
        let next = owner.begin(owner.snapshot())?;
        let emitted = if next_state == 1 {
            assert_eq!(next.action, GenerationActionV1::Emit);
            next
        } else {
            assert_eq!(next.action, GenerationActionV1::Refine(0));
            owner.observe_refinement(
                next.version,
                /*next_state*/ 4,
                Digest32::of_bytes(b"second result"),
            )?;
            owner.begin(owner.snapshot())?
        };
        assert_eq!(emitted.action, GenerationActionV1::Emit);
        owner.observe_emission(completion(emitted.version))?;
        assert_eq!(
            (owner.phase(), owner.completion()),
            (
                GenerationExecutionPhaseV1::Sealed,
                Some(completion(emitted.version))
            )
        );
        assert_eq!(owner.snapshot().remaining_units, u32::from(next_state == 1));
        assert_eq!(
            owner.plan(owner.snapshot()),
            Err(GenerationExecutionError::Sealed)
        );
    }
    Ok(())
}

#[test]
fn unsupported_feedback_and_wrong_completion_binding_do_not_unlock_session()
-> Result<(), Box<dyn std::error::Error>> {
    let mut owner = GenerationExecutionSessionV1::new(config(), model())?;
    let first = owner.begin(owner.snapshot())?;
    let pending = owner.snapshot();
    assert_eq!(
        owner.observe_refinement(
            first.version,
            /*next_state*/ 3,
            Digest32::of_bytes(b"wrong branch")
        ),
        Err(GenerationExecutionError::UnsupportedSuccessor)
    );
    assert_eq!(
        owner.observe_refinement(
            /*version*/ 0,
            /*next_state*/ 1,
            Digest32::of_bytes(b"stale")
        ),
        Err(GenerationExecutionError::SnapshotMismatch)
    );
    assert_eq!(
        (owner.snapshot(), owner.phase()),
        (pending, GenerationExecutionPhaseV1::AwaitRefinement)
    );
    owner.observe_refinement(
        first.version,
        /*next_state*/ 1,
        Digest32::of_bytes(b"accepted branch"),
    )?;
    let emitted = owner.begin(owner.snapshot())?;
    let evidence = completion(emitted.version);
    assert_eq!(
        owner.observe_emission(GenerationCompletionEvidenceV1 {
            session_id: evidence.session_id + 1,
            ..evidence
        }),
        Err(GenerationExecutionError::SnapshotMismatch)
    );
    for bad in [
        GenerationCompletionEvidenceV1 {
            task_digest: Digest32::of_bytes(b"other task"),
            ..evidence
        },
        GenerationCompletionEvidenceV1 {
            validator_digest: Digest32::of_bytes(b"other validator"),
            ..evidence
        },
    ] {
        assert_eq!(
            owner.observe_emission(bad),
            Err(GenerationExecutionError::InvalidObservation)
        );
        assert_eq!(
            (owner.phase(), owner.completion()),
            (GenerationExecutionPhaseV1::AwaitOutputs, None)
        );
    }
    owner.observe_emission(evidence)?;
    assert_eq!(owner.completion(), Some(evidence));
    Ok(())
}

#[test]
fn unaffordable_current_emission_can_reach_cheaper_output() -> Result<(), Box<dyn std::error::Error>>
{
    let mut finite = model();
    finite.budget_units = 2;
    finite.states[0].emission = Some(GenerationEmissionV1 {
        utility: 0.8,
        cost_units: 3,
    });
    let mut owner = GenerationExecutionSessionV1::new(config(), finite)?;
    let refine = owner.begin(owner.snapshot())?;
    assert_eq!(
        (refine.action, refine.cost_units),
        (GenerationActionV1::Refine(0), 1)
    );
    owner.observe_refinement(
        refine.version,
        /*next_state*/ 3,
        Digest32::of_bytes(b"cheap output"),
    )?;
    let emit = owner.begin(owner.snapshot())?;
    assert_eq!(
        (
            emit.action,
            emit.cost_units,
            owner.snapshot().remaining_units
        ),
        (GenerationActionV1::Emit, 1, 0)
    );
    owner.observe_emission(completion(emit.version))?;
    Ok(())
}

#[test]
fn failed_or_indeterminate_dispatch_cannot_be_retried_or_refunded()
-> Result<(), Box<dyn std::error::Error>> {
    for reason in [
        GenerationExecutionStopV1::Rejected,
        GenerationExecutionStopV1::Failed,
        GenerationExecutionStopV1::Indeterminate,
    ] {
        let mut owner = GenerationExecutionSessionV1::new(config(), model())?;
        let decision = owner.begin(owner.snapshot())?;
        owner.stop(decision.version, reason)?;
        assert_eq!(
            (
                owner.phase(),
                owner.snapshot().remaining_units,
                owner.completion()
            ),
            (GenerationExecutionPhaseV1::Stopped(reason), 2, None)
        );
        assert_eq!(
            owner.begin(owner.snapshot()),
            Err(GenerationExecutionError::Stopped)
        );
        assert_eq!(
            owner.observe_refinement(
                decision.version,
                /*next_state*/ 1,
                Digest32::of_bytes(b"late")
            ),
            Err(GenerationExecutionError::NoPendingRefinement)
        );
    }
    Ok(())
}

#[test]
fn owner_preserves_solver_ties_and_small_positive_improvements()
-> Result<(), Box<dyn std::error::Error>> {
    for (gain, expected) in [
        (0.0, GenerationActionV1::Emit),
        (1e-13, GenerationActionV1::Refine(0)),
    ] {
        let mut finite = model();
        finite.states[0].emission = Some(GenerationEmissionV1 {
            utility: 0.5,
            cost_units: 1,
        });
        finite.states[0].refinements.truncate(1);
        finite.states[3].emission = Some(GenerationEmissionV1 {
            utility: 0.5 + gain,
            cost_units: 1,
        });
        let owner = GenerationExecutionSessionV1::new(config(), finite)?;
        assert_eq!(owner.plan(owner.snapshot())?.action, expected);
    }
    Ok(())
}

#[test]
fn infeasible_initial_state_is_rejected_before_any_dispatch() {
    let mut finite = model();
    finite.horizon = 0;
    assert!(matches!(
        GenerationExecutionSessionV1::new(config(), finite),
        Err(GenerationExecutionError::NoFeasibleCompletion)
    ));
}

#[test]
fn zero_mass_successor_is_rejected_by_model_admission() {
    let mut finite = model();
    finite.states[0].refinements[1].outcomes = vec![
        GenerationOutcomeV1 {
            probability: 1.0,
            next_state: 1,
        },
        GenerationOutcomeV1 {
            probability: 0.0,
            next_state: 2,
        },
    ];
    assert!(matches!(
        GenerationExecutionSessionV1::new(config(), finite),
        Err(GenerationExecutionError::Model(
            GenerationControlError::InvalidTransition
        ))
    ));
}
