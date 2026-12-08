use super::*;

pub(super) fn sign_owner_evidence(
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

pub(super) fn authentic_registered_inputs(
    registry: &DurablePromptRegistry,
) -> TestResult<AuthenticInputs> {
    let candidates = enumerate_registered_factors_v3(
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
    Ok(AuthenticInputs {
        candidates,
        completeness,
        completeness_evidence,
        prices,
        verifier,
        policy,
    })
}

pub(super) struct AuthenticInputs {
    pub(super) candidates: RegisteredEnumeratedPromptCandidatesV3,
    pub(super) completeness: CandidateSetCompletenessReceiptV1,
    pub(super) completeness_evidence: SignedLearningEvidenceV1,
    pub(super) prices: Vec<BoundPromptPricingEvidenceV2>,
    pub(super) verifier: LearningEvidenceVerifierV1,
    pub(super) policy: PromptPricingPolicyV1,
}

impl AuthenticInputs {
    pub(super) fn price(&self) -> TestResult<RegisteredPricedPromptCandidatesV3> {
        Ok(price_registered_factors_v3(
            self.candidates.clone(),
            &self.completeness,
            &self.completeness_evidence,
            self.prices.clone(),
            &self.verifier,
            &self.policy,
            /*now_unix_ms*/ 100,
        )?)
    }
}

pub(super) fn portfolio_request() -> PromptPortfolioRequestV1 {
    PromptPortfolioRequestV1 {
        portfolio_id: id("portfolio:verified-owner"),
        graph_query_id: id("query:verified-owner"),
        token_budget: 2,
        maximum_selected_factors: 2,
        requested_valid_until_unix_ms: 5_000,
    }
}

pub(super) fn exercise_request() -> PromptExerciseRequestV1 {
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

pub(super) fn registered_relation_fixture(
    directory: &std::path::Path,
    kind: PromptFactorRelationKind,
) -> DurablePromptRegistry {
    let (mut registry, _tuple, authority, signing_key, now) = registry_fixture(directory, &[1]);
    register_second_factor(&mut registry, &authority, &signing_key, now);
    registry
        .register_factor_relation(PromptFactorRelation {
            relation_id: id("relation:a:b:registered"),
            left_factor_id: id("factor:a"),
            right_factor_id: id("factor:b"),
            kind,
            evidence_digest: digest("registered relation evidence"),
        })
        .expect("register owner relation before freezing candidates");
    registry
}

pub(super) fn owner_graph(registry: &DurablePromptRegistry) -> KnowledgeGenerationV2 {
    let source = registry
        .registry()
        .expect("registry")
        .factor_graph_source_v1();
    build_prompt_factor_projection_v1(
        Generation::new(1).expect("generation"),
        digest("generation-vector"),
        &source,
    )
    .expect("complete sealed owner projection")
    .generation()
    .clone()
}

pub(super) fn rebuild_graph(graph: KnowledgeGenerationV2) -> KnowledgeGenerationV2 {
    build_complete_generation(
        graph.generation,
        KnowledgeProjectionInputV2 {
            source_snapshot_digest: graph.source_snapshot_digest,
            generation_vector_digest: graph.generation_vector_digest,
            graph_profile_digest: graph.graph_profile_digest,
            complete_source_cut: true,
            nodes: graph.nodes,
            edges: graph.edges,
        },
    )
    .expect("internally valid caller-built complete graph")
}

pub(super) fn signed_pair(
    graph: &KnowledgeGenerationV2,
    verifier: &LearningEvidenceVerifierV1,
    priced: &RegisteredPricedPromptCandidatesV3,
) -> BoundPromptPairUtilityEvidenceV2 {
    let edge = graph
        .edges
        .iter()
        .find(|edge| {
            matches!(
                edge.identity.relation,
                KnowledgeRelationKindV2::PromptComplements
                    | KnowledgeRelationKindV2::PromptSubstitutes
            )
        })
        .expect("registered numeric relation");
    let value = FixedQ32::from_raw(-10);
    let placeholder = sign_owner_evidence(
        verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        8,
        b"placeholder",
    );
    let mut evidence = PromptPairUtilityEvidenceV1 {
        left_factor_id: id("factor:a"),
        right_factor_id: id("factor:b"),
        state_digest: digest("state"),
        graph_generation_digest: graph.generation_digest,
        edge_validity_digest: edge.validity_digest,
        marginal_utility_q32: value,
        confidence_lower_q32: value,
        confidence_upper_q32: value,
        support_audit_digest: digest("independent registered pair audit"),
        evidence: placeholder,
    };
    evidence.evidence = sign_owner_evidence(
        verifier,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        8,
        &pair_utility_evidence_signing_payload_v1(&evidence),
    );
    let raw = priced.canonical();
    BoundPromptPairUtilityEvidenceV2 {
        candidate_set_digest: raw.candidates.candidates_digest,
        pricing_set_digest: raw.pricing_set_digest,
        left_realization_binding_digest: raw.rows[0].binding.binding_digest,
        right_realization_binding_digest: raw.rows[1].binding.binding_digest,
        evidence,
    }
}

pub(super) fn two_factor_registry(directory: &std::path::Path) -> DurablePromptRegistry {
    let (mut registry, _tuple, authority, signing_key, now) = registry_fixture(directory, &[1]);
    register_second_factor(&mut registry, &authority, &signing_key, now);
    registry
}
