/// Compute the exact host trust scope required for generator/evaluator evidence.
#[must_use]
pub fn prompt_evidence_scope_digest_v2(value: &VerifiedEnumeratedPromptCandidatesV2) -> Digest32 {
    value.scope_digest
}

fn evidence_scope_digest(value: &EnumeratedPromptCandidatesV1) -> Digest32 {
    let mut bytes = EVIDENCE_SCOPE_DOMAIN.to_vec();
    for digest in [
        value.receipt.objective_digest,
        value.receipt.state_digest,
        value.registry_snapshot.snapshot_digest,
        value.generation_vector_digest,
        value.model_tuple.digest(),
        value.candidates_digest,
        value.canonical_order_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn digest_lineage(
    trust_digest: Digest32,
    authority_epoch: u64,
    payload_digests: &[Digest32],
) -> Digest32 {
    let mut bytes = EVIDENCE_LINEAGE_DOMAIN.to_vec();
    bytes.extend_from_slice(trust_digest.as_array());
    bytes.extend_from_slice(&authority_epoch.to_be_bytes());
    push_len(&mut bytes, payload_digests.len());
    for digest in payload_digests {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn graph_valid_until(graph: &KnowledgeGenerationV2) -> Result<u64, VerifiedPromptErrorV2> {
    let mut valid_until = u64::MAX;
    for support in graph
        .nodes
        .iter()
        .flat_map(|node| node.supports.iter())
        .chain(graph.edges.iter().flat_map(|edge| edge.supports.iter()))
    {
        if support.tombstoned {
            return Err(VerifiedPromptErrorV2::GraphExpired);
        }
        if let Some(seconds) = support.valid_to_unix_seconds {
            let seconds = u64::try_from(seconds).map_err(|_| {
                VerifiedPromptErrorV2::Corrupt("negative graph validity".to_owned())
            })?;
            valid_until = valid_until.min(seconds.saturating_mul(1_000));
        }
    }
    Ok(valid_until)
}

fn digest_candidate_receipt(
    value: &EnumeratedPromptCandidatesV1,
    candidates_digest: Digest32,
    order_digest: Digest32,
) -> Digest32 {
    crate::canonical::digest_candidate_receipt(
        &value.receipt.set_id,
        value.receipt.objective_digest,
        value.receipt.state_digest,
        value.receipt.registry_digest,
        value.registry_snapshot.snapshot_digest,
        value.model_tuple.digest(),
        value.receipt.selection_grammar_digest,
        &value.receipt.candidate_factor_ids,
        candidates_digest,
        order_digest,
        value.omitted_count,
    )
}

fn digest_pricing_receipt(
    priced: &PricedPromptCandidatesV1,
    row: &crate::canonical::PricedPromptCandidateV1,
) -> Digest32 {
    let pricing = &row.pricing;
    crate::canonical::digest_pricing_receipt(
        &pricing.factor_id,
        pricing.state_digest,
        pricing.expected_utility_q32,
        pricing.downside_q32,
        pricing.token_cost,
        pricing.latency_cost_micros,
        pricing.interference_ppm,
        &pricing.confidence_interval,
        priced.pricing_policy_digest,
        row.binding.binding_digest,
    )
}

fn digest_portfolio_receipt(value: &SelectedPromptPortfolioV1) -> Digest32 {
    let receipt = &value.receipt;
    crate::canonical::digest_portfolio_receipt(
        &receipt.portfolio_id,
        receipt.candidate_set_digest,
        &receipt.factor_ids,
        receipt.interaction_digest,
        receipt.expected_utility_q32,
        receipt.total_token_upper_bound,
        receipt.valid_until_unix_ms,
        value.pricing_set_digest,
        value.graph_generation_digest,
    )
}

fn selected_portfolio_digest(value: &SelectedPromptPortfolioV1) -> Digest32 {
    let mut bytes = b"hepta.prompt-optimizer.selected-context.v2".to_vec();
    bytes.extend_from_slice(value.receipt.receipt_digest.as_array());
    push_len(&mut bytes, value.selected.len());
    for candidate in &value.selected {
        bytes.extend_from_slice(candidate.binding_digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn canonical_pair(left: &StableId, right: &StableId) -> (StableId, StableId) {
    if left <= right {
        (left.clone(), right.clone())
    } else {
        (right.clone(), left.clone())
    }
}

fn require_digest(label: &'static str, digest: Digest32) -> Result<(), VerifiedPromptErrorV2> {
    if digest.is_zero() {
        Err(VerifiedPromptErrorV2::EmptyDigest(label))
    } else {
        Ok(())
    }
}

fn push_len(bytes: &mut Vec<u8>, value: usize) {
    bytes.extend_from_slice(&u64::try_from(value).unwrap_or(u64::MAX).to_be_bytes());
}

#[cfg(test)]
#[path = "verified_tests.rs"]
pub(crate) mod tests;
