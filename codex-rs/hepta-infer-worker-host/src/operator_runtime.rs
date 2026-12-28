//! Explicit local self-imitation attempt. There is no automatic retry/adoption.

use std::path::Path;
use std::sync::Arc;
use std::time::Instant;

use codex_hepta_infer_worker_host::native_app_server::AppServerModelDriver;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnCaptureCapacityV1;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnObservationOwnerV1;
use codex_hepta_infer_worker_host::native_app_server::NativeWorkerConfig;
use codex_hepta_infer_worker_host::production_metrics::open_metrics_bound_native_control_v1;
use codex_hepta_memory::SharedReplayConsumerBudgetV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingBudgetV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingColdRouteV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingStatusV1;
use codex_hepta_neuron::CellScopeV1;
use codex_hepta_neuron::CellUpdateBudgetV1;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::json;
use tokio_util::sync::CancellationToken;

use super::operator_action_sample::NativeActionMemoryIngressV1;
use super::operator_action_sample::NativeCalibratedDatasetV1;
use super::operator_action_sample::OperatorResult;
use super::operator_final_use::OperatorFinalUseIssuerV1;
use super::operator_memory_training::OperatorLearningTargetV1;
use super::operator_memory_training::OperatorTrainingAttemptV1;
use super::operator_memory_training::SingleUserLearningOwnersV1;
use super::operator_memory_training::train_native_action_dataset_v1;
use super::operator_parent_selection::OperatorParentSelectionV1;
use super::operator_parent_selection::OperatorParentSnapshotV1;
use super::operator_parent_selection::SelectedOperatorParentV1;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::read_private_config;
use super::operator_runtime_config::OperatorConfigV1;
use super::operator_runtime_owners::OperatorLearningOwnersV1;
use super::operator_runtime_owners::new_operator_parent;
use super::operator_runtime_owners::operator_clock;
use super::operator_runtime_owners::operator_update_plan;
use super::operator_training_continuation::train_continued_native_action_dataset_v1;

/// Pure input/shape/capacity qualification. No endpoint, authority store, key,
/// capture, provider request or mutable model is created by this path.
pub(crate) fn validate(config_path: &Path) -> OperatorResult<serde_json::Value> {
    let bytes = read_private_config(config_path)?;
    let config: OperatorConfigV1 = serde_json::from_slice(&bytes)?;
    let tasks = config.prepare(&config.native()?)?;
    let (parent, binding, _) = new_operator_parent(&config)?;
    OperatorFinalUseIssuerV1::validate_batch_capacity(&config, &tasks)?;
    let inputs: std::collections::BTreeSet<_> = tasks
        .iter()
        .map(super::operator_action_sample::PreparedCalibratedTaskV1::input_digest)
        .collect();
    Ok(
        json!({"schema":"hepta.operator.input-validation.v1", "status":"valid_structured_inputs",
        "input_origin":config.input_origin, "planned_tasks":tasks.len(), "distinct_q24_inputs":inputs.len(),
        "parent_artifact_sha256":Digest32::of_bytes(&parent.to_bytes()?).to_string(),
        "source_profile_digest":binding.spec.source_profile_digest.to_string(),
        "prepared":tasks.iter().map(|task| (task.request_id().as_str(),
            Digest32::of_bytes(task.prepared_record_bytes()).to_string(), task.input_digest().to_string())).collect::<Vec<_>>(),
        "provider_calls":0,"authority_created":false,"live_endpoint_verified":false,"pouw":false}),
    )
}

pub(crate) async fn execute(config_path: &Path) -> OperatorResult<serde_json::Value> {
    execute_selected(
        config_path,
        /*selection*/ None,
        /*expected_config*/ None,
    )
    .await
}

