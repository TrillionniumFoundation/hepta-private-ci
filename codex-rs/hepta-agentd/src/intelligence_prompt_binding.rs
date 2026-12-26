//! Retain the exact owner-prepared prompt through canonical and physical stages.

use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::PreparedPromptContextV1;
use codex_hepta_intelligence::PreparedPromptDeliveryV1;
use codex_hepta_types::Digest32;

/// Host-supplied, fully checked context and delivery for one canonical request.
/// It has no deserializer and no authority-bearing receipt constructor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdIntelligencePromptDeliveryV1 {
    context: PreparedPromptContextV1,
    delivery: PreparedPromptDeliveryV1,
    canonical_request_digest: Digest32,
    snapshot_digest: Digest32,
    objective_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct PromptDeliveryBindingV1 {
    pub(crate) prompt_stage_digest: Digest32,
    pub(crate) context_attachment_digest: Digest32,
    pub(crate) payload_digest: Digest32,
}

impl AgentdIntelligencePromptDeliveryV1 {
    /// The physical route uses the canonical snapshot as its generation-vector
    /// commitment. The producer must prepare and sign against this same value;
    /// this method never edits an existing signed request or context receipt.
    pub fn new(
        request: &CanonicalIntelligenceRunRequestV1,
        context: PreparedPromptContextV1,
        delivery: PreparedPromptDeliveryV1,
    ) -> Result<Self, CanonicalIntelligenceError> {
        let value = Self {
            context,
            delivery,
            canonical_request_digest:
                crate::intelligence_ingress::canonical_intelligence_request_digest_v1(request)?,
            snapshot_digest: request.snapshot.digest(),
            objective_digest: request.snapshot.objective_digest(),
        };
        value.validate()?;
        Ok(value)
    }

    pub(crate) fn require_request(
        &self,
        request: &CanonicalIntelligenceRunRequestV1,
    ) -> Result<(), CanonicalIntelligenceError> {
        if self.canonical_request_digest
            != crate::intelligence_ingress::canonical_intelligence_request_digest_v1(request)?
            || self.snapshot_digest != request.snapshot.digest()
            || self.objective_digest != request.snapshot.objective_digest()
        {
            return Err(invalid("physical prompt canonical request"));
        }
        self.validate().map(|_| ())
    }

    pub(crate) fn require_stage(
        &self,
        objective: Digest32,
        snapshot: Digest32,
    ) -> Result<PromptDeliveryBindingV1, CanonicalIntelligenceError> {
        if objective != self.objective_digest || snapshot != self.snapshot_digest {
            return Err(invalid("physical prompt stage snapshot"));
        }
        self.validate()
    }

    pub(crate) fn validate(&self) -> Result<PromptDeliveryBindingV1, CanonicalIntelligenceError> {
        self.delivery
            .validate_for(&self.context)
            .map_err(|_| invalid("owner-backed prompt delivery"))?;
        let compilation = self.context.compiled.receipt();
        if compilation.objective_digest() != self.objective_digest
            || compilation.generation_vector_digest() != self.snapshot_digest
            || self.delivery.serialized_payload.is_empty()
            || self.delivery.serialized_payload.len() > 32_768
        {
            return Err(invalid("physical prompt context identity"));
        }
        let payload_digest = Digest32::of_bytes(&self.delivery.serialized_payload);
        let mut bytes = b"hepta.agentd.intelligence-prompt-stage.v1\0".to_vec();
        bytes.extend_from_slice(self.delivery.exercise.receipt_digest.as_array());
        bytes.extend_from_slice(self.delivery.serialization_proof.proof_digest.as_array());
        bytes.extend_from_slice(self.delivery.materialization.bundle_digest.as_array());
        bytes.extend_from_slice(self.delivery.serialization.receipt_digest().as_array());
        bytes.extend_from_slice(self.delivery.attachment.attachment_digest().as_array());
        bytes.extend_from_slice(payload_digest.as_array());
        Ok(PromptDeliveryBindingV1 {
            prompt_stage_digest: Digest32::of_bytes(&bytes),
            context_attachment_digest: self.delivery.attachment.attachment_digest(),
            payload_digest,
        })
    }

    /// Commitment the trusted producer includes in its original policy input.
    pub fn stage_digest(&self) -> Result<Digest32, CanonicalIntelligenceError> {
        self.validate().map(|binding| binding.prompt_stage_digest)
    }

    /// Exact original bytes, not a new realization or a provider observation.
    #[must_use]
    pub fn payload(&self) -> &[u8] {
        &self.delivery.serialized_payload
    }
}

/// Bind the actual neural output and owner-prepared prompt without modifying
/// already-signed policy inputs. The physical route requires this exact value.
#[must_use]
pub fn prompt_conditioned_state_digest_v1(
    neural_digest: Digest32,
    prompt_stage_digest: Digest32,
) -> Digest32 {
    let mut bytes = b"hepta.agentd.intelligence-prompt-conditioned-state.v1\0".to_vec();
    bytes.extend_from_slice(neural_digest.as_array());
    bytes.extend_from_slice(prompt_stage_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn invalid(field: &'static str) -> CanonicalIntelligenceError {
    CanonicalIntelligenceError::InvalidSnapshot(field)
}

#[cfg(test)]
#[path = "intelligence_prompt_binding_tests.rs"]
mod tests;
