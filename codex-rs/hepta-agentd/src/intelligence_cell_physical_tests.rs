//! Physical prompt composition uses original owners and fresh bound evidence.
//! The scorer remains a local fixture, not a claim of V3 deployment authority.
use pretty_assertions::assert_eq;

use super::*;
use crate::AgentdCellPolicyStateBindingV2;
use crate::intelligence_product::evaluation_tests::product::product_fixture;
use codex_hepta_intelligence::build_legal_candidates;

#[path = "intelligence_cell_physical_prompt_fixture.rs"]
mod prompt;

struct LegacyStage(Box<dyn AgentdCellStageV1>);

impl AgentdCellStageV1 for LegacyStage {
    fn scope(&self) -> &CellScopeV1 {
        self.0.scope()
    }

    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        self.0.complete(input, template)
    }
}

struct OtherPromptStage(Box<dyn AgentdCellStageV1>);

impl AgentdCellStageV1 for OtherPromptStage {
    fn scope(&self) -> &CellScopeV1 {
        self.0.scope()
    }

    fn complete(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        self.0.complete(input, template)
    }

    fn complete_in_worker_v2(
        &mut self,
        input: &CanonicalPortInputV1,
        template: CalibratedDecisionRequestV1,
        execution: AgentdCellStageExecutionV1,
        _: AgentdCellPolicyStateBindingV2,
    ) -> Result<AgentdCellStageCompletionV1, CanonicalPortFailureV1> {
        // Obtain a real commit and fresh scorer output for a different prompt.
        // Never alter a completion, request or signature after its creation.
        self.0.complete_in_worker_v2(
            input,
            template,
            execution,
            AgentdCellPolicyStateBindingV2::PromptConditioned {
                prompt_stage_digest: digest("another retained prompt"),
            },
        )
    }
}

#[derive(Clone, Copy, Debug)]
enum PhysicalCase {
    OriginalPrompt,
    LegacyStage,
    OtherPrompt,
    ExpiredCutoff,
}

struct LegacyScorer {
    calls: usize,
}

impl AgentdCellScoringPortV1 for LegacyScorer {
    fn score_committed(
        &mut self,
        _: &AgentdCommittedCellFeaturesV1,
        _: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, CanonicalPortFailureV1> {
        self.calls += 1;
        Err(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            evidence_digest: digest("legacy scorer called"),
        })
    }
}

