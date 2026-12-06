use super::temporal::register_second_factor;
use super::*;

use codex_hepta_prompt_registry::PromptFactorRelation;
use codex_hepta_prompt_registry::PromptFactorRelationKind;

use crate::verified::BoundPromptPricingEvidenceV2;
use crate::verified::VerifiedPricedPromptCandidatesV2;
use crate::verified::VerifiedPromptErrorV2;
use crate::verified::enumerate_verified_factors_v2;
use crate::verified::exercise_verified_portfolio_v2;
use crate::verified::price_verified_factors_v2;
use crate::verified::select_verified_portfolio_v2;
use crate::verified::verify_selected_prompt_portfolio_v2;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn sign_owner_evidence(
    verifier: &LearningEvidenceVerifierV1,
    principal: &str,
    role: LearningEvidenceRoleV1,
    seed: u8,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let mut evidence = SignedLearningEvidenceV1 {
        evidence_id: id(&format!("evidence:{principal}")),
        principal_id: id(principal),
        role,
        trust_digest: verifier.trust_digest(),
        scope_digest: verifier.scope_digest(),
        objective_digest: verifier.objective_digest(),
        authority_epoch: verifier.authority_epoch(),
        issued_at: 50,
        expires_at: 10_000,
        payload_digest: Digest32::of_bytes(payload),
        signature: [0; 64],
    };
    evidence.signature = SigningKey::from_bytes(&[seed; 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

fn authentic_owner_prices(
    registry: &DurablePromptRegistry,
) -> TestResult<(VerifiedPricedPromptCandidatesV2, LearningEvidenceVerifierV1)> {
    let candidates = enumerate_verified_factors_v2(
        registry.registry()?,
        PromptEnumerationRequestV1 {
            set_id: id("set:verified-owner"),
            objective_digest: digest("objective"),
            state_digest: digest("state"),
            generation_vector_digest: digest("generation-vector"),
            model_tuple: model_tuple(),
            now_unix_ms: 100,
            required_factor_ids: vec![id("factor:a"), id("factor:b")],
            maximum_candidates: 2,
            selection_grammar_digest: digest("grammar"),
        },
    )?;
    let scope = candidates.scope_digest();
    let signers = [
        ("prompt.optimizer", 7, LearningEvidenceRoleV1::Generator),
        ("evaluator", 8, LearningEvidenceRoleV1::Evaluator),
    ]
    .into_iter()
    .map(|(name, seed, role)| {
        let key = SigningKey::from_bytes(&[seed; 32])
            .verifying_key()
            .to_bytes();
        TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: id(name),
                credential_chain_digest: digest(name),
                signing_key_digest: Digest32::of_bytes(&key),
                scope_digest: scope,
                authority_epoch: 1,
                authenticated_at: 1,
                expires_at: 10_000,
            },
            controller_id: id(&format!("controller:{name}")),
            verifying_key: key,
            roles: vec![role],
            revoked_at: None,
        }
    })
    .collect();
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: digest("objective"),
        authority_epoch: 1,
        signers,
    })?;
    let value = candidates.canonical();
    let completeness = CandidateSetCompletenessReceiptV1 {
        set_id: value.receipt.set_id.clone(),
        state_digest: value.receipt.state_digest,
        generator_id: id("prompt.optimizer"),
        generator_code_digest: digest("generator-code"),
        grammar_digest: value.receipt.selection_grammar_digest,
        hard_filter_digest: digest("filters"),
        truncation_digest: digest("truncation"),
        candidates_digest: value.candidates_digest,
        candidate_count: 2,
        omitted_count_bound: 0,
        canonical_order_digest: value.canonical_order_digest,
        complete_for_generator: true,
    };
    let completeness_evidence = sign_owner_evidence(
        &verifier,
        "prompt.optimizer",
        LearningEvidenceRoleV1::Generator,
        /*seed*/ 7,
        &candidate_completeness_signing_payload_v1(&completeness)?,
    );
    let policy = PromptPricingPolicyV1 {
        policy_id: id("policy:verified-owner"),
        token_cost_per_token_q32: FixedQ32::ZERO,
        latency_cost_per_micro_q32: FixedQ32::ZERO,
        interference_cost_per_ppm_q32: FixedQ32::ZERO,
        downside_weight_q32: FixedQ32::ZERO,
        minimum_support_count: 1,
        maximum_interference_ppm: 0,
    };
    let policy_digest = policy.digest()?;
    let prices = value
        .candidates
        .iter()
        .map(|candidate| {
            let utility = FixedQ32::from_raw(100);
            let mut evidence = PromptPricingEvidenceV1 {
                factor_id: candidate.factor_id.clone(),
                state_digest: value.receipt.state_digest,
                model_tuple_digest: value.model_tuple.digest(),
                expected_incremental_utility_q32: utility,
                downside_q32: FixedQ32::ZERO,
                confidence_lower_q32: utility,
                confidence_upper_q32: utility,
                support_count: 1,
                latency_cost_micros: 0,
                interference_ppm: 0,
                context_crowding_cost_q32: FixedQ32::ZERO,
                privacy_cost_q32: FixedQ32::ZERO,
                instability_cost_q32: FixedQ32::ZERO,
                future_context_option_cost_q32: FixedQ32::ZERO,
                support_audit_digest: digest("support-audit"),
                evidence: completeness_evidence.clone(),
            };
            evidence.evidence = sign_owner_evidence(
                &verifier,
                "evaluator",
                LearningEvidenceRoleV1::Evaluator,
                /*seed*/ 8,
                &pricing_evidence_signing_payload_v1(&evidence),
            );
            BoundPromptPricingEvidenceV2 {
                candidate_set_digest: value.candidates_digest,
                registry_snapshot_digest: value.registry_snapshot.snapshot_digest,
                generation_vector_digest: value.generation_vector_digest,
                realization_id: candidate.realization.realization_id.clone(),
                realization_binding_digest: candidate.binding_digest,
                pricing_policy_digest: policy_digest,
                evidence,
            }
        })
        .collect();
    let priced = price_verified_factors_v2(
        candidates,
        &completeness,
        &completeness_evidence,
        prices,
        &verifier,
        &policy,
        /*now_unix_ms*/ 100,
    )?;
    Ok((priced, verifier))
}

