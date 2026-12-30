use crate::policy::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("invalid fixture id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn inputs() -> (
    PromptCandidateSetBundleV1,
    Vec<PromptCausalEstimateV1>,
    Vec<PromptFactorCostV1>,
) {
    let objective = PromptObjectiveContextV1 {
        objective_digest: digest("objective"),
        state_digest: digest("state"),
        selection_grammar_digest: digest("grammar"),
    };
    let model = PromptModelProfileV1 {
        profile_digest: digest("model"),
        tokenizer_digest: digest("tokenizer"),
        system_template_digest: digest("template"),
        tool_schema_digest: digest("tools"),
        context_profile_digest: digest("context"),
    };
    let mut registry = PromptRegistrySnapshotV1 {
        registry_digest: digest("registry"),
        source_evidence_digest: digest("registry-evidence"),
        factors: ["factor:a", "factor:b"]
            .into_iter()
            .map(|factor| PromptFactorSnapshotV1 {
                factor_id: id(factor),
                realization_id: id(&format!("realization:{factor}")),
                admitted: true,
                legal: true,
                objective_scope_digest: Some(objective.objective_digest),
                model_profile_digest: Some(model.profile_digest),
                realization_context_digest: digest(factor),
                token_upper_bound: 4,
                support_reference_digest: digest("factor-evidence"),
            })
            .collect(),
    };
    let candidates = enumerate_factors_audited(&registry, &objective, &model)
        .unwrap_or_else(|error| panic!("enumeration failed: {error}"));
    registry.factors.reverse();
    assert_eq!(
        enumerate_factors_audited(&registry, &objective, &model),
        Ok(candidates.clone())
    );
    assert_eq!(
        enumerate_factors(&registry, &objective, &model),
        Ok(candidates.receipt.clone())
    );

    let estimates = candidates
        .audit
        .bindings
        .iter()
        .map(|binding| PromptCausalEstimateV1 {
            factor_id: binding.factor_id.clone(),
            candidate_set_digest: candidates.audit.candidate_set_digest,
            registry_digest: candidates.receipt.registry_digest,
            state_digest: candidates.receipt.state_digest,
            model_profile_digest: binding.model_profile_digest,
            realization_context_digest: binding.realization_context_digest,
            incremental_recursive_utility_q32: FixedQ32::from_raw(/*raw*/ 10),
            downside_q32: FixedQ32::ZERO,
            confidence_interval: PromptConfidenceIntervalV1 {
                lower_q32: FixedQ32::from_raw(/*raw*/ 8),
                upper_q32: FixedQ32::from_raw(/*raw*/ 12),
                confidence_ppm: 900_000,
                support_digest: digest("confidence-evidence"),
                scope_digest: digest("confidence-scope"),
            },
            causal_support_digest: digest("causal-evidence"),
        })
        .collect();
    let costs = candidates
        .receipt
        .candidate_factor_ids
        .iter()
        .map(|factor_id| PromptFactorCostV1 {
            factor_id: factor_id.clone(),
            token_cost: 4,
            latency_cost_micros: 10,
            interference_ppm: 0,
            token_utility_cost_q32: FixedQ32::from_raw(/*raw*/ 1),
            latency_utility_cost_q32: FixedQ32::ZERO,
            context_crowding_cost_q32: FixedQ32::ZERO,
            instruction_interference_cost_q32: FixedQ32::ZERO,
            privacy_cost_q32: FixedQ32::ZERO,
            instability_cost_q32: FixedQ32::ZERO,
            future_context_option_value_cost_q32: FixedQ32::ZERO,
            resource_cost_q32: FixedQ32::ZERO,
            cost_support_digest: digest("cost-evidence"),
        })
        .collect();
    (candidates, estimates, costs)
}

