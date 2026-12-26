struct PricingBoundPairFixture {
    priced: VerifiedPricedPromptCandidatesV2,
    graph: KnowledgeGenerationV2,
    authority: TestEvidenceAuthority,
    pair: PromptPricingBoundPairUtilityEvidenceV2,
}

fn pricing_bound_pair_support(label: &str) -> codex_hepta_kg::KnowledgeSupportV2 {
    codex_hepta_kg::KnowledgeSupportV2 {
        source_id: id(&format!("support:pricing-bound:{label}")),
        source_revision: Revision::new(/*value*/ 1)
            .unwrap_or_else(|error| panic!("revision: {error}")),
        source_fact_digest: digest(&format!("fact:pricing-bound:{label}")),
        validity_digest: digest(&format!("validity:pricing-bound:{label}")),
        valid_from_unix_seconds: None,
        valid_to_unix_seconds: None,
        tombstoned: false,
    }
}

fn sign_pricing_bound_pair(
    pair: &mut PromptPricingBoundPairUtilityEvidenceV2,
    authority: &TestEvidenceAuthority,
) {
    let payload = pricing_bound_pair_evidence_signing_payload_v2(pair);
    pair.pricing_binding_evidence = signed_evidence(
        &authority.verifier,
        &authority.evaluator_key,
        authority.evaluator_id.clone(),
        LearningEvidenceRoleV1::Evaluator,
        "evidence:pair:pricing-binding",
        &payload,
    );
}

fn pricing_bound_pair_fixture(
    relation: KnowledgeRelationKindV2,
    marginal_raw: i64,
) -> PricingBoundPairFixture {
    let candidates = verified_candidates(&[4, 4]);
    let policy = pricing_policy();
    let authority = evidence_authority(
        /*same_controller*/ false,
        candidates.receipt.objective_digest,
    );
    let (completeness, evidence) = signed_inputs(&candidates, &authority, &policy);
    let priced = price_factors_verified_v2(
        candidates,
        completeness,
        evidence,
        &authority.verifier,
        &policy,
        /*now_unix_ms*/ 100,
    )
    .unwrap_or_else(|error| panic!("pricing: {error}"));
    let left = priced.rows[0].binding.factor_id.clone();
    let right = priced.rows[1].binding.factor_id.clone();
    let graph = codex_hepta_kg::build_complete_generation(
        codex_hepta_types::Generation::new(/*value*/ 1)
            .unwrap_or_else(|error| panic!("generation: {error}")),
        codex_hepta_kg::KnowledgeProjectionInputV2 {
            source_snapshot_digest: digest("pricing-bound-source"),
            generation_vector_digest: priced.candidates.generation_vector_digest,
            graph_profile_digest: digest("pricing-bound-profile"),
            complete_source_cut: true,
            nodes: [&left, &right]
                .into_iter()
                .map(|factor| codex_hepta_kg::KnowledgeNodeV2 {
                    node_id: factor.clone(),
                    node_kind_id: id("kind:prompt-factor"),
                    payload_digest: digest(&format!("node:{factor}")),
                    supports: vec![pricing_bound_pair_support(factor.as_str())],
                })
                .collect(),
            edges: vec![codex_hepta_kg::KnowledgeEdgeV2 {
                identity: codex_hepta_kg::KnowledgeEdgeIdentityV2 {
                    source_node_id: left.clone(),
                    relation,
                    target_node_id: right.clone(),
                },
                confidence: codex_hepta_types::ProbabilityQ32::ONE,
                validity_digest: digest("pricing-bound-edge"),
                supports: vec![pricing_bound_pair_support("edge")],
            }],
        },
    )
    .unwrap_or_else(|error| panic!("graph: {error}"));
    let mut pair = PromptPairUtilityEvidenceV2 {
        left_factor_id: left,
        right_factor_id: right,
        context: priced.context().clone(),
        state_digest: priced.candidates.receipt.state_digest,
        graph_generation_digest: graph.generation_digest,
        edge_validity_digest: digest("pricing-bound-edge"),
        marginal_utility_q32: FixedQ32::from_raw(marginal_raw),
        confidence_lower_q32: FixedQ32::from_raw(marginal_raw),
        confidence_upper_q32: FixedQ32::from_raw(marginal_raw),
        support_audit_digest: digest("pricing-bound-pair-support"),
        evidence: placeholder_evidence(),
    };
    let payload = pair_evidence_signing_payload_v2(&pair);
    pair.evidence = signed_evidence(
        &authority.verifier,
        &authority.evaluator_key,
        authority.evaluator_id.clone(),
        LearningEvidenceRoleV1::Evaluator,
        "evidence:pair:base",
        &payload,
    );
    let mut pair = PromptPricingBoundPairUtilityEvidenceV2 {
        pair,
        pricing_set_digest: priced.pricing_set_digest,
        pricing_binding_evidence: placeholder_evidence(),
    };
    sign_pricing_bound_pair(&mut pair, &authority);
    PricingBoundPairFixture {
        priced,
        graph,
        authority,
        pair,
    }
}

