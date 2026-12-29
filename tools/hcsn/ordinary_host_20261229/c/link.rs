// For this narrow profile the common, precommitted support is the exact
// PromptRealizationBindingV2 digest checked by the registry owner. Action
// labels and prompt labels occupy different namespaces. Never join by name,
// guessed semantic similarity, vector position, or an unverified lookup.
type BoundPromptIds = std::sync::Arc<std::collections::BTreeMap<StableId,StableId>>;

fn bind_actions(
    legal:&[codex_hepta_intelligence::LegalActionCandidateV1],
    policy:&[codex_hepta_intuition::CalibratedActionCandidateV1],
    prompts:&[codex_hepta_prompt_optimizer::PromptCandidate],
) -> Result<BoundPromptIds,&'static str> {
    if legal.is_empty() || legal.len()>128 || legal.len()!=policy.len() || legal.len()!=prompts.len() {
        return Err("incomplete ordinary action to prompt relation");
    }
    let mut by_support=std::collections::BTreeMap::new();
    let mut identifiers=std::collections::BTreeSet::new();
    for p in prompts {
        if p.support_digest.is_zero()
            || !identifiers.insert(&p.candidate_id)
            || by_support.insert(p.support_digest,&p.candidate_id).is_some()
        {
            return Err("ambiguous prompt binding");
        }
    }
    let mut mapping=std::collections::BTreeMap::new();
    // The canonical runner already requires exactly the same legal and
    // calibrated ordering. Verify their identifiers and support together.
    for (action,scored) in legal.iter().zip(policy.iter()) {
        if action.candidate_id!=scored.candidate_id || action.support_digest!=scored.support_digest {
            return Err("policy and legal action disagree");
        }
        let prompt=by_support.remove(&action.support_digest).ok_or("unbound action support")?;
        if mapping.insert(action.candidate_id.clone(),prompt.clone()).is_some() {
            return Err("duplicate action identity");
        }
    }
    Ok(std::sync::Arc::new(mapping))
}
