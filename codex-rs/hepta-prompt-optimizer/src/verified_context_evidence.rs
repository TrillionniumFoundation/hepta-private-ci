//! Original context-bound evidence encoding adapted to current verified owners.
//!
//! The V3 API retains the source branch's pricing-context.v2 and pair-context.v2
//! byte protocols; existing V2 evidence callers keep their original encoding.

use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::canonical as raw;

use super::BoundPromptPairUtilityEvidenceV2;
use super::BoundPromptPricingEvidenceV2;
use super::VerifiedEnumeratedPromptCandidatesV2;
use super::VerifiedPricedPromptCandidatesV2;
use super::VerifiedPromptErrorV2;
use super::price_verified_factors_v2;
use super::require_digest;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextBoundPromptPricingEvidenceV3 {
    pub factor_id: StableId,
    pub candidate_set_digest: Digest32,
    pub registry_snapshot_digest: Digest32,
    pub generation_vector_digest: Digest32,
    pub realization_id: StableId,
    pub realization_binding_digest: Digest32,
    pub objective_digest: Digest32,
    pub scope_digest: Digest32,
    pub state_digest: Digest32,
    pub model_tuple_digest: Digest32,
    pub pricing_policy_digest: Digest32,
    pub expected_incremental_utility_q32: FixedQ32,
    pub downside_q32: FixedQ32,
    pub confidence_lower_q32: FixedQ32,
    pub confidence_upper_q32: FixedQ32,
    pub support_count: u32,
    pub latency_cost_micros: u64,
    pub interference_ppm: u32,
    pub context_crowding_cost_q32: FixedQ32,
    pub privacy_cost_q32: FixedQ32,
    pub instability_cost_q32: FixedQ32,
    pub future_context_option_cost_q32: FixedQ32,
    pub source_support_audit_digest: Digest32,
    pub evidence: SignedLearningEvidenceV1,
}

impl ContextBoundPromptPricingEvidenceV3 {
    fn bound_support_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.prompt-optimizer.pricing-context.v2".to_vec();
        push_id(&mut bytes, &self.factor_id);
        push_id(&mut bytes, &self.realization_id);
        for digest in [
            self.candidate_set_digest,
            self.registry_snapshot_digest,
            self.generation_vector_digest,
            self.realization_binding_digest,
            self.objective_digest,
            self.scope_digest,
            self.pricing_policy_digest,
            self.source_support_audit_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }

    fn to_raw(&self) -> raw::PromptPricingEvidenceV1 {
        raw::PromptPricingEvidenceV1 {
            factor_id: self.factor_id.clone(),
            state_digest: self.state_digest,
            model_tuple_digest: self.model_tuple_digest,
            expected_incremental_utility_q32: self.expected_incremental_utility_q32,
            downside_q32: self.downside_q32,
            confidence_lower_q32: self.confidence_lower_q32,
            confidence_upper_q32: self.confidence_upper_q32,
            support_count: self.support_count,
            latency_cost_micros: self.latency_cost_micros,
            interference_ppm: self.interference_ppm,
            context_crowding_cost_q32: self.context_crowding_cost_q32,
            privacy_cost_q32: self.privacy_cost_q32,
            instability_cost_q32: self.instability_cost_q32,
            future_context_option_cost_q32: self.future_context_option_cost_q32,
            support_audit_digest: self.bound_support_digest(),
            evidence: self.evidence.clone(),
        }
    }
}

