//! Product qualification consumption in the ordinary Agentd owner runner.
//!
//! Model identity remains separate from the selected action. The existing V1
//! action-evidence input remains action evaluation, never model qualification.

use codex_hepta_intelligence::CurrentOwnerStateV1;
use codex_hepta_intelligence_eval::ProductQualificationReceiptV1;
use codex_hepta_intelligence_eval::ProductTemporalEvaluationReceiptV1;
use codex_hepta_intelligence_eval::consume_product_qualification_v1;

use super::evaluation::*;
use super::*;

const MAX_CANDIDATE_BYTES: usize = 16 * 1024 * 1024;

/// Host-owned input to the existing runner. Neither variant installs trust.
#[derive(Clone, Debug)]
pub enum AgentdSignedEvaluationInputV2 {
    /// Signature-checked action evaluation without a product-model claim.
    Action(Box<AgentdSignedEvaluationV1>),
    /// Same-execution product qualification bound to a model and actual action.
    Product(Box<AgentdSignedProductEvaluationV2>),
}

impl From<AgentdSignedEvaluationV1> for AgentdSignedEvaluationInputV2 {
    fn from(value: AgentdSignedEvaluationV1) -> Self {
        Self::Action(Box::new(value))
    }
}

impl From<AgentdSignedProductEvaluationV2> for AgentdSignedEvaluationInputV2 {
    fn from(value: AgentdSignedProductEvaluationV2) -> Self {
        Self::Product(Box::new(value))
    }
}

/// Actual product receipts and opaque policy artifact supplied by the host's
/// evaluator. A signature attributes bytes; artifact semantics and successful
/// model loading remain the model owner's responsibility.
#[derive(Clone, Debug)]
pub struct AgentdSignedProductEvaluationV2 {
    pub temporal: ProductTemporalEvaluationReceiptV1,
    pub qualification: ProductQualificationReceiptV1,
    pub bundle: codex_hepta_intelligence_eval::IndependentEvaluationBundleV1,
    pub roles: Vec<codex_hepta_intelligence_eval::MetricRoleContractV2>,
    pub evidence: codex_hepta_intelligence_eval::SignedEvaluationEvidenceV1,
    pub candidate_bytes: Vec<u8>,
    pub generation: u64,
    /// Evaluator signature over `intelligence_product_evaluation_binding_payload_v2`.
    pub use_attestation: codex_hepta_learning_ledger::SignedLearningEvidenceV1,
}

/// Sign both the actual action-use context and the independently named model
/// qualification. This domain does not change or accept the V1 use signature.
pub fn intelligence_product_evaluation_binding_payload_v2(
    binding: &AgentdEvaluationBindingV1,
    product: &AgentdSignedProductEvaluationV2,
) -> Result<Vec<u8>, AgentdIntelligenceEvaluationError> {
    product
        .qualification
        .validate_integrity()
        .map_err(AgentdIntelligenceEvaluationError::Product)?;
    if product.candidate_bytes.is_empty()
        || product.candidate_bytes.len() > MAX_CANDIDATE_BYTES
        || product.generation == 0
    {
        return Err(AgentdIntelligenceEvaluationError::Binding);
    }
    let action_payload = intelligence_evaluation_binding_payload_v1(binding, &product.evidence)?;
    let mut bytes = b"hepta.agentd.evaluation-use.v2\0".to_vec();
    for digest in [
        Digest32::of_bytes(&action_payload),
        product.temporal.execution_digest,
        product.qualification.evidence_digest,
        product.qualification.publication_digest,
        Digest32::of_bytes(&product.candidate_bytes),
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(product.candidate_bytes.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&product.generation.to_be_bytes());
    Ok(bytes)
}

pub(super) struct AgentdEvaluationSessionV2 {
    pub run_id: StableId,
    pub current_owner: CurrentOwnerStateV1,
    pub trust: std::sync::Arc<codex_hepta_learning_ledger::ActivatedLearningTrustV1>,
    pub signed: AgentdSignedEvaluationInputV2,
    pub policy_digest: Digest32,
    pub policy_generation: u64,
}

impl AgentdEvaluationSessionV2 {
    pub(super) fn evaluate(
        self,
        input: &CanonicalPortInputV1,
        candidate: &StableId,
        now: u64,
    ) -> Result<Digest32, AgentdIntelligenceEvaluationError> {
        let product = match self.signed {
            AgentdSignedEvaluationInputV2::Action(signed) => {
                return AgentdEvaluationSessionV1 {
                    run_id: self.run_id,
                    current_owner: self.current_owner,
                    trust: self.trust,
                    signed: *signed,
                }
                .evaluate(input, candidate, now);
            }
            AgentdSignedEvaluationInputV2::Product(product) => product,
        };
        if product.candidate_bytes.is_empty()
            || product.candidate_bytes.len() > MAX_CANDIDATE_BYTES
            || product.generation == 0
            || input.run_id != self.run_id
            || input.stage != CanonicalStageV1::EvaluationAdmitted
            || self.current_owner.owner_id.as_str() != "learning.eval"
            || product.bundle.objective_digest != input.objective_digest
            || product.use_attestation.authority_epoch != self.current_owner.authority_epoch
            || self.policy_digest != Digest32::of_bytes(&product.candidate_bytes)
            || self.policy_generation != product.generation
        {
            return Err(AgentdIntelligenceEvaluationError::Binding);
        }
        let consumed = consume_product_qualification_v1(
            &product.temporal,
            &product.qualification,
            &product.bundle,
            &product.roles,
            &product.evidence,
            self.trust.verifier(),
            now,
        )
        .map_err(AgentdIntelligenceEvaluationError::Product)?;
        let binding = AgentdEvaluationBindingV1 {
            run_id: self.run_id,
            objective_digest: input.objective_digest,
            snapshot_digest: input.snapshot_digest,
            context_receipt_digest: input.predecessor_digest,
            candidate_set_digest: input.candidate_set_digest,
            selected_candidate_id: candidate.clone(),
        };
        let payload = intelligence_product_evaluation_binding_payload_v2(&binding, &product)?;
        let verified = self
            .trust
            .verifier()
            .verify(
                codex_hepta_learning_ledger::LearningEvidenceRoleV1::Evaluator,
                &product.use_attestation,
                &payload,
                now,
            )
            .map_err(AgentdIntelligenceEvaluationError::Evidence)?;
        let qualification = consumed.qualification();
        if verified.principal() != &qualification.evaluator
            || verified.principal().signing_key_digest != self.current_owner.key_digest
        {
            return Err(AgentdIntelligenceEvaluationError::Binding);
        }
        if qualification.decision.decision.disposition
            != codex_hepta_intelligence_eval::IndependentEvaluationDispositionV1::EligibleForIndependentSelection
        {
            return Err(AgentdIntelligenceEvaluationError::Ineligible);
        }
        let mut receipt = b"hepta.agentd.evaluation-consumption.v2\0".to_vec();
        for digest in [
            Digest32::of_bytes(&payload),
            consumed.consumption_digest(),
            self.trust.distribution_digest(),
        ] {
            receipt.extend_from_slice(digest.as_array());
        }
        receipt.extend_from_slice(&product.use_attestation.signature);
        Ok(Digest32::of_bytes(&receipt))
    }
}