fn pricing_bound_pair_request() -> PromptPortfolioRequestV1 {
    PromptPortfolioRequestV1 {
        portfolio_id: id("portfolio:pricing-bound"),
        graph_query_id: id("query:pricing-bound"),
        token_budget: 8,
        maximum_selected_factors: 2,
        requested_valid_until_unix_ms: 500,
    }
}

fn select_pricing_bound_pair(
    fixture: &PricingBoundPairFixture,
    pair: PromptPricingBoundPairUtilityEvidenceV2,
) -> Result<VerifiedSelectedPromptPortfolioV2, VerifiedPromptError> {
    select_portfolio_pricing_bound_v2(
        &fixture.priced,
        &fixture.graph,
        vec![pair],
        &fixture.authority.verifier,
        pricing_bound_pair_request(),
        /*now_unix_ms*/ 100,
    )
}

#[test]
fn sealed_enumeration_rejects_duplicate_realizations_with_consistent_digests() {
    let candidates = verified_candidates(&[4, 4]);
    assert!(VerifiedEnumeratedPromptCandidatesV2::try_from_v1(candidates.as_v1().clone()).is_ok());
    let mut value = candidates.as_v1().clone();
    value.candidates[1].realization.realization_id =
        value.candidates[0].realization.realization_id.clone();
    value.candidates[1].binding_digest = value.candidates[1].realization.digest();
    value.candidates_digest = digest_candidates(&value.candidates);
    value.canonical_order_digest = digest_candidate_order(&value.candidates);
    value.receipt.receipt_digest = digest_candidate_receipt(&value);
    assert!(matches!(
        VerifiedEnumeratedPromptCandidatesV2::try_from_v1(value),
        Err(VerifiedPromptError::CandidateBinding(_))
    ));
}

#[test]
fn pricing_bound_pair_accepts_both_relations_and_zero_boundaries() {
    for (relation, marginal) in [
        (KnowledgeRelationKindV2::PromptComplements, 5),
        (KnowledgeRelationKindV2::PromptSubstitutes, -5),
        (KnowledgeRelationKindV2::PromptComplements, 0),
        (KnowledgeRelationKindV2::PromptSubstitutes, 0),
    ] {
        let fixture = pricing_bound_pair_fixture(relation, marginal);
        let selected = select_pricing_bound_pair(&fixture, fixture.pair.clone())
            .unwrap_or_else(|error| panic!("bound selection: {error}"));
        assert_eq!(selected.receipt.factor_ids.len(), 2);
        assert_eq!(
            selected.pricing_set_digest,
            fixture.priced.pricing_set_digest
        );
        assert!(!selected.receipt.authority.grants_any());
    }
}

#[test]
fn pricing_bound_pair_rejects_signed_relation_sign_mismatches() {
    for (relation, marginal) in [
        (KnowledgeRelationKindV2::PromptComplements, -5),
        (KnowledgeRelationKindV2::PromptSubstitutes, 5),
    ] {
        let fixture = pricing_bound_pair_fixture(relation, marginal);
        assert!(matches!(
            select_pricing_bound_pair(&fixture, fixture.pair.clone()),
            Err(VerifiedPromptError::Evidence(message))
                if message == "pair relation sign or identity"
        ));
    }
}

