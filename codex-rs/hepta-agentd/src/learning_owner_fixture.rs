//! Common synthetic stage outputs for the journal and daemon integration tests.
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value)
        .unwrap_or_else(|err| panic!("invalid learning fixture ID {value:?}: {err}"))
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub(super) fn request() -> LearningIterationRequestV1 {
    LearningIterationRequestV1 {
        operation_id: id("iteration:one"),
        principal_id: id("principal:one"),
        agent_id: id("agent:one"),
        cell_id: id("cell:one"),
        source_run_id: id("run:source"),
        completed_task_receipt: digest("task-receipt"),
        selected_artifact_digest: digest("base"),
        evaluation_profile: digest("evaluation-profile"),
        selected_bundle: CellCompatibilityBundleV1 {
            artifact_id: id("artifact:base"),
            generation: Generation::new(1)
                .unwrap_or_else(|err| panic!("invalid initial fixture generation: {err}")),
            components: CellBundleComponentsV1 {
                base: digest("base"),
                organ_adapter: Some(digest("adapter")),
                cell_adapter: None,
                heads: digest("heads"),
                composition: digest("composition"),
                encoder: digest("encoder"),
                tokenizer: digest("tokenizer"),
                normalizer: digest("normalizer"),
                calibration: digest("calibration"),
                numeric_profile: digest("numeric"),
                output_schema: digest("output"),
                state_schema: digest("state"),
                state_semantics: digest("semantics"),
            },
            training_lineage: None,
            rollback_predecessor: None,
        },
        envelope: IterationEnvelopeV1 {
            envelope_id: id("window:one"),
            base_commit: digest("commit"),
            base_tree: digest("tree"),
            objective_digest: digest("objective"),
            grammar_digest: digest("grammar"),
            maximum_files: 1,
            maximum_diff_bytes: 128,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: 100,
        },
        budget: LearningIterationBudgetV1 {
            maximum_dataset_rows: 10,
            maximum_dataset_bytes: 128,
            maximum_training_steps: 10,
            maximum_training_milliseconds: 100,
            maximum_artifact_bytes: 128,
        },
    }
}

pub(super) fn owners() -> LearningIterationOwnersV1 {
    LearningIterationOwnersV1 {
        evidence_trust_digest: digest("trust"),
        experience: id("owner:experience"),
        dataset: id("owner:dataset"),
        trainer: id("owner:trainer"),
        evaluator: id("owner:evaluator"),
        proposal: id("owner:proposal"),
        selector: id("owner:selector"),
        next_use_observer: id("owner:observer"),
    }
}

pub(super) fn receipt(
    coordinator: &LearningIterationCoordinatorV1,
) -> Result<LearningIterationReceiptV1, Box<dyn std::error::Error + Send + Sync>> {
    let snapshot = coordinator.snapshot();
    let stage = coordinator
        .next_stage()
        .ok_or("completed iteration has no next receipt")?;
    let mut candidate = snapshot.request.selected_bundle.clone();
    candidate.artifact_id = id(&"x".repeat(128));
    candidate.generation = candidate.generation.next()?;
    candidate.components.cell_adapter = Some(digest("trained-adapter"));
    let source_bundle = snapshot.request.selected_bundle.digest()?;
    candidate.training_lineage = Some(CellTrainingLineageV1 {
        source_bundle,
        dataset: digest("dataset"),
        update_rule: digest("rule"),
        evaluation_profile: digest("evaluation-profile"),
    });
    candidate.rollback_predecessor = Some(source_bundle);
    let candidate_bundle = coordinator.candidate().unwrap_or(&candidate).digest()?;
    let observation = match stage {
        LearningIterationStageV1::Experience => LearningIterationObservationV1::Experience {
            episode_digest: digest("episode"),
            completed_task_receipt: snapshot.request.completed_task_receipt,
        },
        LearningIterationStageV1::Dataset => LearningIterationObservationV1::Dataset {
            snapshot_digest: digest("dataset"),
            episode_digest: digest("episode"),
            withdrawal_frontier: digest("withdrawals"),
            rows: 2,
            bytes: 64,
        },
        LearningIterationStageV1::Training => LearningIterationObservationV1::Training {
            candidate: Box::new(candidate),
            steps: 2,
            milliseconds: 10,
            artifact_bytes: 64,
        },
        LearningIterationStageV1::Evaluation => LearningIterationObservationV1::Evaluation {
            candidate_bundle,
            evaluation_profile: digest("evaluation-profile"),
            disposition: LearningEvaluationDispositionV1::Qualified,
        },
        LearningIterationStageV1::Proposal => LearningIterationObservationV1::Proposal {
            candidate_bundle,
            proposal_id: snapshot.request.operation_id.clone(),
            composition_digest: digest("proposal"),
            disposition: LearningProposalDispositionV1::UpdateCandidates,
        },
        LearningIterationStageV1::Selection => LearningIterationObservationV1::Selection {
            candidate_bundle: coordinator
                .next_task_bundle()
                .ok_or("missing fixture selection")?
                .digest()?,
            selection_digest: digest("selection"),
        },
        LearningIterationStageV1::NextUse
            if coordinator.next_task_bundle() == Some(&snapshot.request.selected_bundle) =>
        {
            LearningIterationObservationV1::RetainedModelNextUse {
                retained_bundle: source_bundle,
                state_partition: CellStatePartitionV1 {
                    principal_id: snapshot.request.principal_id.clone(),
                    agent_id: snapshot.request.agent_id.clone(),
                    cell_id: snapshot.request.cell_id.clone(),
                    run_id: id(&"y".repeat(128)),
                },
                checkpoint_digest: digest("checkpoint"),
                selection_digest: digest("selection"),
                committed_step_receipt: digest("step"),
                task_owner_publication: digest("published-same-model-task"),
            }
        }
        LearningIterationStageV1::NextUse => LearningIterationObservationV1::NextUse {
            candidate_bundle: coordinator
                .next_task_bundle()
                .ok_or("missing fixture selection")?
                .digest()?,
            state_partition: CellStatePartitionV1 {
                principal_id: snapshot.request.principal_id.clone(),
                agent_id: snapshot.request.agent_id.clone(),
                cell_id: snapshot.request.cell_id.clone(),
                run_id: id(&"y".repeat(128)),
            },
            checkpoint_digest: digest("checkpoint"),
            selection_digest: digest("selection"),
            committed_step_receipt: digest("step"),
            state_cutover_receipt: digest("state-cutover"),
        },
    };
    Ok(LearningIterationReceiptV1 {
        operation_id: snapshot.request.operation_id.clone(),
        predecessor: snapshot.head_digest,
        actor_id: snapshot.owners.owner(stage).clone(),
        evidence_digest: digest(&format!("{stage:?}")),
        observed_unix_seconds: 10 + snapshot.receipts.len() as u64,
        observation,
    })
}
