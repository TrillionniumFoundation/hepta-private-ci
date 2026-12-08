use super::*;
use crate::canonical::EnumeratedPromptCandidatesV1;
use crate::canonical::PricedPromptCandidateV1;
use crate::canonical::PromptCandidateBindingV1;
use crate::canonical::PromptCandidateSetReceiptV1;
use crate::canonical::PromptConfidenceIntervalV1;
use crate::canonical::PromptPricingReceiptV1;
use codex_hepta_prompt_registry::PromptModelTupleV2;
use codex_hepta_prompt_registry::PromptRealizationBindingV2;
use codex_hepta_prompt_registry::PromptRoleV2;
use codex_hepta_types::AuthorityPosture;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|_| panic!("invalid id"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn model_tuple_digest() -> Digest32 {
    PromptModelTupleV2 {
        model_id: id("model"),
        model_version: "v1".to_owned(),
        model_digest: digest("model-digest"),
        tokenizer_digest: digest("tokenizer"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tools"),
        context_profile_digest: digest("context"),
        locale_id: id("locale"),
    }
    .digest()
}

fn profile() -> ActionRiskProfileV1 {
    let mut value = ActionRiskProfileV1 {
        profile_id: id("risk-profile"),
        objective_digest: digest("objective"),
        state_digest: digest("state"),
        model_tuple_digest: model_tuple_digest(),
        candidate_set_digest: digest("candidates"),
        pricing_batch_digest: digest("pricing"),
        baseline_id: id("no-change"),
        valid_until_unix_ms: 100,
        policy: ActionRiskPolicyV1 {
            risk_aversion_q32: FixedQ32::from_raw(/*raw*/ 1_i64 << 32),
            downside_weight_q32: FixedQ32::from_raw(/*raw*/ 1_i64 << 32),
            max_abs_covariance_q32: FixedQ32::from_raw(/*raw*/ 10_i64 << 32),
            missing_policy: CovarianceMissingPolicyV1::RejectMissing,
            cost_basis: ResourceCostBasisV1::IncrementalOnly,
        },
        entries: vec![
            ActionRiskEntryV1 {
                action_id: id("action:a"),
                variance_q32: FixedQ32::from_raw(/*raw*/ 1_i64 << 30),
                support_digest: digest("risk:a"),
            },
            ActionRiskEntryV1 {
                action_id: id("action:b"),
                variance_q32: FixedQ32::from_raw(/*raw*/ 1_i64 << 30),
                support_digest: digest("risk:b"),
            },
        ],
        covariance: vec![ActionCovarianceEntryV1 {
            left_action_id: id("action:a"),
            right_action_id: id("action:b"),
            covariance_q32: FixedQ32::from_raw(/*raw*/ 1_i64 << 29),
            support_digest: digest("cov:a:b"),
        }],
        source_evidence_digest: digest("evidence"),
        profile_digest: Digest32::ZERO,
    };
    value.profile_digest = canonical_action_risk_profile_digest(&value);
    value
}

fn priced_candidates() -> PricedPromptCandidatesV1 {
    let model = PromptModelTupleV2 {
        model_id: id("model"),
        model_version: "v1".to_owned(),
        model_digest: digest("model-digest"),
        tokenizer_digest: digest("tokenizer"),
        template_digest: digest("template"),
        tool_schema_digest: digest("tools"),
        context_profile_digest: digest("context"),
        locale_id: id("locale"),
    };
    let candidate_set = EnumeratedPromptCandidatesV1 {
        registry_snapshot: codex_hepta_prompt_registry::PromptRegistrySnapshotV2 {
            revision: codex_hepta_types::Revision::new(/*value*/ 1)
                .unwrap_or_else(|_| panic!("revision")),
            registry_digest: digest("registry"),
            lifecycle_frontier: 1,
            revocation_frontier: 0,
            generation_vector_digest: digest("generation"),
            model_tuple_digest: model.digest(),
            snapshot_digest: digest("snapshot"),
            authority: AuthorityPosture::DENY_ALL,
        },
        model_tuple: model,
        generation_vector_digest: digest("generation"),
        candidates_digest: digest("candidates"),
        canonical_order_digest: digest("order"),
        omitted_count: 0,
        candidates: vec![
            PromptCandidateBindingV1 {
                factor_id: id("factor:a"),
                realization: codex_hepta_prompt_registry::PromptRealizationBindingV2 {
                    realization_id: id("realization:a"),
                    factor_id: id("factor:a"),
                    model_id: id("model"),
                    model_version: "v1".to_owned(),
                    model_digest: digest("model-digest"),
                    tokenizer_digest: digest("tokenizer"),
                    template_digest: digest("template"),
                    tool_schema_digest: digest("tools"),
                    context_profile_digest: digest("context"),
                    locale_id: id("locale"),
                    role: codex_hepta_prompt_registry::PromptRoleV2::DeveloperInstruction,
                    payload_digest: digest("payload:a"),
                    token_cost: 4,
                    expires_unix_ms: Some(100),
                },
                binding_digest: digest("binding:a"),
            },
            PromptCandidateBindingV1 {
                factor_id: id("factor:b"),
                realization: codex_hepta_prompt_registry::PromptRealizationBindingV2 {
                    realization_id: id("realization:b"),
                    factor_id: id("factor:b"),
                    model_id: id("model"),
                    model_version: "v1".to_owned(),
                    model_digest: digest("model-digest"),
                    tokenizer_digest: digest("tokenizer"),
                    template_digest: digest("template"),
                    tool_schema_digest: digest("tools"),
                    context_profile_digest: digest("context"),
                    locale_id: id("locale"),
                    role: codex_hepta_prompt_registry::PromptRoleV2::DeveloperInstruction,
                    payload_digest: digest("payload:b"),
                    token_cost: 4,
                    expires_unix_ms: Some(100),
                },
                binding_digest: digest("binding:b"),
            },
        ],
        receipt: PromptCandidateSetReceiptV1 {
            set_id: id("candidate-set"),
            objective_digest: digest("objective"),
            state_digest: digest("state"),
            registry_digest: digest("registry"),
            candidate_factor_ids: vec![id("factor:a"), id("factor:b")],
            selection_grammar_digest: digest("grammar"),
            receipt_digest: digest("candidate-receipt"),
            authority: AuthorityPosture::DENY_ALL,
        },
    };
    let price = |factor: &str, gain: i64, receipt: &str| PromptPricingReceiptV1 {
        factor_id: id(factor),
        state_digest: digest("state"),
        expected_utility_q32: FixedQ32::from_raw(/*raw*/ gain << 32),
        downside_q32: FixedQ32::ZERO,
        token_cost: 4,
        latency_cost_micros: 1,
        interference_ppm: 0,
        confidence_interval: PromptConfidenceIntervalV1 {
            lower_q32: FixedQ32::ZERO,
            upper_q32: FixedQ32::from_raw(/*raw*/ gain << 32),
            support_count: 2,
            support_audit_digest: digest("support"),
        },
        receipt_digest: digest(receipt),
        authority: AuthorityPosture::DENY_ALL,
    };
    PricedPromptCandidatesV1 {
        candidates: candidate_set,
        completeness_digest: digest("completeness"),
        pricing_policy_digest: digest("pricing-policy"),
        rows: vec![
            PricedPromptCandidateV1 {
                binding: PromptCandidateBindingV1 {
                    factor_id: id("factor:a"),
                    realization: PromptRealizationBindingV2 {
                        realization_id: id("realization:a"),
                        factor_id: id("factor:a"),
                        model_id: id("model"),
                        model_version: "v1".to_owned(),
                        model_digest: digest("model-digest"),
                        tokenizer_digest: digest("tokenizer"),
                        template_digest: digest("template"),
                        tool_schema_digest: digest("tools"),
                        context_profile_digest: digest("context"),
                        locale_id: id("locale"),
                        role: PromptRoleV2::DeveloperInstruction,
                        payload_digest: digest("payload:a"),
                        token_cost: 4,
                        expires_unix_ms: Some(100),
                    },
                    binding_digest: digest("binding:a"),
                },
                pricing: price("factor:a", 8, "price:a"),
                net_utility_q32: FixedQ32::from_raw(/*raw*/ 8_i64 << 32),
            },
            PricedPromptCandidateV1 {
                binding: PromptCandidateBindingV1 {
                    factor_id: id("factor:b"),
                    realization: PromptRealizationBindingV2 {
                        realization_id: id("realization:b"),
                        factor_id: id("factor:b"),
                        model_id: id("model"),
                        model_version: "v1".to_owned(),
                        model_digest: digest("model-digest"),
                        tokenizer_digest: digest("tokenizer"),
                        template_digest: digest("template"),
                        tool_schema_digest: digest("tools"),
                        context_profile_digest: digest("context"),
                        locale_id: id("locale"),
                        role: PromptRoleV2::DeveloperInstruction,
                        payload_digest: digest("payload:b"),
                        token_cost: 4,
                        expires_unix_ms: Some(100),
                    },
                    binding_digest: digest("binding:b"),
                },
                pricing: price("factor:b", 7, "price:b"),
                net_utility_q32: FixedQ32::from_raw(/*raw*/ 7_i64 << 32),
            },
        ],
        pricing_set_digest: digest("pricing"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn input() -> ResourcePortfolioInputV1 {
    ResourcePortfolioInputV1 {
        objective_digest: digest("objective"),
        state_digest: digest("state"),
        model_tuple_digest: model_tuple_digest(),
        candidate_set_digest: digest("candidates"),
        pricing_batch_digest: digest("pricing"),
        profile: profile(),
        priced_candidates: priced_candidates(),
        actions: vec![
            ResourceActionSpecV1 {
                action_id: id("action:a"),
                factor_id: id("factor:a"),
                resources: ResourceVectorV1 {
                    tokens: 4,
                    ..ResourceVectorV1::default()
                },
                admitted: true,
                legal: true,
                support_digest: digest("action:a"),
            },
            ResourceActionSpecV1 {
                action_id: id("action:b"),
                factor_id: id("factor:b"),
                resources: ResourceVectorV1 {
                    tokens: 4,
                    ..ResourceVectorV1::default()
                },
                admitted: true,
                legal: true,
                support_digest: digest("action:b"),
            },
        ],
        budget: ResourceBudgetV1 {
            budget_id: id("budget"),
            limits: ResourceVectorV1 {
                tokens: 4,
                ..ResourceVectorV1::default()
            },
            maximum_selected: 2,
            valid_until_unix_ms: 100,
        },
        now_unix_ms: 1,
    }
}

#[test]
fn selects_one_action_under_incremental_budget_and_denies_authority() {
    let result = select_resource_portfolio_shadow_v1(input())
        .unwrap_or_else(|error| panic!("selection: {error}"));
    assert_eq!(result.selected_action_ids, vec![id("action:a")]);
    assert_eq!(result.aggregate_resources.tokens, 4);
    assert_eq!(result.disposition, ResourcePortfolioDispositionV1::Selected);
    assert!(!result.authority.grants_any());
}

#[test]
fn positive_covariance_prevents_second_action_when_budget_allows_only_one() {
    let mut request = input();
    request.budget.limits.tokens = 8;
    request.profile.covariance[0].covariance_q32 = FixedQ32::from_raw(/*raw*/ 8_i64 << 32);
    request.profile.profile_digest = canonical_action_risk_profile_digest(&request.profile);
    let result = select_resource_portfolio_shadow_v1(request)
        .unwrap_or_else(|error| panic!("selection: {error}"));
    assert_eq!(result.selected_action_ids, vec![id("action:a")]);
}

#[test]
fn no_change_is_explicit_when_all_candidates_are_non_positive() {
    let mut request = input();
    request.priced_candidates.rows[0]
        .pricing
        .expected_utility_q32 = FixedQ32::ZERO;
    request.priced_candidates.rows[1]
        .pricing
        .expected_utility_q32 = FixedQ32::ZERO;
    let result = select_resource_portfolio_shadow_v1(request)
        .unwrap_or_else(|error| panic!("selection: {error}"));
    assert!(result.selected_action_ids.is_empty());
    assert_eq!(result.disposition, ResourcePortfolioDispositionV1::NoChange);
    assert_eq!(result.baseline_id, id("no-change"));
}

#[test]
fn profile_digest_drift_is_rejected() {
    let mut request = input();
    request.profile.policy.risk_aversion_q32 = FixedQ32::ZERO;
    assert_eq!(
        select_resource_portfolio_shadow_v1(request),
        Err(ResourcePortfolioError::ProfileDigestMismatch)
    );
}

#[test]
fn missing_covariance_fails_closed() {
    let mut request = input();
    request.profile.covariance.clear();
    request.profile.profile_digest = canonical_action_risk_profile_digest(&request.profile);
    assert!(matches!(
        select_resource_portfolio_shadow_v1(request),
        Err(ResourcePortfolioError::MissingCovariance(_, _))
    ));
}