pub fn context_bound_pricing_evidence_signing_payload_v3(
    evidence: &ContextBoundPromptPricingEvidenceV3,
) -> Vec<u8> {
    raw::pricing_evidence_signing_payload_v1(&evidence.to_raw())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ContextBoundPromptPairUtilityEvidenceV3 {
    pub left_factor_id: StableId,
    pub right_factor_id: StableId,
    pub candidate_set_digest: Digest32,
    pub registry_snapshot_digest: Digest32,
    pub objective_digest: Digest32,
    pub scope_digest: Digest32,
    pub pricing_set_digest: Digest32,
    pub state_digest: Digest32,
    pub graph_generation_digest: Digest32,
    pub edge_validity_digest: Digest32,
    pub marginal_utility_q32: FixedQ32,
    pub confidence_lower_q32: FixedQ32,
    pub confidence_upper_q32: FixedQ32,
    pub source_support_audit_digest: Digest32,
    pub evidence: SignedLearningEvidenceV1,
}

impl ContextBoundPromptPairUtilityEvidenceV3 {
    fn bound_support_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.prompt-optimizer.pair-context.v2".to_vec();
        push_id(&mut bytes, &self.left_factor_id);
        push_id(&mut bytes, &self.right_factor_id);
        for digest in [
            self.candidate_set_digest,
            self.registry_snapshot_digest,
            self.objective_digest,
            self.scope_digest,
            self.pricing_set_digest,
            self.graph_generation_digest,
            self.edge_validity_digest,
            self.source_support_audit_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        Digest32::of_bytes(&bytes)
    }

    fn to_raw(&self) -> raw::PromptPairUtilityEvidenceV1 {
        raw::PromptPairUtilityEvidenceV1 {
            left_factor_id: self.left_factor_id.clone(),
            right_factor_id: self.right_factor_id.clone(),
            state_digest: self.state_digest,
            graph_generation_digest: self.graph_generation_digest,
            edge_validity_digest: self.edge_validity_digest,
            marginal_utility_q32: self.marginal_utility_q32,
            confidence_lower_q32: self.confidence_lower_q32,
            confidence_upper_q32: self.confidence_upper_q32,
            support_audit_digest: self.bound_support_digest(),
            evidence: self.evidence.clone(),
        }
    }
}

pub fn context_bound_pair_utility_evidence_signing_payload_v3(
    evidence: &ContextBoundPromptPairUtilityEvidenceV3,
) -> Vec<u8> {
    raw::pair_utility_evidence_signing_payload_v1(&evidence.to_raw())
}

/// Price context-bound source evidence through the existing V2 admission checks.
#[allow(clippy::too_many_arguments)]
pub fn price_context_bound_factors_v3(
    candidates: VerifiedEnumeratedPromptCandidatesV2,
    completeness: &CandidateSetCompletenessReceiptV1,
    completeness_evidence: &SignedLearningEvidenceV1,
    pricing_evidence: Vec<ContextBoundPromptPricingEvidenceV3>,
    verifier: &LearningEvidenceVerifierV1,
    policy: &raw::PromptPricingPolicyV1,
    now_unix_ms: u64,
) -> Result<VerifiedPricedPromptCandidatesV2, VerifiedPromptErrorV2> {
    if pricing_evidence.len() > raw::MAX_CANONICAL_PROMPT_FACTORS {
        return Err(VerifiedPromptErrorV2::BoundExceeded("pricing evidence"));
    }
    let mut rows = Vec::with_capacity(pricing_evidence.len());
    for evidence in pricing_evidence {
        require_digest(
            "pricing source support",
            evidence.source_support_audit_digest,
        )?;
        if evidence.objective_digest != candidates.canonical().receipt.objective_digest
            || evidence.scope_digest != candidates.scope_digest()
        {
            return Err(VerifiedPromptErrorV2::IdentityMismatch(
                "pricing objective/scope",
            ));
        }
        let raw = evidence.to_raw();
        rows.push(BoundPromptPricingEvidenceV2 {
            candidate_set_digest: evidence.candidate_set_digest,
            registry_snapshot_digest: evidence.registry_snapshot_digest,
            generation_vector_digest: evidence.generation_vector_digest,
            realization_id: evidence.realization_id,
            realization_binding_digest: evidence.realization_binding_digest,
            pricing_policy_digest: evidence.pricing_policy_digest,
            evidence: raw,
        });
    }
    price_verified_factors_v2(
        candidates,
        completeness,
        completeness_evidence,
        rows,
        verifier,
        policy,
        now_unix_ms,
    )
}

/// Carry the source payload encoding into V2 requests. Selection still performs
/// signature, graph, expiry and controller checks; these rows grant no authority.
pub fn bind_context_pair_evidence_v3(
    priced: &VerifiedPricedPromptCandidatesV2,
    evidence: Vec<ContextBoundPromptPairUtilityEvidenceV3>,
) -> Result<Vec<BoundPromptPairUtilityEvidenceV2>, VerifiedPromptErrorV2> {
    if evidence.len() > raw::MAX_CANONICAL_INTERACTION_EDGES as usize {
        return Err(VerifiedPromptErrorV2::BoundExceeded("pair evidence"));
    }
    let canonical = priced.canonical();
    let mut rows = Vec::with_capacity(evidence.len());
    for evidence in evidence {
        require_digest("pair source support", evidence.source_support_audit_digest)?;
        if evidence.candidate_set_digest != canonical.candidates.candidates_digest
            || evidence.registry_snapshot_digest
                != canonical.candidates.registry_snapshot.snapshot_digest
            || evidence.objective_digest != canonical.candidates.receipt.objective_digest
            || evidence.scope_digest != priced.scope_digest()
            || evidence.pricing_set_digest != canonical.pricing_set_digest
            || evidence.state_digest != canonical.candidates.receipt.state_digest
        {
            return Err(VerifiedPromptErrorV2::IdentityMismatch(
                "pair evidence context",
            ));
        }
        let left = canonical
            .rows
            .iter()
            .find(|row| row.binding.factor_id == evidence.left_factor_id)
            .ok_or(VerifiedPromptErrorV2::IdentityMismatch("left pair factor"))?;
        let right = canonical
            .rows
            .iter()
            .find(|row| row.binding.factor_id == evidence.right_factor_id)
            .ok_or(VerifiedPromptErrorV2::IdentityMismatch("right pair factor"))?;
        rows.push(BoundPromptPairUtilityEvidenceV2 {
            candidate_set_digest: evidence.candidate_set_digest,
            pricing_set_digest: evidence.pricing_set_digest,
            left_realization_binding_digest: left.binding.binding_digest,
            right_realization_binding_digest: right.binding.binding_digest,
            evidence: evidence.to_raw(),
        });
    }
    Ok(rows)
}

fn push_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    super::push_len(bytes, value.len());
    bytes.extend_from_slice(value);
}