#[test]
fn legacy_scorer_refuses_physical_evidence_without_entering_old_scoring() {
    let value = fixture();
    let directory = authority_test_directory().expect("original owner");
    let mut cell = stage(
        directory.path(),
        &value,
        /*observation*/ 3,
        Arc::new(Mutex::new(ControlState::default())),
        Arc::new(Mutex::new(Vec::new())),
    );
    let completed = cell
        .complete(
            &neural_input(&value),
            value.inputs.intuition_request.clone(),
        )
        .expect("actual original committed features");
    let mut legacy = LegacyScorer { calls: 0 };
    let physical = legacy.score_committed_v2(
        &completed.features,
        value.inputs.intuition_request.clone(),
        AgentdCellPolicyStateBindingV2::PromptConditioned {
            prompt_stage_digest: digest("retained prompt"),
        },
    );
    assert!(matches!(
        physical,
        Err(CanonicalPortFailureV1 {
            class: CanonicalPortFailureClassV1::Rejected,
            ..
        })
    ));
    assert_eq!(legacy.calls, 0);
    let committed = legacy.score_committed_v2(
        &completed.features,
        value.inputs.intuition_request,
        AgentdCellPolicyStateBindingV2::Committed,
    );
    assert!(committed.is_err());
    assert_eq!(legacy.calls, 1);
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn physical_cell_requires_original_prompt_bound_completion_and_cutoff() {
    for case in [
        PhysicalCase::OriginalPrompt,
        PhysicalCase::LegacyStage,
        PhysicalCase::OtherPrompt,
        PhysicalCase::ExpiredCutoff,
    ] {
        let (mut value, _) = signed::signed_fixture();
        value.inputs.signed_evaluation = None;
        let directory = authority_test_directory().expect("private owners");
        let prompt = prompt::delivery(directory.path(), &value.request);
        let prompt_binding = prompt
            .require_stage(
                value.request.snapshot.objective_digest(),
                value.request.snapshot.digest(),
            )
            .expect("original retained prompt binding");
        let legal = build_legal_candidates(value.request.legal_candidates.clone())
            .expect("actual legal candidates");
        let evaluation_binding = AgentdEvaluationBindingV1 {
            run_id: value.request.run_id.clone(),
            objective_digest: value.request.snapshot.objective_digest(),
            snapshot_digest: value.request.snapshot.digest(),
            context_receipt_digest: prompt_binding.context_attachment_digest,
            candidate_set_digest: legal.candidate_set_digest,
            selected_candidate_id: id("action.read"),
        };
        let (trust, product) = product_fixture(
            &evaluation_binding,
            wall_clock_ms().expect("product fixture clock"),
        );
        let expected_qualification = product.qualification.clone();
        let authority = directory.path().join("authority.json");
        write_authority_file(
            &authority,
            &value.owners,
            value.request.snapshot.revocation_frontier_digest(),
        );
        let runner = fixture_runner(authority, authority_verifier())
            .expect("original authority runner")
            .with_evaluation_trust(trust)
            .expect("independent product evaluator");
        let record = live_record(&value);
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(&record)
            .expect("original durable RunStart");
        let entered = crate::intelligence_run_start::wall_clock_micros().expect("clock");
        let writer = Arc::new(
            std::fs::File::create(directory.path().join("writer")).expect("retained writer"),
        );
        let context = crate::AgentdIntelligenceInvocationContextV1::from_window(
            record.clone(),
            original,
            entered,
            Instant::now() + Duration::from_secs(30),
            Some(Arc::clone(&writer)),
        )
        .expect("original physical provider window");
        let control = Arc::new(Mutex::new(ControlState::default()));
        let checkpoints = Arc::new(Mutex::new(Vec::new()));
        let cell = stage(
            directory.path(),
            &value,
            /*observation*/ 3,
            Arc::clone(&control),
            Arc::clone(&checkpoints),
        );
        let cell: Box<dyn AgentdCellStageV1> = match case {
            PhysicalCase::LegacyStage => Box::new(LegacyStage(cell)),
            PhysicalCase::OtherPrompt => Box::new(OtherPromptStage(cell)),
            PhysicalCase::OriginalPrompt | PhysicalCase::ExpiredCutoff => cell,
        };
        let expected_scopes = crate::AgentdCanonicalCellScopesV1::Single(cell.scope().clone());
        let cutoff = match case {
            PhysicalCase::ExpiredCutoff => Instant::now(),
            _ => context.deadline(),
        };
        let completed = runner
            .prepare_product_qualified_cell_for_run_start(
                &record,
                value.request,
                value.inputs,
                product,
                Some(prompt),
                &context,
                cutoff,
                CellPreparationV1 {
                    stage: crate::AgentdCanonicalCellStageV3::Single(
                        crate::AgentdCanonicalCellStageV2::Sparse(cell),
                    ),
                    expected_scopes,
                    selected_evaluation: None,
                    predecision: Some(crate::intelligence_product::CellPredecisionV1 {
                        capture: None,
                        prediction: None,
                        context: context.clone(),
                        deadline: cutoff,
                    }),
                },
            )
            .await;
        match case {
            PhysicalCase::OriginalPrompt => {
                let completed = completed.expect("actual Cell and physical prompt compose");
                assert_eq!(
                    completed.policy.request.state_digest,
                    crate::prompt_conditioned_state_digest_v1(
                        completed.policy.product.scoring.feature_snapshot_digest,
                        prompt_binding.prompt_stage_digest,
                    ),
                );
                assert!(completed.observation.is_some());
                let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = completed.outcome else {
                    panic!("Cell and actual qualified physical context must reach Ready");
                };
                assert_eq!(
                    prepared.consumed_product_qualification(),
                    Some(&expected_qualification),
                );
                assert_eq!(
                    prepared.envelope.context_receipt_digest,
                    prompt_binding.context_attachment_digest,
                );
                prepared
                    .require_run_start(&record)
                    .expect("same original RunStart");
                assert!(!prepared.envelope.authority.grants_any());
            }
            _ => assert!(
                matches!(completed, Err(crate::AgentdError::Protocol(_))),
                "{case:?} must not fall back to a supplied sparse policy",
            ),
        }
        let expected_executions = match case {
            PhysicalCase::OriginalPrompt | PhysicalCase::OtherPrompt => 1,
            PhysicalCase::LegacyStage | PhysicalCase::ExpiredCutoff => 0,
        };
        assert_eq!(
            control.lock().expect("control").executions,
            expected_executions
        );
        assert_eq!(
            checkpoints.lock().expect("checkpoints").len(),
            expected_executions
        );
        context
            .require_record(&record)
            .expect("provider window stays live");
    }
}
