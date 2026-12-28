//! Five finite input/admission cases. No native provider output is invented.
use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

fn rejection(value: issuer::Result<NativeGenerationStepInputsV1>, message: &str) {
    match value {
        Ok(_) => panic!("accepted invalid current step: {message}"),
        Err(error) => assert!(error.to_string().contains(message), "{error}"),
    }
}

#[test]
fn native_step_query_binds_complete_input_profile_and_resource_fields() -> issuer::Result<()> {
    let config = empty_config();
    let profile = native_profile()?;
    let original = initial_query(&config, "step-1")?;
    let decision = original.decision();
    let make = |decision, request: &str, task: &str, previous: &str, prompt: &str, limit| {
        NativeGenerationStepQueryV1::new(
            &config,
            &profile,
            limit,
            decision,
            request.into(),
            task,
            previous,
            Some(prompt),
        )
    };
    let mut state_changed = decision;
    state_changed.before.observation_digest = d("different observed output");
    let mut budget_changed = decision;
    budget_changed.before.remaining_units = 2;
    let mut version_changed = decision;
    version_changed.version += 1;
    version_changed.before.version += 1;
    let changed = [
        make(decision, "step-2", "task", "", "fixed actual prompt", 1)?,
        make(
            decision,
            "step-1",
            "different task",
            "",
            "fixed actual prompt",
            1,
        )?,
        make(
            decision,
            "step-1",
            "task",
            "actual previous",
            "fixed actual prompt",
            1,
        )?,
        make(decision, "step-1", "task", "", "different prompt", 1)?,
        make(decision, "step-1", "task", "", "fixed actual prompt", 2)?,
        make(
            state_changed,
            "step-1",
            "task",
            "",
            "fixed actual prompt",
            1,
        )?,
        make(
            budget_changed,
            "step-1",
            "task",
            "",
            "fixed actual prompt",
            1,
        )?,
        make(
            version_changed,
            "step-1",
            "task",
            "",
            "fixed actual prompt",
            1,
        )?,
    ];
    for row in changed {
        assert_ne!(row.encoder_input_digest(), original.encoder_input_digest());
    }
    let mut changed_config = empty_config();
    changed_config.model = "different selected model".into();
    assert_ne!(
        initial_query(&changed_config, "step-1")?.encoder_input_digest(),
        original.encoder_input_digest()
    );
    changed_config = empty_config();
    changed_config.generation = 2;
    assert_ne!(
        initial_query(&changed_config, "step-1")?.encoder_input_digest(),
        original.encoder_input_digest()
    );
    assert_eq!(original.catalog().len(), 2);
    assert_eq!(
        original.selected_candidate().as_str(),
        "native:state:0:refine:1"
    );
    assert_eq!(
        Digest32::of_bytes(original.encoder_input_bytes()),
        original.encoder_input_digest()
    );
    Ok(())
}