fn portfolio_request() -> PromptPortfolioRequestV1 {
    PromptPortfolioRequestV1 {
        portfolio_id: id("portfolio:verified-owner"),
        graph_query_id: id("query:verified-owner"),
        token_budget: 2,
        maximum_selected_factors: 2,
        requested_valid_until_unix_ms: 5_000,
    }
}

fn exercise_request() -> PromptExerciseRequestV1 {
    PromptExerciseRequestV1 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        current_state_digest: digest("state"),
        generation_vector_digest: digest("generation-vector"),
        model_tuple: model_tuple(),
        now_unix_ms: 200,
        wait_value_q32: FixedQ32::ZERO,
        policy_digest: digest("exercise-policy"),
    }
}

#[test]
fn relation_only_source_drift_rejects_co_selected_unchanged_realizations() -> TestResult {
    for kind in [
        PromptFactorRelationKind::Complements,
        PromptFactorRelationKind::Conflicts,
    ] {
        let temp = tempfile::tempdir()?;
        let (mut registry, _tuple, authority, signing_key, now) =
            registry_fixture(&temp.path().join("registry"), &[1]);
        register_second_factor(&mut registry, &authority, &signing_key, now);
        let (priced, verifier) = authentic_owner_prices(&registry)?;
        let graph = graph(&["factor:a", "factor:b"], Vec::new());
        let selected = select_verified_portfolio_v2(
            &priced,
            &graph,
            Vec::new(),
            &verifier,
            portfolio_request(),
            /*now_unix_ms*/ 100,
        )?;
        assert_eq!(
            selected.canonical().receipt.factor_ids,
            vec![id("factor:a"), id("factor:b")]
        );
        let live = exercise_verified_portfolio_v2(
            registry.registry()?,
            &selected,
            &graph,
            &verifier,
            exercise_request(),
        )?;
        assert_eq!(live.decision, PromptExerciseActionV1::Exercise);
        assert!(!live.authority.grants_any());
        registry.register_factor_relation(PromptFactorRelation {
            relation_id: id("relation:a:b:drift"),
            left_factor_id: id("factor:a"),
            right_factor_id: id("factor:b"),
            kind,
            evidence_digest: digest("relation evidence"),
        })?;
        let snapshot = registry.snapshot_v2(digest("generation-vector"), &model_tuple())?;
        assert_ne!(
            snapshot.snapshot_digest,
            selected.context().registry_snapshot_digest()
        );
        assert_eq!(
            registry
                .read_compatible_v2(
                    &snapshot,
                    digest("generation-vector"),
                    &model_tuple(),
                    /*now_unix_ms*/ 200,
                    selected.canonical().receipt.factor_ids.clone(),
                    /*maximum_results*/ 2,
                )?
                .bindings,
            selected
                .canonical()
                .selected
                .iter()
                .map(|binding| binding.realization.clone())
                .collect::<Vec<_>>()
        );
        assert_eq!(
            exercise_verified_portfolio_v2(
                registry.registry()?,
                &selected,
                &graph,
                &verifier,
                exercise_request(),
            ),
            Err(VerifiedPromptErrorV2::Stale)
        );
    }
    Ok(())
}

