use super::*;

fn rehash_legacy_portfolio(value: &mut SelectedPromptPortfolioV1) {
    let receipt = &value.receipt;
    value.receipt.receipt_digest = digest_portfolio_receipt(
        &receipt.portfolio_id,
        receipt.candidate_set_digest,
        &receipt.factor_ids,
        receipt.interaction_digest,
        receipt.expected_utility_q32,
        receipt.total_token_upper_bound,
        receipt.valid_until_unix_ms,
        value.pricing_set_digest,
        value.graph_generation_digest,
    );
}

#[test]
fn exercise_rejects_selected_factor_substitution_even_with_recomputed_checksum() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    let priced = inputs.price()?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let mut request = portfolio_request();
    request.token_budget = 1;
    let original = select_registered_portfolio_v3(
        &priced,
        &graph,
        Vec::new(),
        &inputs.verifier,
        request,
        /*now_unix_ms*/ 100,
    )?;
    let original_raw = original.canonical();
    assert_eq!(original_raw.receipt.factor_ids, vec![id("factor:a")]);
    let live = exercise_registered_portfolio_v3(
        registry.registry()?,
        &original,
        &graph,
        &inputs.verifier,
        exercise_request(),
    )?;
    assert_eq!(live.canonical().decision, PromptExerciseActionV1::Exercise);
    let mut substituted = original_raw.clone();
    substituted.selected[0] = priced.canonical().rows[1].binding.clone();
    assert_eq!(substituted.receipt.factor_ids, vec![id("factor:a")]);
    let mut duplicated = original_raw.clone();
    duplicated.selected.push(duplicated.selected[0].clone());
    duplicated.receipt.factor_ids.push(id("factor:a"));
    duplicated.receipt.total_token_upper_bound *= 2;
    for mut altered in [substituted, duplicated] {
        assert!(
            verify_registered_selected_portfolio_v3(
                altered.clone(),
                original.receipt().clone(),
                original.context().clone()
            )
            .is_err()
        );
        rehash_legacy_portfolio(&mut altered);
        let mut receipt = original.receipt().clone();
        receipt.receipt_digest = receipt.compute_receipt_digest(&altered);
        assert!(
            verify_registered_selected_portfolio_v3(altered, receipt, original.context().clone())
                .is_err()
        );
    }
    Ok(())
}

#[test]
fn exercise_binds_realization_objective_state_and_source_vector_to_the_receipt() -> TestResult {
    let temp = tempfile::tempdir()?;
    let (mut registry, _tuple, authority, signing_key, now) =
        registry_fixture(&temp.path().join("registry"), &[1, 1]);
    register_second_factor(&mut registry, &authority, &signing_key, now);
    let inputs = authentic_registered_inputs(&registry)?;
    let priced = inputs.price()?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let original = select_registered_portfolio_v3(
        &priced,
        &graph,
        Vec::new(),
        &inputs.verifier,
        portfolio_request(),
        /*now_unix_ms*/ 100,
    )?;
    let raw = original.canonical();
    let snapshot = registry.snapshot_v2(raw.generation_vector_digest, &raw.model_tuple)?;
    let alternate = registry
        .read_compatible_v2(
            &snapshot,
            raw.generation_vector_digest,
            &raw.model_tuple,
            /*now_unix_ms*/ 200,
            vec![id("factor:a")],
            /*maximum_results*/ 8,
        )?
        .bindings
        .into_iter()
        .find(|binding| binding.realization_id != raw.selected[0].realization.realization_id)
        .expect("alternate admitted realization");
    for tamper in [
        "realization",
        "objective",
        "state",
        "vector",
        "computed-model",
        "stored-model",
        "binding",
        "selected-id",
        "selected-count",
        "portfolio-id",
        "candidate-set",
        "interaction",
        "pricing",
        "graph",
        "factor-ids",
        "utility",
        "tokens",
        "deadline",
    ] {
        let mut altered = raw.clone();
        match tamper {
            "realization" => {
                altered.selected[0].realization = alternate.clone();
                altered.selected[0].binding_digest = alternate.digest();
            }
            "objective" => altered.objective_digest = digest("new-objective"),
            "state" => altered.state_digest = digest("new-state"),
            "vector" => altered.generation_vector_digest = digest("new-generation-vector"),
            "computed-model" => altered.model_tuple.locale_id = id("locale:other"),
            "stored-model" => altered.model_tuple_digest = digest("other tuple"),
            "binding" => altered.selected[0].binding_digest = digest("other binding"),
            "selected-id" => altered.selected[0].factor_id = id("factor:other"),
            "selected-count" => {
                altered.selected.pop();
            }
            "portfolio-id" => altered.receipt.portfolio_id = id("portfolio:other"),
            "candidate-set" => altered.receipt.candidate_set_digest = digest("other candidates"),
            "interaction" => altered.receipt.interaction_digest = digest("other interaction"),
            "pricing" => altered.pricing_set_digest = digest("other pricing"),
            "graph" => altered.graph_generation_digest = digest("other graph"),
            "factor-ids" => altered.receipt.factor_ids.reverse(),
            "utility" => altered.receipt.expected_utility_q32 = FixedQ32::from_raw(999),
            "tokens" => altered.receipt.total_token_upper_bound += 1,
            "deadline" => altered.receipt.valid_until_unix_ms += 1,
            _ => unreachable!(),
        }
        let original_digest = original.receipt().receipt_digest;
        assert_ne!(
            original.receipt().compute_receipt_digest(&altered),
            original_digest,
            "complete field: {tamper}"
        );
        rehash_legacy_portfolio(&mut altered);
        let mut receipt = original.receipt().clone();
        receipt.receipt_digest = receipt.compute_receipt_digest(&altered);
        assert!(
            verify_registered_selected_portfolio_v3(altered, receipt, original.context().clone())
                .is_err(),
            "rehashed proposal: {tamper}"
        );
    }
    Ok(())
}