#[test]
fn pricing_bound_pair_requires_the_actual_set_and_its_signed_payload() {
    let fixture = pricing_bound_pair_fixture(
        KnowledgeRelationKindV2::PromptComplements,
        /*marginal_raw*/ 5,
    );
    assert!(select_pricing_bound_pair(&fixture, fixture.pair.clone()).is_ok());
    let mut other = fixture.pair.clone();
    other.pricing_set_digest = digest("different-pricing-set");
    sign_pricing_bound_pair(&mut other, &fixture.authority);
    assert!(matches!(
        select_pricing_bound_pair(&fixture, other.clone()),
        Err(VerifiedPromptError::Evidence(message)) if message == "pair pricing-set binding"
    ));
    other.pricing_set_digest = fixture.priced.pricing_set_digest;
    assert!(matches!(
        select_pricing_bound_pair(&fixture, other),
        Err(VerifiedPromptError::Evidence(_))
    ));
    let mut zero = fixture.pair.clone();
    zero.pricing_set_digest = Digest32::ZERO;
    assert!(matches!(
        select_pricing_bound_pair(&fixture, zero),
        Err(VerifiedPromptError::EmptyDigest("pair pricing set"))
    ));
}

#[test]
fn pricing_bound_pair_binds_pair_payload_without_replacing_its_original_signature() {
    let fixture = pricing_bound_pair_fixture(
        KnowledgeRelationKindV2::PromptComplements,
        /*marginal_raw*/ 5,
    );
    let mut changed = fixture.pair.clone();
    changed.pair.marginal_utility_q32 = FixedQ32::from_raw(/*raw*/ 6);
    changed.pair.confidence_lower_q32 = FixedQ32::from_raw(/*raw*/ 6);
    changed.pair.confidence_upper_q32 = FixedQ32::from_raw(/*raw*/ 6);
    let payload = pair_evidence_signing_payload_v2(&changed.pair);
    changed.pair.evidence = signed_evidence(
        &fixture.authority.verifier,
        &fixture.authority.evaluator_key,
        fixture.authority.evaluator_id.clone(),
        LearningEvidenceRoleV1::Evaluator,
        "evidence:pair:changed",
        &payload,
    );
    assert!(matches!(
        select_pricing_bound_pair(&fixture, changed.clone()),
        Err(VerifiedPromptError::Evidence(_))
    ));
    sign_pricing_bound_pair(&mut changed, &fixture.authority);
    assert!(select_pricing_bound_pair(&fixture, changed).is_ok());

    let mut invalid_original = fixture.pair.clone();
    invalid_original.pair.evidence.signature[0] ^= 1;
    assert!(matches!(
        select_pricing_bound_pair(&fixture, invalid_original),
        Err(VerifiedPromptError::Evidence(_))
    ));
}

#[test]
fn pricing_bound_pair_cannot_extend_the_original_evidence_validity() {
    let fixture = pricing_bound_pair_fixture(
        KnowledgeRelationKindV2::PromptComplements,
        /*marginal_raw*/ 5,
    );
    let mut changed = fixture.pair.clone();
    changed.pricing_binding_evidence.expires_at += 1;
    changed.pricing_binding_evidence.signature = fixture
        .authority
        .evaluator_key
        .sign(&changed.pricing_binding_evidence.signing_bytes())
        .to_bytes();
    assert!(matches!(
        select_pricing_bound_pair(&fixture, changed),
        Err(VerifiedPromptError::Evidence(message))
            if message == "pair pricing-set signer or validity"
    ));
}

#[test]
fn original_v2_pair_selection_keeps_its_existing_public_contract() {
    let fixture = pricing_bound_pair_fixture(
        KnowledgeRelationKindV2::PromptComplements,
        /*marginal_raw*/ 5,
    );
    let selected = select_portfolio_verified_v2(
        &fixture.priced,
        &fixture.graph,
        vec![fixture.pair.pair.clone()],
        &fixture.authority.verifier,
        pricing_bound_pair_request(),
        /*now_unix_ms*/ 100,
    )
    .unwrap_or_else(|error| panic!("original selection: {error}"));
    assert_eq!(selected.receipt.factor_ids.len(), 2);
    assert_eq!(
        selected.pricing_set_digest,
        fixture.priced.pricing_set_digest
    );
}