#[tokio::test]
async fn native_step_consumes_real_cell_and_original_complete_ndu_receipt() -> issuer::Result<()> {
    let config = empty_config();
    let policy = native_policy(&config, native_profile()?.digest())?;
    let query = initial_query(&config, "current")?;
    let mut host = NativeCellHost::new(&policy)?;
    host.observe(&query).await?;
    let (view, cell, _) = host.latest.as_ref().ok_or("missing Cell")?;
    let before = fs::read(host.host.root.path().join("cell-journal"))?;
    let use_at = NativeGenerationUseV1::Admission { now_ms: unix_ms()? };
    let values = contributions(&policy, &query, cell, &use_at)?;
    let expected = codex_hepta_ndu::evaluate_candidates_with_policy(
        values.clone(),
        policy.utility().clone(),
        None,
        policy.evaluation().clone(),
    )?;
    let observed = NativeGenerationStepInputsV1::evaluate_current(
        &policy,
        &query,
        &use_at,
        Arc::clone(view),
        cell.clone(),
        values,
    )?;
    assert_eq!(observed.evaluation(), &expected);
    assert_eq!(
        observed.cell().cell_receipt().authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(
        observed.cell().source_identity().base.input_digest,
        query.encoder_input_digest()
    );
    assert_eq!(
        fs::read(host.host.root.path().join("cell-journal"))?,
        before
    );
    assert_eq!(host.committed, 1);
    Ok(())
}

#[tokio::test]
async fn native_step_rejects_stale_input_scope_profile_and_expiry() -> issuer::Result<()> {
    let config = empty_config();
    let policy = native_policy(&config, native_profile()?.digest())?;
    let query = initial_query(&config, "current")?;
    let mut host = NativeCellHost::new(&policy)?;
    host.observe(&query).await?;
    let (view, cell, _) = host.latest.as_ref().ok_or("missing Cell")?;
    let use_at = NativeGenerationUseV1::Admission { now_ms: unix_ms()? };
    let other = initial_query(&config, "different-current-request")?;
    rejection(
        NativeGenerationStepInputsV1::evaluate_current(
            &policy,
            &other,
            &use_at,
            Arc::clone(view),
            cell.clone(),
            contributions(&policy, &other, cell, &use_at)?,
        ),
        "current input/Cell/profile/expiry",
    );
    let mut scope = policy.cell_scope().clone();
    scope.run_id = id("other-run");
    let other_policy = NativeGenerationNduPolicyV1::new(
        policy.native_profile(),
        policy.cell_definition(),
        scope,
        policy.source_template().clone(),
        policy.utility().clone(),
        None,
        policy.evaluation().clone(),
    )?;
    rejection(
        NativeGenerationStepInputsV1::evaluate_current(
            &other_policy,
            &query,
            &use_at,
            Arc::clone(view),
            cell.clone(),
            contributions(&other_policy, &query, cell, &use_at)?,
        ),
        "current input/Cell/profile/expiry",
    );
    let mut template = policy.source_template().clone();
    template.base.normalizer_digest = d("another actual input profile");
    let other_policy = NativeGenerationNduPolicyV1::new(
        policy.native_profile(),
        policy.cell_definition(),
        policy.cell_scope().clone(),
        template,
        policy.utility().clone(),
        None,
        policy.evaluation().clone(),
    )?;
    rejection(
        NativeGenerationStepInputsV1::evaluate_current(
            &other_policy,
            &query,
            &use_at,
            Arc::clone(view),
            cell.clone(),
            contributions(&other_policy, &query, cell, &use_at)?,
        ),
        "current input/Cell/profile/expiry",
    );
    let expired = NativeGenerationUseV1::Admission {
        now_ms: cell.source_expires_at_ms(),
    };
    rejection(
        NativeGenerationStepInputsV1::evaluate_current(
            &policy,
            &query,
            &expired,
            Arc::clone(view),
            cell.clone(),
            contributions(&policy, &query, cell, &expired)?,
        ),
        "current input/Cell/profile/expiry",
    );
    assert_eq!(host.committed, 1);
    Ok(())
}

#[tokio::test]
async fn native_step_rejects_catalog_substitution_and_infeasible_selected_action()
-> issuer::Result<()> {
    let config = empty_config();
    let mut data = native_profile_data();
    data["states"][0]["refinements"][1]["cost_units"] = json!(4);
    let profile = NativeGenerationProfileV1::from_json(&serde_json::to_vec(&data)?)?;
    let mut decision = initial_query(&config, "unused")?.decision();
    decision.action = GenerationActionV1::Refine(0);
    decision.cost_units = 1;
    decision.value = 0.4;
    let query = NativeGenerationStepQueryV1::new(
        &config,
        &profile,
        1,
        decision,
        "complete-menu".into(),
        "task",
        "",
        Some("actual prompt"),
    )?;
    let policy = native_policy(&config, profile.digest())?;
    let mut host = NativeCellHost::new(&policy)?;
    host.observe(&query).await?;
    let (view, cell, _) = host.latest.as_ref().ok_or("missing Cell")?;
    let use_at = NativeGenerationUseV1::Admission { now_ms: unix_ms()? };
    let base = contributions(&policy, &query, cell, &use_at)?;
    let evaluate = |values| {
        NativeGenerationStepInputsV1::evaluate_current(
            &policy,
            &query,
            &use_at,
            Arc::clone(view),
            cell.clone(),
            values,
        )
    };
    let mut missing = base.clone();
    missing.contributions.pop();
    rejection(
        evaluate(missing),
        "contribution input/generation/action catalog",
    );
    let mut extra = base.clone();
    let mut row = extra.contributions[0].clone();
    row.candidate_id = id("Cell-selected-is-not-native");
    extra.contributions.push(row);
    rejection(
        evaluate(extra),
        "contribution input/generation/action catalog",
    );
    let mut unmasked = base.clone();
    unmasked.contributions[1].feasibility = FeasibilityPosture::Feasible;
    rejection(evaluate(unmasked), "modeled-ineligible action");
    let mut selected_rejected = base.clone();
    selected_rejected.contributions[0].feasibility = FeasibilityPosture::HardConstraintViolation;
    rejection(
        evaluate(selected_rejected),
        "selected action is not feasible",
    );
    let accepted = evaluate(base)?;
    assert!(
        accepted
            .evaluation()
            .base
            .rejected_candidates
            .iter()
            .any(|row| row.candidate_id.as_str() == "native:state:0:refine:1")
    );
    Ok(())
}

struct NoMapping;
impl NativeGenerationStepProviderV1 for NoMapping {
    fn produce<'a>(
        &'a mut self,
        _: &'a NativeGenerationNduPolicyV1,
        _: &'a NativeGenerationStepQueryV1,
        _: &'a NativeGenerationUseV1,
    ) -> NativeGenerationBindingFutureV1<'a> {
        Box::pin(async { Err("explicit model-to-NDU mapping unavailable".into()) })
    }
}
#[tokio::test]
async fn native_step_missing_or_unimplemented_provider_has_no_native_effect() -> issuer::Result<()>
{
    let config = empty_config();
    let policy = native_policy(&config, native_profile()?.digest())?;
    let driver = AppServerModelDriver::new(config)?;
    let temporary = tempfile::tempdir()?;
    let mut durable = DurableInferenceControl::open(temporary.path().join("native"), 8)?;
    let before = fs::read(temporary.path().join("native"))?;
    assert!(
        driver
            .run_generation_with_provider(
                &mut durable,
                native_admission("missing"),
                "task".into(),
                native_profile()?,
                &policy,
                None,
                &CancellationToken::new()
            )
            .await
            .is_err()
    );
    assert_eq!(fs::read(temporary.path().join("native"))?, before);
    let mut provider = NoMapping;
    let output = driver
        .run_generation_with_provider(
            &mut durable,
            native_admission("no-mapping"),
            "task".into(),
            native_profile()?,
            &policy,
            Some(&mut provider),
            &CancellationToken::new(),
        )
        .await?;
    assert_eq!(output.status, NativeGenerationStatusV1::Rejected);
    assert_eq!((output.steps.len(), output.remaining_units), (1, 1));
    assert!(output.steps[0].execution.is_none());
    assert!(durable.native_record(&output.steps[0].request_id).is_none());
    assert!(
        output
            .stop_reason
            .as_deref()
            .is_some_and(|value| value.contains("mapping unavailable"))
    );
    Ok(())
}
