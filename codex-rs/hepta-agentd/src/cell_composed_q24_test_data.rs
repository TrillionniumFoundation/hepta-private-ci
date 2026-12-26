//! Original pure Q24 test values, without CURRENT, Root or signer custody.
//! The exact first two coordinator receipts are structural fixtures only.

use super::*;

pub(crate) fn config() -> anyhow::Result<CellGenerationConfigV2> {
    let manifest = CellBackendManifestV2 {
        profile: "generation-update-file-test".into(),
        source_digest: [1; 32],
        bundle_digest: [2; 32],
        encoder: Some([3; 32]),
        head: None,
        memory: None,
        world_model: None,
        decoder: None,
        runtime_digest: [4; 32],
        device_digest: [5; 32],
        input_schema: [6; 32],
        state_schema: [7; 32],
        output_schema: [8; 32],
        learning: CellLearningBindingV2::Frozen { weights: [9; 32] },
        evolution: CellEvolutionBindingV2 {
            structure: [10; 32],
            lineage: [11; 32],
            source_dependencies: [12; 32],
            adoption_receipt: [13; 32],
        },
        max_input_bytes: 256,
        max_state_bytes: 256,
        max_delta_bytes: 256,
        max_prefix_bytes: 1_024,
        max_step_cost_entries: 4,
        max_ack_cost_entries: 4,
    };
    let initial = CellRuntimeSnapshotV2 {
        scope: CellGenerationScopeV2 {
            principal_digest: [14; 32],
            agent_id: "agent".into(),
            cell_id: "cell".into(),
            run_id: "old-run".into(),
        },
        manifest_digest: manifest.digest()?,
        generation: 1,
        writer_epoch: 1,
        revision: 0,
        state: vec![1],
        prefix: Vec::new(),
        stopped: false,
    };
    Ok(CellGenerationConfigV2 {
        manifest,
        initial,
        source_frontier: [15; 32],
        task_digest: [16; 32],
    })
}

pub(super) fn dataset_cut_data(
    config: &CellGenerationConfigV2,
    baseline: CellCompatibilityBundleV1,
) -> anyhow::Result<LearningIterationCoordinatorV1> {
    let scope = &config.initial.scope;
    let request = LearningIterationRequestV1 {
        operation_id: StableId::new("learning-operation")?,
        principal_id: StableId::new(Digest32::from_array(scope.principal_digest).to_string())?,
        agent_id: StableId::new(&scope.agent_id)?,
        cell_id: StableId::new(&scope.cell_id)?,
        source_run_id: StableId::new(&scope.run_id)?,
        completed_task_receipt: d("fixture-completed-task"),
        selected_artifact_digest: baseline.components.base,
        evaluation_profile: d("evaluation"),
        selected_bundle: baseline,
        envelope: IterationEnvelopeV1 {
            envelope_id: StableId::new("learning-envelope")?,
            base_commit: d("commit"),
            base_tree: d("tree"),
            objective_digest: d("objective"),
            grammar_digest: d("grammar"),
            maximum_files: 1,
            maximum_diff_bytes: 128,
            maximum_candidates: 1,
            maximum_parallel_sandboxes: 1,
            expiry_unix_seconds: 100,
        },
        budget: LearningIterationBudgetV1 {
            maximum_dataset_rows: 1,
            maximum_dataset_bytes: 128,
            maximum_training_steps: 1,
            maximum_training_milliseconds: 1,
            maximum_artifact_bytes: 128,
        },
    };
    let completed = request.completed_task_receipt;
    let mut coordinator = LearningIterationCoordinatorV1::new(
        request,
        LearningIterationOwnersV1 {
            evidence_trust_digest: d("fixture-trust"),
            experience: StableId::new("experience")?,
            dataset: StableId::new("dataset")?,
            trainer: StableId::new("trainer")?,
            evaluator: StableId::new("evaluator")?,
            proposal: StableId::new("proposal")?,
            selector: StableId::new("selector")?,
            next_use_observer: StableId::new("observer")?,
        },
    )?;
    for observation in [
        LearningIterationObservationV1::Experience {
            episode_digest: d("episode"),
            completed_task_receipt: completed,
        },
        LearningIterationObservationV1::Dataset {
            snapshot_digest: d("dataset"),
            episode_digest: d("episode"),
            withdrawal_frontier: d("withdrawals"),
            rows: 1,
            bytes: 64,
        },
    ] {
        coordinator.record(
            observed(&coordinator, observation),
            /*now_unix_seconds*/ 20,
        )?;
    }
    Ok(coordinator)
}

pub(crate) fn observed(
    coordinator: &LearningIterationCoordinatorV1,
    observation: LearningIterationObservationV1,
) -> LearningIterationReceiptV1 {
    let snapshot = coordinator.snapshot();
    LearningIterationReceiptV1 {
        operation_id: snapshot.request.operation_id.clone(),
        predecessor: snapshot.head_digest,
        actor_id: snapshot.owners.owner(observation.stage()).clone(),
        evidence_digest: d("fixture-role-attestation"),
        observed_unix_seconds: 20,
        observation,
    }
}