#[test]
fn exercise_rejects_registered_conflict_in_fresh_recomputed_portfolio() -> TestResult {
    let temp = tempfile::tempdir()?;
    let (mut registry, _tuple, authority, signing_key, now) =
        registry_fixture(&temp.path().join("registry"), &[1]);
    register_second_factor(&mut registry, &authority, &signing_key, now);
    registry.register_factor_relation(PromptFactorRelation {
        relation_id: id("relation:a:b:conflict"),
        left_factor_id: id("factor:a"),
        right_factor_id: id("factor:b"),
        kind: PromptFactorRelationKind::Conflicts,
        evidence_digest: digest("registered conflict"),
    })?;
    let (priced, verifier) = authentic_owner_prices(&registry)?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let selected = select_verified_portfolio_v2(
        &priced,
        &graph,
        Vec::new(),
        &verifier,
        portfolio_request(),
        /*now_unix_ms*/ 100,
    )?;
    assert_eq!(
        selected.canonical().receipt.factor_ids,
        vec![id("factor:a"), id("factor:b")]
    );
    assert_eq!(
        registry
            .snapshot_v2(digest("generation-vector"), &model_tuple())?
            .snapshot_digest,
        selected.context().registry_snapshot_digest()
    );
    assert_eq!(
        verify_selected_prompt_portfolio_v2(
            selected.canonical().clone(),
            selected.context().clone()
        )?,
        selected
    );
    assert_eq!(
        exercise_verified_portfolio_v2(
            registry.registry()?,
            &selected,
            &graph,
            &verifier,
            exercise_request(),
        ),
        Err(VerifiedPromptErrorV2::Stale)
    );
    let mut request = portfolio_request();
    request.maximum_selected_factors = 1;
    let single = select_verified_portfolio_v2(
        &priced,
        &graph,
        Vec::new(),
        &verifier,
        request,
        /*now_unix_ms*/ 100,
    )?;
    assert_eq!(single.canonical().receipt.factor_ids.len(), 1);
    assert_eq!(
        exercise_verified_portfolio_v2(
            registry.registry()?,
            &single,
            &graph,
            &verifier,
            exercise_request(),
        )?
        .decision,
        PromptExerciseActionV1::Exercise
    );
    Ok(())
}

#[test]
fn empty_portfolio_preserves_no_intervention_after_registry_drift() -> TestResult {
    let temp = tempfile::tempdir()?;
    let (mut registry, _tuple, authority, signing_key, now) =
        registry_fixture(&temp.path().join("registry"), &[1]);
    register_second_factor(&mut registry, &authority, &signing_key, now);
    let (priced, verifier) = authentic_owner_prices(&registry)?;
    let graph = graph(&["factor:a", "factor:b"], Vec::new());
    let mut request = portfolio_request();
    request.token_budget = 0;
    let selected = select_verified_portfolio_v2(
        &priced,
        &graph,
        Vec::new(),
        &verifier,
        request,
        /*now_unix_ms*/ 100,
    )?;
    assert!(selected.canonical().selected.is_empty());
    registry.register_factor_relation(PromptFactorRelation {
        relation_id: id("relation:a:b:conflict"),
        left_factor_id: id("factor:a"),
        right_factor_id: id("factor:b"),
        kind: PromptFactorRelationKind::Conflicts,
        evidence_digest: digest("registered conflict"),
    })?;
    let decision = exercise_verified_portfolio_v2(
        registry.registry()?,
        &selected,
        &graph,
        &verifier,
        exercise_request(),
    )?;
    assert_eq!(decision.decision, PromptExerciseActionV1::NoIntervention);
    assert!(!decision.authority.grants_any());
    Ok(())
}
