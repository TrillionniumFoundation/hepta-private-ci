//! Distinct-process normal task consumption of the exact warm selected source.
use super::*;
use wire::{hash, require};

pub(super) fn missing_frontier(root: &Path) -> PipelineResult {
    cold_activation::missing_frontier(root)
}

pub(super) async fn execute(root: &Path) -> PipelineResult {
    let (export, seal) = process_seal::load(root)?;
    wire::write(root, "COLD_STARTED.json", &serde_json::json!({"pid":std::process::id(),"warm_pid":export.warm_pid}))?;
    let activation = cold_activation::restore(root, &export)?;
    let encoder = export.encoder.restore()?;
    let profile = export.profile.restore()?;
    let signed = export.selection.restore()?;
    let mut case = cold_source::ColdCase::open(root, &export, &encoder)?;
    let public: wire_selection::PublicTrustWire = wire::read(&root.join("good/SELECTOR_PUBLIC_TRUST.json"))?;
    let selector = public.restore(&case.trust)?;
    let fixture = cold_authbus::reopen(&export).await?;
    public.require_distinct_ingress_key(&fixture.key.verifying_key().to_bytes())?;
    let identity = fixture.state.identity().clone();
    let policy = case.with_source(|source, owner| CellHeadSourceColdPolicyV1::load(identity.clone(), source, owner,
        &selection::Clock, signed, selector, profile, CellHeadColdStartAuthorityV1 {
            verifier: activation.verifier(), lease_id: id("temporal-selected-model-use"), revision: 1 }))?;
    require(case.model.attempted_executions() == 0, "cold policy restoration did not score a task")?;
    wire::write(root, "COLD_RESTORED.json", &serde_json::json!({
        "pid":std::process::id(),"original_completed_source":true,"original_publication_ack":case.model.receipt().registry_head_digest.to_string(),
        "original_artifact":case.model.binding().spec.artifact_digest.to_string(),"original_binding":case.model.binding().binding_digest.to_string(),
        "paired_rows_recomputed":1,"baseline_head_evaluations":1,"candidate_head_evaluations":1,
        "task_scorer_calls":0,"model_authorization_calls":case.authorization.denied_model_calls,
        "bundle_view":"trusted-host-reconstruction-of-original-volatile-CAS-records",
        "selector_input":"original-public-trust-and-original-signature-only","activation":"original-lease-and-external-frontier",
    }))?;
    let objectives = Arc::new(AgentdObjectiveInputOwnerV1::new(identity.agent_id.clone(), identity.spawn_generation,
        ObjectiveInputCapacityV1 { maximum_records: 1, maximum_objective_bytes: 1_048_576 })?);
    let (client, cancellation, task) = cold_authbus::attach_existing(&fixture, Arc::clone(&objectives)).await?;
    client.objective_start(request(&fixture, 3, &["read"])).await?;
    let source = objectives.get(&id("run.capture.3"))?.ok_or("fresh cold task absent")?;
    let (run, mut next_request) = policy_inputs(&source);
    next_request.decision_id = id("cold-next-task-after-temporal-activation");
    next_request.candidates[0].utility = FixedQ32::from_raw(5_i64 << 30);
    next_request.completeness.candidate_set_digest = canonical_candidate_set_digest_v1(&next_request.candidates)?;
    let input_root = root.join("cold-task-inputs");
    std::fs::create_dir(&input_root)?;
    private_dir(&input_root)?;
    let inputs = open(&input_root, &scope(&source))?;
    let next = Fresh { input: inputs.capture(&identity, &source, &run, &next_request)?, source, run };
    require(next.input.run_id() != export.holdout_run, "cold task differs from original holdout")?;
    let scored_request = qualification::request_for(policy.profile(), &next_request);
    let attempt = case.with_source(|source, owner| policy.score(source, owner, &selection::Clock, &next.input, &encoder,
        scored_request, |admission| {
            wire::write(root, "COLD_NEXT_TASK_ADMISSION.json", &serde_json::json!({
                "source_use":admission.numerical.source_use_digest.to_string(),"request":admission.numerical.request_digest.to_string(),
                "artifact":admission.numerical.artifact_digest.to_string(),"selection":admission.selection_digest.to_string(),
                "activation":admission.activation_lease_digest.to_string(),"profile":admission.policy_profile_digest.to_string(),
                "task_input":next.input.anchor().checkpoint_digest.to_string(),"run":next.input.run_id(),"pid":std::process::id(),
            }))
        }))?;
    // Preserve numerical work and independently observed postchecks before any
    // failed result is propagated. A later failure never erases the admission.
    wire::write(root, "COLD_NUMERICAL.json", &serde_json::json!({
        "task_scorer_calls":case.model.attempted_executions(),"numerical":format!("{:?}",attempt.numerical.numerical),
        "source_postcheck":format!("{:?}",attempt.numerical.source_postcheck),
        "artifact_postcheck":format!("{:?}",attempt.numerical.artifact_postcheck),
        "activation_postcheck":format!("{:?}",attempt.activation_postcheck),"selection_postcheck":format!("{:?}",attempt.selection_postcheck),
        "scored_result":attempt.scored.as_ref().map(|_| "ok").map_err(ToString::to_string),
    }))?;
    let scored = attempt.scored?;
    require(case.model.attempted_executions() == 1
        && scored.request.candidates[0].utility > scored.request.candidates[1].utility, "actual cold scorer preferred fixed reference action")?;
    write_bytes(root, "COLD_SCORED_REQUEST.json", &descriptive_calibrated_request_bytes_v1(&scored.request)?)?;
    let qualification = wire::bytes(&root.join("good/qualification.json"))?;
    require(Digest32::of_bytes(&qualification) == hash(export.qualification_digest), "same original qualification bytes")?;
    let receipt = policy_commit::commit_with_roles(root, &identity, policy.profile(), &qualification, scored, &next,
        |verifier, learning| policy.new_policy_host(verifier, learning))?;
    require(receipt.learning.is_some(), "normal new task policy commit has durable receipt")?;
    let status = client.run_status(next.run.run_id.to_string()).await?.ok_or("cold task status absent")?;
    client.run_cancel(next.run.run_id.to_string(), status.revision, "cold-functional-consumption-finished".into()).await?;
    cancellation.cancel();
    task.await??;
    let owner_status = case.owner.status(source_fixture::NOW);
    require(owner_status.successful_requests == 0 && owner_status.rejected_requests == 0 && owner_status.terminal_replays == 0
        && case.authorization.denied_model_calls == 0 && case.authorization.source_reads > 0,
        "no cold publication or model-update authority entry")?;
    require(activation.frontier()? == export.activation_frontier
        && activation.read_lease("temporal-selected-model-use")?.ok_or("retained activation disappeared")?.lease == export.activation_lease,
        "original activation remained unchanged")?;
    let protected = process_seal::protected_after(&seal)?;
    wire::write(root, "COLD_RESULT.json", &serde_json::json!({
        "scope":"distinct-process-real-agentd-functional-adoption","pid":std::process::id(),"warm_pid":export.warm_pid,
        "new_task":next.input.run_id(),"original_holdout":export.holdout_run,"receipt":format!("{receipt:?}"),
        "paired_preparation_rows_recomputed":1,"baseline_head_evaluations":1,"candidate_head_evaluations":1,
        "actual_task_scorer_calls":case.model.attempted_executions(),"source_grant_reads":case.authorization.source_reads,
        "model_update_authority_calls":case.authorization.denied_model_calls,"artifact_owner_status":format!("{owner_status:?}"),
        "new_selector_signatures":0,"new_activation_leases":0,"selector_private_key_received":false,
        "protected":protected,"task_ingress_and_new_policy_role_signatures":"ordinary-development-task-authority-only",
        "activation_clock":"same-controlled-logical-realm","production_config_installed":false,
        "effect_dispatched":false,"population_benefit_or_RSI_claim":false,
    }))?;
    println!("temporal_cold_consumption={}", root.display());
    Ok(())
}
