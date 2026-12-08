//! Candidate membership and context-chain checks at the canonical boundary.

use super::AdvisoryDecisionReceiptV1;
use super::AdvisoryDecisionV1;
use super::CanonicalIntelligenceError;
use super::CanonicalPortDecisionV1;
use super::CanonicalPortReceiptV1;
use super::CanonicalStageV1;
use super::ContextAssemblyReceiptV1;
use super::LegalActionCandidateSetRequestV1;
use super::LegalActionCandidateSetV1;
use super::build_legal_candidates;
use super::push_id;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

pub fn decide_boundary(
    run_id: &StableId,
    legal: &LegalActionCandidateSetV1,
    intuition: &CanonicalPortReceiptV1,
) -> Result<AdvisoryDecisionReceiptV1, CanonicalIntelligenceError> {
    // The DTO is public and mutable. Recompute its canonical digest before use;
    // possession of a digest alone is not proof of candidate membership.
    let rebuilt = build_legal_candidates(LegalActionCandidateSetRequestV1 {
        candidate_set_id: legal.candidate_set_id.clone(),
        state_digest: legal.state_digest,
        generator_id: legal.generator_id.clone(),
        grammar_digest: legal.grammar_digest,
        candidates: legal.candidates.clone(),
        support_floor_ppm: legal.support_floor_ppm,
    })?;
    if legal.authority.grants_any() {
        return Err(CanonicalIntelligenceError::AuthorityWidening);
    }
    if rebuilt.candidate_set_digest != legal.candidate_set_digest {
        return Err(CanonicalIntelligenceError::InvalidCandidateSet(
            "digest mismatch",
        ));
    }
    let candidate_set_digest = rebuilt.candidate_set_digest;
    if intuition.stage != CanonicalStageV1::IntuitionDecided {
        return Err(CanonicalIntelligenceError::StageMismatch);
    }
    if intuition.producer.as_str() != "intuition.policy" {
        return Err(CanonicalIntelligenceError::ProducerMismatch);
    }
    if intuition.output_digest.is_zero() || candidate_set_digest.is_zero() {
        return Err(CanonicalIntelligenceError::EmptyDigest("decision"));
    }
    if intuition.authority.grants_any() {
        return Err(CanonicalIntelligenceError::AuthorityWidening);
    }
    let decision = match &intuition.decision {
        CanonicalPortDecisionV1::Selected {
            candidate_id,
            propensity,
        } => {
            if !rebuilt
                .candidates
                .iter()
                .any(|candidate| &candidate.candidate_id == candidate_id)
            {
                return Err(CanonicalIntelligenceError::InvalidCandidateSet(
                    "selected candidate absent",
                ));
            }
            if propensity.raw() == 0 {
                return Err(CanonicalIntelligenceError::InvalidCandidateSet(
                    "selected propensity is zero",
                ));
            }
            AdvisoryDecisionV1::Selected {
                candidate_id: candidate_id.clone(),
                propensity: *propensity,
            }
        }
        CanonicalPortDecisionV1::Abstained => AdvisoryDecisionV1::Abstained,
        CanonicalPortDecisionV1::SlowPath => AdvisoryDecisionV1::SlowPath,
        CanonicalPortDecisionV1::Continue => {
            return Err(CanonicalIntelligenceError::UnexpectedDecision);
        }
    };
    let mut bytes = b"hepta.intelligence.advisory-decision.v1\0".to_vec();
    push_id(&mut bytes, run_id)?;
    bytes.extend_from_slice(candidate_set_digest.as_array());
    bytes.extend_from_slice(intuition.output_digest.as_array());
    match &decision {
        AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } => {
            bytes.push(/*value*/ 0);
            push_id(&mut bytes, candidate_id)?;
            bytes.extend_from_slice(&propensity.raw().to_be_bytes());
        }
        AdvisoryDecisionV1::Abstained => bytes.push(/*value*/ 1),
        AdvisoryDecisionV1::SlowPath => bytes.push(/*value*/ 2),
    }
    Ok(AdvisoryDecisionReceiptV1 {
        run_id: run_id.clone(),
        candidate_set_digest,
        intuition_receipt_digest: intuition.output_digest,
        decision,
        decision_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}

pub fn assemble_context(
    decision: &AdvisoryDecisionReceiptV1,
    context: &CanonicalPortReceiptV1,
) -> Result<ContextAssemblyReceiptV1, CanonicalIntelligenceError> {
    if context.stage != CanonicalStageV1::ContextCompiled {
        return Err(CanonicalIntelligenceError::StageMismatch);
    }
    if context.producer.as_str() != "context.compiler" {
        return Err(CanonicalIntelligenceError::ProducerMismatch);
    }
    if context.output_digest.is_zero() || decision.decision_digest.is_zero() {
        return Err(CanonicalIntelligenceError::EmptyDigest("context"));
    }
    if context.predecessor_digest != decision.intuition_receipt_digest {
        return Err(CanonicalIntelligenceError::PredecessorMismatch);
    }
    if context.authority.grants_any() || decision.authority.grants_any() {
        return Err(CanonicalIntelligenceError::AuthorityWidening);
    }
    if !matches!(decision.decision, AdvisoryDecisionV1::Selected { .. }) {
        return Err(CanonicalIntelligenceError::UnexpectedDecision);
    }
    let mut bytes = b"hepta.intelligence.context-boundary.v1\0".to_vec();
    push_id(&mut bytes, &decision.run_id)?;
    bytes.extend_from_slice(decision.decision_digest.as_array());
    bytes.extend_from_slice(context.output_digest.as_array());
    Ok(ContextAssemblyReceiptV1 {
        run_id: decision.run_id.clone(),
        decision_digest: decision.decision_digest,
        context_receipt_digest: context.output_digest,
        assembly_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
    })
}
