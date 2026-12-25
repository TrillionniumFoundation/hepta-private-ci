/// Pair evidence with an evaluator signature over the exact priced set.
/// The original V2 pair signature remains required by the existing selection path.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptPricingBoundPairUtilityEvidenceV2 {
    pub pair: PromptPairUtilityEvidenceV2,
    pub pricing_set_digest: Digest32,
    pub pricing_binding_evidence: SignedLearningEvidenceV1,
}

#[must_use]
pub fn pricing_bound_pair_evidence_signing_payload_v2(
    evidence: &PromptPricingBoundPairUtilityEvidenceV2,
) -> Vec<u8> {
    let mut bytes = b"hepta.prompt-optimizer.pricing-bound-pair-evidence.v2".to_vec();
    bytes.extend_from_slice(evidence.pricing_set_digest.as_array());
    let pair_digest = Digest32::of_bytes(&pair_evidence_signing_payload_v2(&evidence.pair));
    bytes.extend_from_slice(pair_digest.as_array());
    bytes
}

/// Authenticate the exact pricing set and relation signs, then retain every
/// existing V2 selection, evidence, graph, expiry and authority check.
pub fn select_portfolio_pricing_bound_v2(
    priced: &VerifiedPricedPromptCandidatesV2,
    graph: &KnowledgeGenerationV2,
    pair_evidence: Vec<PromptPricingBoundPairUtilityEvidenceV2>,
    verifier: &LearningEvidenceVerifierV1,
    request: PromptPortfolioRequestV1,
    now_unix_ms: u64,
) -> Result<VerifiedSelectedPromptPortfolioV2, VerifiedPromptError> {
    graph
        .validate()
        .map_err(|error| VerifiedPromptError::Graph(format!("{error:?}")))?;
    if pair_evidence.len() > usize::try_from(MAX_CANONICAL_INTERACTION_EDGES).unwrap_or(usize::MAX)
    {
        return Err(VerifiedPromptError::Evidence(
            "pair evidence limit".to_owned(),
        ));
    }
    let requested_pairs = pair_evidence
        .iter()
        .map(|evidence| {
            stable_pair(
                &evidence.pair.left_factor_id,
                &evidence.pair.right_factor_id,
            )
        })
        .collect::<BTreeSet<_>>();
    let mut numeric_relations =
        BTreeMap::<(StableId, StableId), Vec<&codex_hepta_kg::KnowledgeEdgeV2>>::new();
    for edge in &graph.edges {
        let key = stable_pair(&edge.identity.source_node_id, &edge.identity.target_node_id);
        if requested_pairs.contains(&key)
            && matches!(
                edge.identity.relation,
                KnowledgeRelationKindV2::PromptComplements
                    | KnowledgeRelationKindV2::PromptSubstitutes
            )
        {
            numeric_relations.entry(key).or_default().push(edge);
        }
    }
    let mut pairs = Vec::with_capacity(pair_evidence.len());
    for evidence in pair_evidence {
        ensure_digest("pair pricing set", evidence.pricing_set_digest)?;
        if evidence.pricing_set_digest != priced.pricing_set_digest {
            return Err(VerifiedPromptError::Evidence(
                "pair pricing-set binding".to_owned(),
            ));
        }
        let binding = &evidence.pricing_binding_evidence;
        let original = &evidence.pair.evidence;
        if binding.principal_id != original.principal_id
            || binding.issued_at != original.issued_at
            || binding.expires_at != original.expires_at
        {
            return Err(VerifiedPromptError::Evidence(
                "pair pricing-set signer or validity".to_owned(),
            ));
        }
        let payload = pricing_bound_pair_evidence_signing_payload_v2(&evidence);
        verifier
            .verify(
                LearningEvidenceRoleV1::Evaluator,
                binding,
                &payload,
                now_unix_ms,
            )
            .map_err(|error| VerifiedPromptError::Evidence(format!("{error:?}")))?;
        let pair = &evidence.pair;
        let key = stable_pair(&pair.left_factor_id, &pair.right_factor_id);
        let mut relations = numeric_relations
            .get(&key)
            .into_iter()
            .flatten()
            .filter(|edge| edge.validity_digest == pair.edge_validity_digest);
        let relation = relations
            .next()
            .ok_or_else(|| VerifiedPromptError::Evidence("pair numeric relation".to_owned()))?;
        if relations.next().is_some()
            || (relation.identity.relation == KnowledgeRelationKindV2::PromptComplements
                && pair.marginal_utility_q32 < FixedQ32::ZERO)
            || (relation.identity.relation == KnowledgeRelationKindV2::PromptSubstitutes
                && pair.marginal_utility_q32 > FixedQ32::ZERO)
        {
            return Err(VerifiedPromptError::Evidence(
                "pair relation sign or identity".to_owned(),
            ));
        }
        pairs.push(evidence.pair);
    }
    select_portfolio_verified_v2(priced, graph, pairs, verifier, request, now_unix_ms)
}
