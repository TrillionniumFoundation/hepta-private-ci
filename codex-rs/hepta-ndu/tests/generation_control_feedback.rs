use std::error::Error;

use codex_hepta_ndu::FeedbackActionV1;
use codex_hepta_ndu::FeedbackActionValueV1;
use codex_hepta_ndu::FeedbackDecisionV1;
use codex_hepta_ndu::FeedbackGenerationConfigV1;
use codex_hepta_ndu::FeedbackGenerationError;
use codex_hepta_ndu::FeedbackGenerationSessionV1;
use codex_hepta_ndu::FeedbackPhaseV1;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationControlModelV1;
use codex_hepta_ndu::GenerationOutcomeV1;
use codex_hepta_ndu::GenerationRefinementV1;
use codex_hepta_ndu::GenerationStateV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_ndu::solve_generation_control_v1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

/// Exercise actual public solver/owner integration. The deterministic byte
/// observations below are test feedback, not evidence of neural model execution.
#[test]
fn solved_complementary_refinements_charge_before_feedback_and_seal_joint_outputs()
-> Result<(), Box<dyn Error>> {
    let solution = solve_generation_control_v1(GenerationControlModelV1 {
        states: vec![
            GenerationStateV1 {
                emit_utility: 0.2,
                emit_units: 10,
                refinements: vec![GenerationRefinementV1 {
                    cost_units: 6,
                    utility_charge: 0.05,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: 1,
                    }],
                }],
            },
            GenerationStateV1 {
                emit_utility: 0.15,
                emit_units: 10,
                refinements: vec![GenerationRefinementV1 {
                    cost_units: 6,
                    utility_charge: 0.05,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: 2,
                    }],
                }],
            },
            GenerationStateV1 {
                emit_utility: 0.9,
                emit_units: 10,
                refinements: Vec::new(),
            },
        ],
        budget_units: 22,
        horizon: 2,
        utility: GenerationUtilityV1::ExpectedValue,
    })?;
    let mut owner = FeedbackGenerationSessionV1::new(FeedbackGenerationConfigV1 {
        session_id: 7,
        budget_macs: 22,
        emit_macs: 10,
        refine_macs: 6,
        max_refinements: 2,
        portfolio_index: 0,
        latent_digest: Digest32::of_bytes(b"test initialization"),
    })?;

    let myopic = solution
        .decision(/*steps*/ 1, /*budget*/ 22, /*state*/ 0)?
        .ok_or("missing one-step decision")?;
    assert_eq!(myopic.action, GenerationActionV1::Emit);

    for (state, steps, expected_remaining, expected_value) in [(0, 2, 16, 0.8), (1, 1, 10, 0.85)] {
        let snapshot = owner.snapshot();
        let values = solution.action_values(steps, owner.remaining_macs().try_into()?, state)?;
        let actions: Vec<FeedbackActionValueV1> = values
            .into_iter()
            .map(|candidate| FeedbackActionValueV1 {
                action: match candidate.action {
                    GenerationActionV1::Emit => FeedbackActionV1::Emit,
                    GenerationActionV1::Refine(index) => {
                        // This owner contract has one fixed-cost refinement.
                        assert_eq!(index, 0);
                        FeedbackActionV1::Refine
                    }
                },
                value: candidate.value,
                cost_macs: u64::from(candidate.cost_units),
            })
            .collect();
        let decision = owner.choose(snapshot, &actions)?;
        assert_eq!(decision.action, FeedbackActionV1::Refine);
        assert!((decision.value - expected_value).abs() < 1e-12);
        assert_eq!(decision.remaining_macs, expected_remaining);
        assert_eq!(owner.remaining_macs(), expected_remaining);
        assert_eq!(owner.phase(), FeedbackPhaseV1::AwaitRefinement);
        assert_eq!(
            owner.choose(snapshot, &actions),
            Err(FeedbackGenerationError::PendingExecution)
        );

        let mut observed = owner.snapshot();
        observed.latent_digest =
            Digest32::of_bytes(format!("actual test feedback for state {state}").as_bytes());
        owner.confirm_refinement(observed)?;
        assert_eq!(owner.phase(), FeedbackPhaseV1::Ready);
        assert_eq!(
            owner.choose(snapshot, &actions),
            Err(FeedbackGenerationError::SnapshotMismatch)
        );
    }

    let emit = solution
        .decision(/*steps*/ 0, /*budget*/ 10, /*state*/ 2)?
        .ok_or("missing final emission")?;
    assert_eq!(emit.action, GenerationActionV1::Emit);
    let actions = [FeedbackActionValueV1 {
        action: FeedbackActionV1::Emit,
        value: emit.value,
        cost_macs: u64::from(emit.cost_units),
    }];
    let decision = owner.choose(owner.snapshot(), &actions)?;
    assert_eq!(
        decision,
        FeedbackDecisionV1 {
            action: FeedbackActionV1::Emit,
            value: 0.9,
            version: 3,
            depth: 2,
            remaining_macs: 0,
        }
    );
    let outputs = [
        Digest32::of_bytes(b"test text output"),
        Digest32::of_bytes(b"test audio output"),
        Digest32::of_bytes(b"test image output"),
        Digest32::of_bytes(b"test video output"),
    ];
    owner.confirm_emission(/*session_id*/ 7, /*version*/ 3, outputs)?;
    assert_eq!(owner.phase(), FeedbackPhaseV1::Sealed);
    assert_eq!(owner.remaining_macs(), 0);
    assert_eq!(owner.output_digests(), Some(outputs));
    assert_eq!(
        owner.choose(owner.snapshot(), &actions),
        Err(FeedbackGenerationError::Sealed)
    );
    Ok(())
}

