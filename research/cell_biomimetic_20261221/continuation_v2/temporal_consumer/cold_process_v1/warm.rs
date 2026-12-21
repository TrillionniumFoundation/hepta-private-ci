//! New original warm fixture. The earlier A5c revoked source is never reused.
use super::*;
use wire::{hash, require};

pub(super) async fn execute(root: &Path) -> PipelineResult {
    std::fs::create_dir(root)?;
    private_dir(root)?;
    wire::write(root, "WARM_STARTED.json", &serde_json::json!({"pid":std::process::id(),"scope":"new-independent-original-fixture"}))?;
    let mut fixture = Fixture::with_profile(ServingProfile::Development).await;
    let original = std::mem::replace(&mut fixture._temp, tempfile::tempdir()?);
    let authbus_root = original.keep();
    let identity = fixture.state.identity().clone();
    let objectives = Arc::new(AgentdObjectiveInputOwnerV1::new(identity.agent_id.clone(), identity.spawn_generation,
        ObjectiveInputCapacityV1 { maximum_records: 4, maximum_objective_bytes: 1_048_576 })?);
    let (client, cancellation, task) = attach(&fixture, Arc::clone(&objectives)).await;
    client.objective_start(request(&fixture, 1, &["read"])).await?;
    let first = objectives.get(&id("run.capture.1"))?.ok_or("warm initial task absent")?;
    let (_, initial) = policy_inputs(&first);
    let spec = CalibratedCellProfileSpecV1 {
        candidate_ids: [initial.candidates[0].candidate_id.clone(), initial.candidates[1].candidate_id.clone()],
        action_semantics_digest: digest("fixed-read-wait-actions-before-training"),
        score_semantics_digest: digest("fixed-existing-policy-coordinates"), policy_digest: initial.policy_digest,
        policy_generation: initial.policy_generation, objective_class_digest: initial.objective_class_digest,
        maximum_in_domain_ood_score: initial.ood.maximum_in_domain_score,
        utility_lower: FixedQ32::ZERO, utility_upper: FixedQ32::from_raw(2_i64 << 32),
    };
    let encoder = CalibratedCellActivationProfileV1::new(spec.clone())?;
    let plan = serde_json::to_vec(&serde_json::json!({
        "scope":"one-task-warm-qualification-then-distinct-process-consumption", "reference_action":"action.read",
        "decision_rule":"strict-read-logit-greater-than-wait-and-no-abstain",
        "baseline_requirement":"baseline-incorrect-on-the-same-fresh-task", "holdout_tasks":1,
        "out_of_range_probe_utility_q32":3_i64 << 32,"source_profile":encoder.source_profile_digest().to_string(),
        "training_direction":1,"cold_task_sequence":3,"cold_task_read_utility_q32":5_i64 << 30,
        "cold_training_calls":0,"cold_publication_calls":0,"cold_selector_signatures":0,"cold_activation_lease_issues":0,
        "cold_original_paired_rows_recomputed":1,"cold_baseline_head_evaluations":1,"cold_candidate_head_evaluations":1,
        "cold_next_task_scorer_calls":1,"generalization_or_RSI_claim":false,
    }))?;
    write_bytes(root, "FROZEN_PLAN.json", &plan)?;
    let mut good = temporal_fixture::TemporalCase::new(&root.join("good"), &encoder, &initial, 1)?;
    require(good.authority.consumer_entries == 1, "one original actual model update")?;
    let input_root = root.join("task-inputs");
    private_dir(&input_root)?;
    let inputs = open(&input_root, &scope(&first))?;
    let first_status = client.run_status(first.record().snapshot.run_id.to_string()).await?.ok_or("warm run missing")?;
    client.run_cancel(first.record().snapshot.run_id.to_string(), first_status.revision, "frozen-plan-created".into()).await?;
    // The task is created after actual training and artifact publication complete.
    client.objective_start(request(&fixture, 2, &["read"])).await?;
    let heldout = objectives.get(&id("run.capture.2"))?.ok_or("new warm holdout absent")?;
    let (run, mut request) = policy_inputs(&heldout);
    request.decision_id = id("post-temporal-holdout");
    let holdout = Fresh { input: inputs.capture(&identity, &heldout, &run, &request)?, source: heldout, run };
    let quality = qualification::evaluate(&mut good, &holdout, &encoder, &selection::Clock, Digest32::of_bytes(&plan))?;
    require(quality.passed, "actual new candidate must pass original finite functional gate")?;
    let mut selector = selection::Selector::new(&good)?;
    let signed = selector.select(&good, &quality)?.ok_or("actual qualified candidate was not selected")?;
    let (policy, activation) = selection::activate(root, &identity, &mut good, &quality, &selector, signed.clone())?;
    require(selector.issued == 1 && good.model.attempted_executions() == 1, "one independent selection and one actual quality scorer")?;
    let owner = wire_owner::OwnerWire::capture(&good.root, &good.fixture.config, &good.issued.signed_current_head)?;
    let export = WarmExport {
        schema: "hepta.temporal-cold.warm-export.v1".into(), warm_pid: std::process::id(), authbus_root,
        agent_id: identity.agent_id.to_string(), artifact_root: good.fixture.directory.clone(), owner,
        issued: wire_owner::RequestWire::capture(&good.issued)?, bundles: wire_bundle::BundleOwnerWire::capture(&good.fixture.bundles)?,
        encoder: wire_policy::EncoderWire::capture(&spec, &encoder)?, profile: wire_policy::PolicyWire::capture(policy.profile())?,
        selection: wire_selection::SelectionWire::capture(&signed)?, activation_frontier: activation.frontier()?,
        activation_lease: activation.read_lease("temporal-selected-model-use")?.ok_or("original activation lease absent")?.lease,
        source_use: good.model.source_use_digest().into_array(), artifact_digest: good.model.binding().spec.artifact_digest.into_array(),
        binding_digest: good.model.binding().binding_digest.into_array(), ack_head: good.model.receipt().registry_head_digest.into_array(),
        qualification_digest: Digest32::of_bytes(&quality.bytes).into_array(), holdout_run: holdout.input.run_id().to_string(),
    };
    require(export.selection.restore()? == signed && export.encoder.restore()? == encoder
        && export.profile.restore()? == quality.profile && hash(export.qualification_digest) == policy.profile().calibration_artifact_digest,
        "complete retained public selection and policy values")?;
    // Reject an additional secret field rather than silently carrying it into
    // cold input. No actual selector private bytes are ever serialized here.
    let mut unexpected = serde_json::to_value(&export)?;
    unexpected["selector_private_key"] = serde_json::json!("rejected-schema-field");
    require(serde_json::from_value::<WarmExport>(unexpected).is_err(), "secret-bearing export schema rejected")?;
    wire::write(root, "WARM_EXPORT.json", &export)?;
    let status = client.run_status(holdout.run.run_id.to_string()).await?.ok_or("holdout status absent")?;
    client.run_cancel(holdout.run.run_id.to_string(), status.revision, "warm-export-finished".into()).await?;
    cancellation.cancel();
    task.await??;
    wire::write(root, "WARM_RESULT.json", &serde_json::json!({
        "scope":"new-warm-finite-functional-fixture","pid":std::process::id(),"finite_gate":"PASS",
        "real_training_entries":good.authority.consumer_entries,"actual_quality_scorer_calls":good.model.attempted_executions(),
        "selector_signatures":selector.issued,"activation_lease_issues":1,"next_task_created":false,
        "selector_private_key_exported":false,"model_source_revoked":false,"original_ack_retained":true,
        "runtime_shutdown_completed":true,"warm_exit_must_be_verified_by_outer_runner":true,
    }))?;
    println!("temporal_cold_warm_export={}", root.display());
    Ok(())
}