#[test]
fn restored_public_policy_pipeline_is_deterministic_and_authority_free() {
    let (candidates, estimates, costs) = inputs();
    let pricing = price_factors_audited(&candidates, &estimates, &costs)
        .unwrap_or_else(|error| panic!("pricing failed: {error}"));
    assert_eq!(
        price_factors(&candidates.receipt, &estimates, &costs),
        Ok(pricing.receipts.clone())
    );
    let interactions = PromptInteractionGraphV1 {
        candidate_set_digest: candidates.audit.candidate_set_digest,
        candidate_factor_ids: candidates.receipt.candidate_factor_ids.clone(),
        missing_interaction_policy: PromptMissingInteractionPolicyV1::AssumeZero,
        edges: Vec::new(),
        hard_constraints: Vec::new(),
        source_evidence_digest: digest("interaction-evidence"),
    };
    let budget = PromptPortfolioBudgetV1 {
        portfolio_id: id("portfolio"),
        token_budget: 8,
        maximum_selected_factors: 2,
        valid_until_unix_ms: 100,
    };
    let portfolio = select_portfolio_audited(&pricing, &interactions, &budget)
        .unwrap_or_else(|error| panic!("selection failed: {error}"));
    assert_eq!(
        select_portfolio(&pricing.receipts, &interactions, &budget),
        Ok(portfolio.receipt.clone())
    );
    assert_eq!(
        portfolio.receipt.factor_ids,
        candidates.receipt.candidate_factor_ids
    );
    assert_eq!(
        portfolio.receipt.expected_utility_q32,
        FixedQ32::from_raw(/*raw*/ 18)
    );
    let boundary = RegisteredPromptBoundaryV1 {
        decision_boundary: PromptDecisionBoundaryV1::BeforeModelOrToolDispatch,
        portfolio_digest: digest_portfolio_receipt(&portfolio.receipt),
        candidate_set_digest: candidates.audit.candidate_set_digest,
        registry_digest: candidates.receipt.registry_digest,
        model_profile_digest: candidates.audit.model_profile_digest,
        registered_state_digest: candidates.receipt.state_digest,
        policy_digest: digest("exercise-policy"),
        boundary_support_digest: digest("boundary-evidence"),
    };
    let state = PromptExerciseStateV1 {
        state_digest: boundary.registered_state_digest,
        registry_digest: boundary.registry_digest,
        model_profile_digest: boundary.model_profile_digest,
        observed_at_unix_ms: budget.valid_until_unix_ms,
        wait_value_q32: FixedQ32::ZERO,
    };
    let decision = exercise(&portfolio.receipt, &boundary, &state)
        .unwrap_or_else(|error| panic!("exercise failed: {error}"));
    assert_eq!(
        decision,
        PromptExerciseDecisionV1 {
            factor_or_portfolio_id: budget.portfolio_id,
            decision_boundary: boundary.decision_boundary,
            exercise_now_value_q32: FixedQ32::from_raw(/*raw*/ 18),
            wait_value_q32: FixedQ32::ZERO,
            decision: PromptExerciseChoiceV1::Exercise,
            policy_digest: boundary.policy_digest,
        }
    );
    for authority in [
        candidates.receipt.authority(),
        pricing.receipts[0].authority(),
        portfolio.receipt.authority(),
        decision.authority(),
    ] {
        assert_eq!(authority, AuthorityPosture::DENY_ALL);
    }
    for (state, expected) in [
        (
            PromptExerciseStateV1 {
                observed_at_unix_ms: 101,
                ..state.clone()
            },
            PolicyError::PortfolioExpired,
        ),
        (
            PromptExerciseStateV1 {
                registry_digest: digest("foreign-registry"),
                ..state.clone()
            },
            PolicyError::RegistryDrift,
        ),
        (
            PromptExerciseStateV1 {
                model_profile_digest: digest("foreign-model"),
                ..state
            },
            PolicyError::ModelProfileDrift,
        ),
    ] {
        assert_eq!(
            exercise(&portfolio.receipt, &boundary, &state),
            Err(expected)
        );
    }
}

#[test]
fn restored_audited_pricing_rejects_registered_token_bound_overrun() {
    let (candidates, estimates, mut costs) = inputs();
    costs[0].token_cost = 5;
    let pricing = price_factors_audited(&candidates, &estimates, &costs)
        .unwrap_or_else(|error| panic!("pricing failed: {error}"));
    assert_eq!(
        pricing.unavailable,
        vec![PromptUnavailablePricingV1 {
            factor_id: costs[0].factor_id.clone(),
            reason: PromptPricingUnavailableReasonV1::RegisteredTokenBoundExceeded,
        }]
    );
    assert_eq!(
        pricing
            .receipts
            .iter()
            .map(|receipt| receipt.factor_id.clone())
            .collect::<Vec<_>>(),
        vec![costs[1].factor_id.clone()]
    );
}

#[test]
fn restored_pricing_reports_current_fixed_q32_overflow() {
    let (candidates, mut estimates, costs) = inputs();
    estimates[0].incremental_recursive_utility_q32 = FixedQ32::from_raw(i64::MIN);
    assert_eq!(
        price_factors_audited(&candidates, &estimates, &costs),
        Err(PolicyError::Arithmetic)
    );
}