pub(crate) async fn execute_selected(
    config_path: &Path,
    selection: Option<OperatorParentSelectionV1>,
    expected_config: Option<Digest32>,
) -> OperatorResult<serde_json::Value> {
    let original = read_private_config(config_path)?;
    if expected_config.is_some_and(|expected| Digest32::of_bytes(&original) != expected) {
        return Err("fresh continuation configuration changed before dispatch".into());
    }
    let config: OperatorConfigV1 = serde_json::from_slice(&original)?;
    let native = config.native()?;
    let data = PrivateOperatorDirectoryV1::create(&config.run_root)?;
    data.write_new("original-config.json", &original)?;
    let started = Instant::now();
    let mut attempted = 0;
    let mut paired = 0;
    let mut memory_ingested = 0;
    let result = execute_original(
        &config,
        native,
        &data,
        &original,
        &mut attempted,
        &mut paired,
        &mut memory_ingested,
        selection,
    )
    .await;
    let summary = match &result {
        Ok(value) => value.clone(),
        Err(error) => {
            json!({"schema":"hepta.operator.self-imitation.result.v1", "status":"refused_or_unknown",
            "control_id":config.control_id, "run_id":config.run_id, "planned_tasks":config.tasks.len(),
            "attempted_tasks":attempted, "paired_tasks":paired, "not_attempted_tasks":config.tasks.len()-attempted,
            "memory_ingested_tasks":memory_ingested,
            "error":error.to_string(), "automatic_retry":false, "candidate_adopted":false,
            "independent_usefulness":false, "pouw":false})
        }
    };
    data.write_new("result.json", &serde_json::to_vec(&json!({
        "result":summary, "whole_attempt_elapsed_seconds":started.elapsed().as_secs_f64(),
        "input_origin":config.input_origin, "trust_profile":config.trust_profile,
        "scope":"same-user structured-router qualification; no foundation-model or independent-usefulness claim"
    }))?)?;
    result
}

