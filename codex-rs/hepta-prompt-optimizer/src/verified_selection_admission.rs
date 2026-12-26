/// Reusable owner/evidence admission shared by the default and source-policy selectors.
struct PromptSelectionAdmissionV2 {
    raw_pair_rows: Vec<PromptPairUtilityEvidenceV1>,
    valid_until_unix_ms: u64,
    evidence_lineage_digest: Digest32,
}

#[allow(clippy::too_many_arguments)]
fn admit_selection_evidence_v2(
    priced: &VerifiedPricedPromptCandidatesV2,
    graph: &KnowledgeGenerationV2,
    pair_evidence: Vec<BoundPromptPairUtilityEvidenceV2>,
    verifier: &LearningEvidenceVerifierV1,
    request: &PromptPortfolioRequestV1,
    now_unix_ms: u64,
) -> Result<PromptSelectionAdmissionV2, VerifiedPromptErrorV2> {
    validate_priced(&priced.value)?;
    validate_verifier_context(priced, verifier)?;
    if request.maximum_selected_factors == 0
        || request.maximum_selected_factors > MAX_CANONICAL_SELECTED_FACTORS
    {
        return Err(VerifiedPromptErrorV2::BoundExceeded(
            "selected factor limit",
        ));
    }
    if request.token_budget > MAX_CANONICAL_TOKEN_BUDGET {
        return Err(VerifiedPromptErrorV2::BoundExceeded("token budget"));
    }
    graph
        .validate()
        .map_err(|error| VerifiedPromptErrorV2::KnowledgeGraph(error.to_string()))?;
    if graph.generation_vector_digest != priced.value.candidates.generation_vector_digest {
        return Err(VerifiedPromptErrorV2::GraphDrift);
    }

    let by_factor = priced
        .value
        .rows
        .iter()
        .map(|row| (row.binding.factor_id.clone(), &row.binding))
        .collect::<BTreeMap<_, _>>();
    let mut raw_pair_rows = Vec::with_capacity(pair_evidence.len());
    let mut seen_pairs = BTreeSet::new();
    let mut lineage_parts = vec![priced.evidence_lineage_digest];
    let mut valid_until = priced.valid_until_unix_ms.min(graph_valid_until(graph)?);

    for bound in pair_evidence {
        let left = by_factor
            .get(&bound.evidence.left_factor_id)
            .ok_or(VerifiedPromptErrorV2::IdentityMismatch("left pair factor"))?;
        let right = by_factor
            .get(&bound.evidence.right_factor_id)
            .ok_or(VerifiedPromptErrorV2::IdentityMismatch("right pair factor"))?;
        let pair = canonical_pair(
            &bound.evidence.left_factor_id,
            &bound.evidence.right_factor_id,
        );
        if !seen_pairs.insert(pair) {
            return Err(VerifiedPromptErrorV2::DuplicateIdentity(
                "pair evidence".to_owned(),
            ));
        }
        if bound.candidate_set_digest != priced.value.candidates.candidates_digest
            || bound.pricing_set_digest != priced.value.pricing_set_digest
            || bound.left_realization_binding_digest != left.binding_digest
            || bound.right_realization_binding_digest != right.binding_digest
            || bound.evidence.graph_generation_digest != graph.generation_digest
            || bound.evidence.state_digest != priced.value.candidates.receipt.state_digest
        {
            return Err(VerifiedPromptErrorV2::IdentityMismatch(
                "pair evidence context",
            ));
        }
        let payload = pair_utility_evidence_signing_payload_v1(&bound.evidence);
        let evaluator = verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                &bound.evidence.evidence,
                &payload,
                now_unix_ms,
            )
            .map_err(|error| VerifiedPromptErrorV2::LearningEvidence(error.to_string()))?;
        if evaluator.controller_id() == &priced.generator_controller_id {
            return Err(VerifiedPromptErrorV2::ControllerCollision);
        }
        lineage_parts.push(evaluator.payload_digest());
        valid_until = valid_until.min(bound.evidence.evidence.expires_at);
        raw_pair_rows.push(bound.evidence);
    }
    if valid_until <= now_unix_ms {
        return Err(VerifiedPromptErrorV2::EvidenceExpired);
    }

    lineage_parts.sort();
    let evidence_lineage_digest =
        digest_lineage(priced.trust_digest, priced.authority_epoch, &lineage_parts);
    Ok(PromptSelectionAdmissionV2 {
        raw_pair_rows,
        valid_until_unix_ms: valid_until,
        evidence_lineage_digest,
    })
}

fn seal_selected_portfolio_v2(
    value: SelectedPromptPortfolioV1,
    priced: &VerifiedPricedPromptCandidatesV2,
    graph: &KnowledgeGenerationV2,
    valid_until: u64,
    evidence_lineage_digest: Digest32,
) -> Result<VerifiedSelectedPromptPortfolioV2, VerifiedPromptErrorV2> {
    let context = selection_context(&value, priced, graph, valid_until, evidence_lineage_digest);
    verify_selected_prompt_portfolio_v2(value, context)
}

fn selection_context(
    value: &SelectedPromptPortfolioV1,
    priced: &VerifiedPricedPromptCandidatesV2,
    graph: &KnowledgeGenerationV2,
    valid_until: u64,
    evidence_lineage_digest: Digest32,
) -> PromptPortfolioVerificationContextV2 {
    PromptPortfolioVerificationContextV2 {
        selected_portfolio_digest: selected_portfolio_digest(value),
        candidate_set_digest: priced.value.candidates.candidates_digest,
        pricing_set_digest: priced.value.pricing_set_digest,
        registry_snapshot_digest: priced.value.candidates.registry_snapshot.snapshot_digest,
        generation_vector_digest: priced.value.candidates.generation_vector_digest,
        model_tuple_digest: priced.value.candidates.model_tuple.digest(),
        graph_generation_digest: graph.generation_digest,
        objective_digest: priced.value.candidates.receipt.objective_digest,
        state_digest: priced.value.candidates.receipt.state_digest,
        scope_digest: priced.scope_digest,
        trust_digest: priced.trust_digest,
        authority_epoch: priced.authority_epoch,
        valid_until_unix_ms: valid_until.min(value.receipt.valid_until_unix_ms),
        evidence_lineage_digest,
    }
}