/// This bridge covers one fixed-cost refinement and a fixed emit cost only.
/// The owner retains its improvement margin; the reference keeps strict `>`.
#[test]
fn near_tie_preserves_owner_margin_with_bounded_one_step_value_loss() -> Result<(), Box<dyn Error>>
{
    let mut states: Vec<_> = [0.0, 0.5e-12]
        .into_iter()
        .map(|emit_utility| GenerationStateV1 {
            emit_utility,
            emit_units: 1,
            refinements: Vec::new(),
        })
        .collect();
    states[0].refinements.push(GenerationRefinementV1 {
        cost_units: 1,
        utility_charge: 0.0,
        outcomes: vec![GenerationOutcomeV1 {
            probability: 1.0,
            next_state: 1,
        }],
    });
    let solution = solve_generation_control_v1(GenerationControlModelV1 {
        states,
        budget_units: 2,
        horizon: 1,
        utility: GenerationUtilityV1::ExpectedValue,
    })?;
    let reference = solution
        .decision(/*steps*/ 1, /*budget*/ 2, /*state*/ 0)?
        .ok_or("no reference decision")?;
    let mut owner = FeedbackGenerationSessionV1::new(FeedbackGenerationConfigV1 {
        session_id: 8,
        budget_macs: 2,
        emit_macs: 1,
        refine_macs: 1,
        max_refinements: 1,
        portfolio_index: 0,
        latent_digest: Digest32::of_bytes(b"near-tie test state"),
    })?;
    let actions: Vec<_> = solution
        .action_values(/*steps*/ 1, /*budget*/ 2, /*state*/ 0)?
        .into_iter()
        .map(|value| FeedbackActionValueV1 {
            action: match value.action {
                GenerationActionV1::Emit => FeedbackActionV1::Emit,
                GenerationActionV1::Refine(index) => {
                    assert_eq!(index, 0);
                    FeedbackActionV1::Refine
                }
            },
            value: value.value,
            cost_macs: u64::from(value.cost_units),
        })
        .collect();
    let observed = owner.choose(owner.snapshot(), &actions)?;
    assert_eq!(reference.action, GenerationActionV1::Refine(0));
    assert_eq!(observed.action, FeedbackActionV1::Emit);
    let value_loss = reference.value - observed.value;
    assert!(value_loss > 0.0 && value_loss <= 1e-12);
    assert_eq!(
        (owner.phase(), owner.remaining_macs()),
        (FeedbackPhaseV1::AwaitOutputs, 1)
    );
    Ok(())
}