#[test]
fn rehashed_owner_receipt_cannot_replace_the_original_private_context() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    let priced = inputs.price()?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let original = select_registered_portfolio_v3(
        &priced,
        &graph,
        Vec::new(),
        &inputs.verifier,
        portfolio_request(),
        /*now_unix_ms*/ 100,
    )?;
    let raw = original.canonical();
    crate::verified::verify_selected_prompt_portfolio_v2(
        raw.clone(),
        original.context().verified_context().clone(),
    )?;
    let reopened = verify_registered_selected_portfolio_v3(
        raw.clone(),
        original.receipt().clone(),
        original.context().clone(),
    )?;
    assert_eq!(reopened, original);
    for tamper in [
        "registry",
        "snapshot",
        "candidate-receipt",
        "owner-source",
        "owner-interaction",
        "legacy-domain",
    ] {
        let mut receipt = original.receipt().clone();
        match tamper {
            "registry" => receipt.registry_digest = digest("other registry"),
            "snapshot" => receipt.registry_snapshot_digest = digest("other snapshot"),
            "candidate-receipt" => {
                receipt.candidate_receipt_digest = digest("other candidate receipt")
            }
            "owner-source" => receipt.owner_source_digest = digest("other owner source"),
            "owner-interaction" => {
                receipt.owner_interaction_digest = digest("other owner interaction")
            }
            "legacy-domain" => {}
            _ => unreachable!(),
        }
        receipt.receipt_digest = if tamper == "legacy-domain" {
            raw.receipt.receipt_digest
        } else {
            receipt.compute_receipt_digest(raw)
        };
        assert_ne!(receipt.receipt_digest, original.receipt().receipt_digest);
        assert_eq!(
            verify_registered_selected_portfolio_v3(
                raw.clone(),
                receipt,
                original.context().clone()
            ),
            Err(VerifiedPromptErrorV2::DigestMismatch(
                "registered owner proposal"
            )),
            "owner context: {tamper}"
        );
    }
    Ok(())
}

#[test]
fn empty_portfolio_preserves_no_intervention_with_legacy_receipt_metadata() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    let priced = inputs.price()?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let mut request = portfolio_request();
    request.token_budget = 0;
    let selected = select_registered_portfolio_v3(
        &priced,
        &graph,
        Vec::new(),
        &inputs.verifier,
        request,
        /*now_unix_ms*/ 100,
    )?;
    assert!(selected.canonical().selected.is_empty());
    let decision = exercise_registered_portfolio_v3(
        registry.registry()?,
        &selected,
        &graph,
        &inputs.verifier,
        exercise_request(),
    )?;
    assert_eq!(
        decision.canonical().decision,
        PromptExerciseActionV1::NoIntervention
    );
    assert!(!decision.canonical().authority.grants_any());
    let mut legacy = selected.canonical().clone();
    legacy.state_digest = Digest32::ZERO;
    assert_eq!(
        exercise_v1(registry.registry()?, &legacy, exercise_request())?.decision,
        PromptExerciseActionV1::NoIntervention
    );
    Ok(())
}

#[test]
fn final_decision_retains_the_complete_owner_domain_and_legacy_decision() -> TestResult {
    let temp = tempfile::tempdir()?;
    let registry = two_factor_registry(&temp.path().join("registry"));
    let inputs = authentic_registered_inputs(&registry)?;
    let priced = inputs.price()?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let selected = select_registered_portfolio_v3(
        &priced,
        &graph,
        Vec::new(),
        &inputs.verifier,
        portfolio_request(),
        /*now_unix_ms*/ 100,
    )?;
    let raw = selected.canonical();
    let mut old = raw.clone();
    rehash_legacy_portfolio(&mut old);
    assert_eq!(&old, raw);
    let decision = exercise_registered_portfolio_v3(
        registry.registry()?,
        &selected,
        &graph,
        &inputs.verifier,
        exercise_request(),
    )?;
    assert_eq!(
        decision.canonical(),
        &exercise_v1(registry.registry()?, raw, exercise_request())?
    );
    assert_eq!(
        decision.portfolio_receipt_digest(),
        selected.receipt().receipt_digest
    );
    let inner = decision.canonical();
    // Independent encoding for this real BeforeModelOrToolDispatch/Exercise path.
    let mut bytes = b"hepta.prompt-optimizer.registered-exercise.v3".to_vec();
    bytes.extend_from_slice(selected.receipt().receipt_digest.as_array());
    let id = inner.factor_or_portfolio_id.as_str().as_bytes();
    bytes.extend_from_slice(&u64::try_from(id.len())?.to_be_bytes());
    bytes.extend_from_slice(id);
    bytes.push(4);
    bytes.extend_from_slice(&inner.exercise_now_value_q32.raw().to_be_bytes());
    bytes.extend_from_slice(&inner.wait_value_q32.raw().to_be_bytes());
    bytes.push(0);
    bytes.extend_from_slice(inner.policy_digest.as_array());
    bytes.extend_from_slice(inner.receipt_digest.as_array());
    bytes.push(0);
    assert_eq!(decision.receipt_digest(), Digest32::of_bytes(&bytes));
    assert_eq!(decision.receipt_digest(), decision.compute_receipt_digest());
    assert_ne!(decision.receipt_digest(), inner.receipt_digest);
    assert_ne!(
        selected.receipt().receipt_digest,
        raw.receipt.receipt_digest
    );
    assert!(!inner.authority.grants_any());
    Ok(())
}
