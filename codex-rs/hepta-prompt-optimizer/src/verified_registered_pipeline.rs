use super::*;

/// Capture the complete source from the same live registry as the V2 snapshot.
pub fn enumerate_registered_factors_v3(
    registry: &PromptRegistry,
    request: PromptEnumerationRequestV1,
) -> Result<RegisteredEnumeratedPromptCandidatesV3, VerifiedPromptErrorV2> {
    let verified = enumerate_verified_factors_v2(registry, request)?;
    let value = verified.canonical();
    let source = RegisteredPromptSourceContextV3 {
        factor_graph: registry.factor_graph_source_v1(),
        snapshot_digest: value.registry_snapshot.snapshot_digest,
        candidate_receipt_digest: value.receipt.receipt_digest,
    };
    source::validate_enumerated_source(value, &source)?;
    Ok(RegisteredEnumeratedPromptCandidatesV3 { verified, source })
}

/// Reopen raw candidates only with the context produced by live V3 enumeration.
pub fn verify_registered_prompt_candidates_v3(
    value: EnumeratedPromptCandidatesV1,
    source: RegisteredPromptSourceContextV3,
) -> Result<RegisteredEnumeratedPromptCandidatesV3, VerifiedPromptErrorV2> {
    source::validate_enumerated_source(&value, &source)?;
    let verified = verify_enumerated_prompt_candidates_v2(value)?;
    Ok(RegisteredEnumeratedPromptCandidatesV3 { verified, source })
}

/// Preserve exact owner binding through existing authenticated V2 pricing.
#[allow(clippy::too_many_arguments)]
pub fn price_registered_factors_v3(
    candidates: RegisteredEnumeratedPromptCandidatesV3,
    completeness: &CandidateSetCompletenessReceiptV1,
    completeness_evidence: &SignedLearningEvidenceV1,
    pricing_evidence: Vec<BoundPromptPricingEvidenceV2>,
    verifier: &LearningEvidenceVerifierV1,
    policy: &PromptPricingPolicyV1,
    now_unix_ms: u64,
) -> Result<RegisteredPricedPromptCandidatesV3, VerifiedPromptErrorV2> {
    source::validate_enumerated_source(candidates.canonical(), &candidates.source)?;
    let verified = price_verified_factors_v2(
        candidates.verified,
        completeness,
        completeness_evidence,
        pricing_evidence,
        verifier,
        policy,
        now_unix_ms,
    )?;
    source::validate_priced_source(verified.canonical(), &candidates.source)?;
    Ok(RegisteredPricedPromptCandidatesV3 {
        verified,
        source: candidates.source,
    })
}

/// Require the exact registered graph baseline and every candidate node before
/// the existing V2 pair verifier and canonical solver are allowed to select.
pub fn select_registered_portfolio_v3(
    priced: &RegisteredPricedPromptCandidatesV3,
    graph: &KnowledgeGenerationV2,
    pair_evidence: Vec<BoundPromptPairUtilityEvidenceV2>,
    verifier: &LearningEvidenceVerifierV1,
    request: PromptPortfolioRequestV1,
    now_unix_ms: u64,
) -> Result<RegisteredSelectedPromptPortfolioV3, VerifiedPromptErrorV2> {
    let candidates = &priced.canonical().candidates;
    source::validate_priced_source(priced.canonical(), &priced.source)?;
    graph
        .validate()
        .map_err(|error| VerifiedPromptErrorV2::KnowledgeGraph(error.to_string()))?;
    let owner_source_digest = source::validate_graph_source(candidates, &priced.source, graph)?;
    if candidates.candidates.iter().any(|candidate| {
        graph
            .nodes
            .binary_search_by(|node| node.node_id.cmp(&candidate.factor_id))
            .is_err()
    }) {
        return Err(VerifiedPromptErrorV2::KnowledgeGraph(
            "candidate missing from complete interaction graph".to_owned(),
        ));
    }
    let verified = select_verified_portfolio_v2(
        &priced.verified,
        graph,
        pair_evidence,
        verifier,
        request,
        now_unix_ms,
    )?;
    let value = verified.canonical();
    let mut receipt = RegisteredPromptPortfolioReceiptV3 {
        registry_digest: candidates.registry_snapshot.registry_digest,
        registry_snapshot_digest: priced.source.snapshot_digest,
        candidate_receipt_digest: priced.source.candidate_receipt_digest,
        owner_source_digest,
        owner_interaction_digest: receipt::owner_interaction_digest(
            owner_source_digest,
            value.receipt.interaction_digest,
        ),
        receipt_digest: Digest32::ZERO,
        authority: AuthorityPosture::DENY_ALL,
    };
    receipt.receipt_digest = receipt.compute_receipt_digest(value);
    let context = RegisteredPromptPortfolioContextV3 {
        verified: verified.context().clone(),
        source: priced.source.clone(),
        receipt,
    };
    receipt::validate_selected_owner(value, &context.receipt, &context)?;
    Ok(RegisteredSelectedPromptPortfolioV3 { verified, context })
}

/// Reopen only the original complete proposal, with both opaque V2/V3 contexts.
pub fn verify_registered_selected_portfolio_v3(
    value: SelectedPromptPortfolioV1,
    owner_receipt: RegisteredPromptPortfolioReceiptV3,
    context: RegisteredPromptPortfolioContextV3,
) -> Result<RegisteredSelectedPromptPortfolioV3, VerifiedPromptErrorV2> {
    receipt::validate_selected_owner(&value, &owner_receipt, &context)?;
    let verified = verify_selected_prompt_portfolio_v2(value, context.verified.clone())?;
    Ok(RegisteredSelectedPromptPortfolioV3 { verified, context })
}

/// Preserve the owner chain at the final-use boundary while retaining every V2
/// trust, scope, graph, deadline, live snapshot and registered conflict check.
pub fn exercise_registered_portfolio_v3(
    registry: &PromptRegistry,
    portfolio: &RegisteredSelectedPromptPortfolioV3,
    graph: &KnowledgeGenerationV2,
    verifier: &LearningEvidenceVerifierV1,
    request: PromptExerciseRequestV1,
) -> Result<RegisteredPromptExerciseDecisionV3, VerifiedPromptErrorV2> {
    receipt::validate_selected_owner(
        portfolio.canonical(),
        portfolio.receipt(),
        &portfolio.context,
    )?;
    let value =
        exercise_verified_portfolio_v2(registry, &portfolio.verified, graph, verifier, request)?;
    let mut decision = RegisteredPromptExerciseDecisionV3 {
        value,
        portfolio_receipt_digest: portfolio.receipt().receipt_digest,
        receipt_digest: Digest32::ZERO,
    };
    decision.receipt_digest = decision.compute_receipt_digest();
    Ok(decision)
}