async fn execute_original(
    config: &OperatorConfigV1,
    native: NativeWorkerConfig,
    data: &PrivateOperatorDirectoryV1,
    original_config: &[u8],
    attempted: &mut usize,
    paired: &mut usize,
    memory_ingested: &mut usize,
    selection: Option<OperatorParentSelectionV1>,
) -> OperatorResult<serde_json::Value> {
    let tasks = config.prepare(&native)?;
    let selected = match &selection {
        Some(selection) => {
            let work = Digest32::of_bytes(original_config);
            let mut owner = SelectedOperatorParentV1::open(
                selection,
                &data.path().join("selected-parent"),
                work,
            )
            .await?;
            let snapshot: OperatorResult<_> = async {
                owner.require_successor(config)?;
                owner.snapshot(work).await
            }
            .await;
            owner.close().await;
            data.write_new("continuation-parent.json", &serde_json::to_vec(selection)?)?;
            Some(snapshot?)
        }
        None => None,
    };
    let producer = selected.as_ref().map(|value| value.producer_id.clone());
    let (parent, binding, plan) = match selected {
        Some(OperatorParentSnapshotV1 {
            artifact, binding, ..
        }) => (artifact, binding, operator_update_plan()),
        None => new_operator_parent(config)?,
    };
    data.write_new("parent-artifact.json", &parent.to_bytes()?)?;
    for (index, task) in tasks.iter().enumerate() {
        data.write_new(
            &format!("prepared-{index:02}.json"),
            task.prepared_record_bytes(),
        )?;
    }
    let custody = PrivateOperatorDirectoryV1::create(&config.custody_root)?;
    custody.write_new("scope.json", &serde_json::to_vec(&json!({
        "schema":"hepta.operator.host-custody.v1", "control_id":config.control_id,
        "run_id":config.run_id, "original_config_sha256":Digest32::of_bytes(original_config).to_string(),
        "separate_custody_is_operator_assertion":true, "whole_host_rollback_protection":false
    }))?)?;
    let clock = operator_clock(config, &custody)?;
    let issuer = Arc::new(OperatorFinalUseIssuerV1::initialize(
        config,
        &tasks,
        data,
        &custody,
        clock.clone(),
    )?);
    let scope = CellScopeV1 {
        agent_id: StableId::new(&config.agent_id)?,
        cell_id: parent.head().cell_id().clone(),
        run_id: StableId::new(&config.run_id)?,
        principal_digest: Digest32::of_bytes(config.control_id.as_bytes()),
    };
    let owners = OperatorLearningOwnersV1::initialize(
        config,
        data,
        &custody,
        clock.clone(),
        &parent,
        &binding,
        &scope,
    )
    .await?;
    let observation_owner = Arc::new(
        NativeTurnObservationOwnerV1::new(
            native.agent_id.clone(),
            native.generation,
            native.model.clone(),
            NativeTurnCaptureCapacityV1 {
                maximum_records: tasks.len(),
                maximum_payload_bytes: 16 * 1_048_576,
            },
        )?
        .with_final_answer_capture(),
    );
    let driver = AppServerModelDriver::new(native)?
        .with_turn_start_authorizer(issuer.clone())
        .with_observation_owner(observation_owner.clone())?;
    // File was created in the pinned private directory before the existing
    // durable-control owner opens it. Its original request IDs own all retries.
    data.create_file("inference.journal")?;
    let mut control = open_metrics_bound_native_control_v1(
        &data.path().join("inference.journal"),
        /*capacity*/ 16_384,
    )?;
    let cancel = CancellationToken::new();
    let cancel_signal = cancel.clone();
    let mut signal = tokio::task::JoinSet::new();
    signal.spawn(async move {
        if tokio::signal::ctrl_c().await.is_ok() {
            cancel_signal.cancel();
        }
    });
    let mut samples = Vec::new();
    let mut ingress = NativeActionMemoryIngressV1::new(StableId::new(&config.run_id)?);
    let captured: OperatorResult<()> = async {
    for (index, task) in tasks.into_iter().enumerate() {
        let request_id = task.request_id().to_string();
        data.write_new(&format!("dispatch-intent-{index:02}.json"), &serde_json::to_vec(&json!({
            "request_id":request_id, "prepared_sha256":Digest32::of_bytes(task.prepared_record_bytes()).to_string(),
            "attempt":1, "retry_permitted":false
        }))?)?;
        *attempted += 1;
        let run = driver
            .run(
                &mut control,
                NativeAdmission {
                    request_id: request_id.clone(),
                    maximum_in_flight: 1,
                },
                task.prompt().into(),
                /*context_query*/ None,
                &cancel,
            )
            .await;
        let metrics_committed = control.flush_production_metrics();
        // Preserve actual issuer state even when the native call is refused.
        match issuer.receipt_bytes() {
            Ok(bytes) => data.write_new(&format!("issuance-after-{index:02}.json"), &bytes)?,
            Err(error) => data.write_new(
                &format!("issuance-unavailable-{index:02}.json"),
                &serde_json::to_vec(
                    &json!({"error":error.to_string(), "original_request_id":request_id}),
                )?,
            )?,
        }
        let output = run?;
        data.write_new(
            &format!("output-{index:02}.json"),
            &serde_json::to_vec(&output)?,
        )?;
        // Preserve the terminal failure before requiring a successful final-answer capture.
        if !output.succeeded() {
            return Err(format!(
                "actual native request did not succeed; inspect preserved output-{index:02}.json"
            )
            .into());
        }
        if !metrics_committed {
            return Err("production metrics did not commit; reconcile the original request without replay".into());
        }
        let capture = observation_owner
            .get(&request_id)?
            .ok_or("original private capture missing; no JSON recovery permitted")?;
        data.write_new(
            &format!("captured-{index:02}.json"),
            &serde_json::to_vec(&(
                "actual-native-operator-capture-v1",
                std::str::from_utf8(capture.request_payload())?,
                std::str::from_utf8(capture.terminal_payload())?,
                std::str::from_utf8(capture.output_payload())?,
            ))?,
        )?;
        let final_answer = capture.final_answer()?;
        data.write_new(
            &format!("final-item-{index:02}.json"),
            final_answer.item_completed_payload(),
        )?;
        let sample = task.observe(&capture)?;
        *paired += 1;
        let reception = ingress.receive(
            &sample, &owners.memory, &owners.access, clock.as_ref(),
        ).await?;
        *memory_ingested += 1;
        data.write_new(&format!("memory-ingest-{index:02}.json"), &reception)?;
        data.write_new(&format!("paired-{index:02}.json"), sample.evidence_bytes())?;
        samples.push(sample);
    }
    Ok(())
    }.await;
    signal.abort_all();
    if let Err(original) = captured {
        // Close/reopen uses the retained real authority and independent cut.
        // Failure here cannot recreate captures, issue fit grants or retry a turn.
        let (name, receipt) = match owners.close_and_verify_current(&ingress).await {
            Ok(bytes) => ("memory-ingress-recovery.json", bytes),
            Err(error) => (
                "memory-ingress-recovery-error.json",
                serde_json::to_vec(&json!({
                    "status":"unavailable", "error":error.to_string(),
                    "memory_ingested_tasks":memory_ingested, "automatic_recovery":false
                }))?,
            ),
        };
        if let Err(error) = data.write_new(name, &receipt) {
            return Err(format!(
                "{original}; Memory readback receipt could not be preserved: {error}"
            )
            .into());
        }
        return Err(original);
    }
    data.write_new(
        "capture-counts.json",
        &serde_json::to_vec(&json!({
            "planned":config.tasks.len(), "attempted":attempted, "paired":paired,
            "memory_ingested":memory_ingested,
            "final_answer_refusals":observation_owner.final_answer_refusals()?, "resampled":0
        }))?,
    )?;
    let dataset = NativeCalibratedDatasetV1::new(&parent, &binding, scope, samples)?;
    let witness_scope = JournalScope {
        scope_digest: Digest32::of_bytes(original_config),
        objective_digest: config.profile.objective_class_digest.parse()?,
    };
    let witness = FileAnchorWitnessStore::open(
        custody.create_file("training.witness")?,
        witness_scope,
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?;
    let learner = dataset.learner(&parent, &binding, &plan)?;
    let fit_budget = CellUpdateBudgetV1 {
        maximum_dataset_bytes: learner.dataset_bytes(),
        maximum_steps: learner.steps_bound(),
        maximum_elapsed_micros: 5_000_000,
        maximum_working_bytes: learner.working_bytes_bound(),
    };
    drop(learner);
    let suffix = Digest32::of_bytes(config.run_id.as_bytes());
    let target = OperatorLearningTargetV1 {
        parent: &parent,
        binding: &binding,
        plan: &plan,
    };
    let live = SingleUserLearningOwnersV1 {
        memory: &owners.memory,
        access: &owners.access,
        consumer: &owners.consumer,
        model_admin: &owners.registry,
        clock: clock.as_ref(),
    };
    let attempt = OperatorTrainingAttemptV1 {
        proposal_id: StableId::new(&config.run_id)?,
        training_owner_id: match producer {
            Some(producer) => producer,
            None => StableId::new(format!("operator-training:{suffix}"))?,
        },
        model_lease_id: StableId::new(format!("operator-model:{suffix}"))?,
        fit_budget,
        journal_budget: CellHeadSourceSetTrainingBudgetV1 {
            maximum_material_bytes: 1_048_576,
            maximum_frame_payload_bytes: 4 * 1_048_576,
        },
        replay_budget: SharedReplayConsumerBudgetV1 {
            maximum_content_bytes: 4 * 1_048_576,
            maximum_elapsed_micros: 10_000_000,
        },
        lease_lifetime_ms: 30_000,
        source_lifetime_seconds: config.source_lifetime_seconds,
        journal_file: data.create_file("training.journal")?,
        witness,
    };
    let persist = |preview: &codex_hepta_neuron::CellHeadSourceSetTrainingPreviewV1| {
        data.write_new(
            "original-route.json",
            &CellHeadSourceSetTrainingColdRouteV1::from_preview(preview).to_bytes()?,
        )
    };
    let mut execution = match &selection {
        Some(selection) => {
            train_continued_native_action_dataset_v1(
                &dataset, &ingress, target, live, attempt, persist, selection, config, data,
            )
            .await?
        }
        None => {
            train_native_action_dataset_v1(&dataset, &ingress, target, live, attempt, persist)
                .await?
        }
    };

    data.write_new("training-boundaries.json", &serde_json::to_vec(&json!({
        "callback_ok":execution.result.outcome.is_ok(), "callback_result":format!("{:?}", execution.result.outcome),
        "source_postcheck_ok":execution.result.source_postcheck.is_ok(), "source_postcheck":format!("{:?}", execution.result.source_postcheck),
        "memory_uses":execution.memory_uses.len(), "candidate_adopted":false, "pouw":false
    }))?)?;
    let completion = execution
        .result
        .outcome
        .as_ref()
        .map_err(|error| format!("training callback refused: {error}"))?;
    let update = completion
        .attempt
        .result
        .as_ref()
        .map_err(|error| format!("numerical update refused: {error:?}"))?;
    let candidate = match update {
        CellUpdateOutcomeV1::NoUpdate => None,
        CellUpdateOutcomeV1::Candidate(candidate) => {
            if candidate.authority != AuthorityPosture::DENY_ALL {
                return Err("candidate unexpectedly carries authority".into());
            }
            let artifact = completion
                .artifact
                .as_ref()
                .ok_or("candidate artifact missing")?;
            if artifact.head().weights_q24()[28..] != parent.head().weights_q24()[28..]
                || artifact.head().bias_q24()[2..] != parent.head().bias_q24()[2..]
            {
                return Err("action-only candidate changed auxiliary heads".into());
            }
            data.write_new("candidate-artifact.json", &artifact.to_bytes()?)?;
            Some(
                json!({"artifact_sha256":candidate.candidate_artifact_digest.to_string(),
                "generation":candidate.candidate_generation.get(), "elapsed_micros":candidate.elapsed_micros,
                "executed_steps":candidate.executed_steps, "peak_working_bytes":candidate.peak_working_bytes}),
            )
        }
    };
    execution
        .result
        .source_postcheck
        .as_ref()
        .map_err(|error| format!("source postcheck refused: {error}"))?;
    let expected = execution.journal.readback(&execution.request)?;
    if !matches!(
        expected,
        CellHeadSourceSetTrainingStatusV1::Completed { .. }
    ) {
        return Err("training did not reach durable completion".into());
    }
    let registry_before_readback = owners.registry.frontier()?;
    drop(execution);
    let route = CellHeadSourceSetTrainingColdRouteV1::from_bytes(
        &data.read_file("original-route.json", 4 * 1_048_576)?,
    )?;
    let witness = FileAnchorWitnessStore::open(
        custody.open_file("training.witness")?,
        witness_scope,
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?;
    let mut cold = CellHeadSourceSetTrainingJournalV1::open(
        data.open_file("training.journal")?,
        witness,
        route.owners,
    )?;
    if cold.readback(&route.request)? != expected
        || owners.registry.frontier()? != registry_before_readback
    {
        return Err("original cold journal readback changed".into());
    }
    drop(cold);
    data.write_new(
        "memory-current-cut-reopen.json",
        &owners.close_and_verify_current(&ingress).await?,
    )?;
    data.check()?;
    custody.check()?;
    Ok(
        json!({"schema":"hepta.operator.self-imitation.result.v1", "status":"completed",
        "control_id":config.control_id, "run_id":config.run_id, "planned_tasks":config.tasks.len(),
        "attempted_tasks":attempted, "paired_tasks":paired, "not_attempted_tasks":0,
        "memory_ingested_tasks":memory_ingested,
        "training_examples":dataset.data().training.len(), "retention_examples":dataset.data().retention.len(),
        "candidate":candidate, "cold_journal_equal":true, "memory_current_cut_reopened":true,
        "formal_local_final_use":true, "automatic_retry":false, "candidate_adopted":false,
        "independent_usefulness":false, "pouw":false}),
    )
}

pub(crate) fn inspect(path: &Path) -> OperatorResult<serde_json::Value> {
    let directory = PrivateOperatorDirectoryV1::open_existing(path)?;
    let result = directory.read_file("result.json", /*maximum*/ 1_048_576)?;
    // Readback of descriptive original results only. No provider, key loading,
    // grant issuance, private-capture reconstruction or numerical training.
    Ok(serde_json::from_slice(&result)?)
}
