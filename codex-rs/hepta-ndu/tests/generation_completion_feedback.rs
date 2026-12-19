use codex_hepta_ndu::FeedbackActionV1;
use codex_hepta_ndu::FeedbackActionValueV1;
use codex_hepta_ndu::FeedbackCompletionError;
use codex_hepta_ndu::FeedbackCompletionV1;
use codex_hepta_ndu::FeedbackGenerationConfigV1;
use codex_hepta_ndu::FeedbackGenerationError;
use codex_hepta_ndu::FeedbackGenerationSessionV1;
use codex_hepta_ndu::FeedbackPhaseV1;
use codex_hepta_ndu::FeedbackSnapshotV1;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionModelV1;
use codex_hepta_ndu::GenerationCompletionStateV1;
use codex_hepta_ndu::GenerationEmissionV1;
use codex_hepta_ndu::GenerationOutcomeV1;
use codex_hepta_ndu::GenerationRefinementV1;
use codex_hepta_ndu::GenerationUtilityV1;
use codex_hepta_ndu::solve_generation_completion_v1;
use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

fn session(
    max_refinements: u16,
    budget_macs: u64,
) -> Result<FeedbackGenerationSessionV1, FeedbackGenerationError> {
    FeedbackGenerationSessionV1::new(FeedbackGenerationConfigV1 {
        session_id: 7,
        budget_macs,
        emit_macs: 2,
        refine_macs: 1,
        max_refinements,
        portfolio_index: 0,
        latent_digest: Digest32::of_bytes(b"initial latent"),
    })
}

#[test]
fn incomplete_outputs_follow_negative_continuation_and_fresh_feedback()
-> Result<(), Box<dyn std::error::Error>> {
    let mut model = GenerationCompletionModelV1 {
        states: vec![],
        budget_units: 4,
        horizon: 2,
        utility: GenerationUtilityV1::ExpectedValue,
    };
    for state in 0..3 {
        model.states.push(GenerationCompletionStateV1 {
            emission: (state == 2).then_some(GenerationEmissionV1 {
                utility: -0.25,
                cost_units: 2,
            }),
            refinements: if state < 2 {
                vec![GenerationRefinementV1 {
                    cost_units: 1,
                    utility_charge: 0.1,
                    outcomes: vec![GenerationOutcomeV1 {
                        probability: 1.0,
                        next_state: state + 1,
                    }],
                }]
            } else {
                vec![]
            },
        });
    }
    let solution = solve_generation_completion_v1(model)?;
    let mut owner = session(/*max_refinements*/ 2, /*budget_macs*/ 4)?;
    for state in 0..3 {
        let actions: Vec<_> = solution
            .action_values(2 - state as u16, owner.remaining_macs() as u32, state)?
            .into_iter()
            .map(|entry| FeedbackActionValueV1 {
                action: match entry.action {
                    GenerationActionV1::Emit => FeedbackActionV1::Emit,
                    GenerationActionV1::Refine(0) => FeedbackActionV1::Refine,
                    GenerationActionV1::Refine(_) => panic!("fixture has one refinement"),
                },
                value: entry.value,
                cost_macs: u64::from(entry.cost_units),
            })
            .collect();
        let completion = if state < 2 {
            FeedbackCompletionV1::Incomplete
        } else {
            FeedbackCompletionV1::Emittable
        };
        let decision = owner
            .choose_with_completion(owner.snapshot(), completion, &actions)?;
        assert!(decision.value < 0.0);
        assert_eq!(owner.output_digests(), None);
        if state < 2 {
            assert_eq!(decision.action, FeedbackActionV1::Refine);
            assert_eq!(
                owner.choose_with_completion(owner.snapshot(), completion, &actions),
                Err(FeedbackCompletionError::Owner(
                    FeedbackGenerationError::PendingExecution
                ))
            );
            let next = FeedbackSnapshotV1 {
                latent_digest: Digest32::of_bytes(&[state as u8 + 1]),
                ..owner.snapshot()
            };
            owner.confirm_refinement(next)?;
        } else {
            assert_eq!(decision.action, FeedbackActionV1::Emit);
            assert_eq!(owner.phase(), FeedbackPhaseV1::AwaitOutputs);
            let media: [&[u8]; 4] = [b"text", b"wave", b"jpeg", b"mpeg"];
            let outputs = media.map(Digest32::of_bytes);
            owner
                .confirm_emission(/*session_id*/ 7, decision.version, outputs)?;
            assert_eq!(owner.output_digests(), Some(outputs));
        }
    }
    assert_eq!(
        (owner.phase(), owner.remaining_macs()),
        (FeedbackPhaseV1::Sealed, 0)
    );
    Ok(())
}

#[test]
fn invalid_emission_and_legacy_refine_only_reject_without_spending()
-> Result<(), Box<dyn std::error::Error>> {
    let mut owner = session(/*max_refinements*/ 2, /*budget_macs*/ 4)?;
    let before = (
        owner.snapshot(),
        owner.phase(),
        owner.remaining_macs(),
        owner.output_digests(),
    );
    let emit = FeedbackActionValueV1 {
        action: FeedbackActionV1::Emit,
        value: 1.0,
        cost_macs: 2,
    };
    assert_eq!(
        owner.choose_with_completion(owner.snapshot(), FeedbackCompletionV1::Incomplete, &[emit]),
        Err(FeedbackCompletionError::Owner(
            FeedbackGenerationError::InvalidTable
        ))
    );
    let refine = FeedbackActionValueV1 {
        action: FeedbackActionV1::Refine,
        value: -0.5,
        cost_macs: 1,
    };
    assert_eq!(
        owner.choose(owner.snapshot(), &[refine]),
        Err(FeedbackGenerationError::InvalidTable)
    );
    assert_eq!(
        (
            owner.snapshot(),
            owner.phase(),
            owner.remaining_macs(),
            owner.output_digests()
        ),
        before
    );
    Ok(())
}

#[test]
fn incomplete_budget_or_depth_exhaustion_never_becomes_emission()
-> Result<(), Box<dyn std::error::Error>> {
    for (depth, budget) in [(0, 4), (2, 2)] {
        let mut owner = session(depth, budget)?;
        let before = (
            owner.snapshot(),
            owner.phase(),
            owner.remaining_macs(),
            owner.output_digests(),
        );
        let refine = FeedbackActionValueV1 {
            action: FeedbackActionV1::Refine,
            value: -0.5,
            cost_macs: 1,
        };
        assert_eq!(
            owner.choose_with_completion(
                owner.snapshot(),
                FeedbackCompletionV1::Incomplete,
                &[refine]
            ),
            Err(FeedbackCompletionError::NoFeasibleRefinement)
        );
        assert_eq!(
            (
                owner.snapshot(),
                owner.phase(),
                owner.remaining_macs(),
                owner.output_digests()
            ),
            before
        );
    }
    Ok(())
}
