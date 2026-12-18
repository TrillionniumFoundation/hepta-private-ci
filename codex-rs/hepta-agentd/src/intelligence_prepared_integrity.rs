//! Bind the public prepared DTO to the exact result of canonical preparation.
//!
//! The original is private, process-local and installed only after the canonical
//! owner stages and final freshness check. Comparing it does not authenticate a
//! RunStart, resample owners, extend a deadline or replace any final-use gate.

use super::PreparedAgentdIntelligenceRunV1;
use super::canonical_dispatch_proposal_digest_v2;
use codex_hepta_intelligence::CanonicalIntelligenceError;

impl PreparedAgentdIntelligenceRunV1 {
    pub(crate) fn validate_integrity(&self) -> Result<(), CanonicalIntelligenceError> {
        if self.envelope.authority.grants_any() || self.envelope.decision.authority.grants_any() {
            return Err(CanonicalIntelligenceError::AuthorityWidening);
        }
        if self.envelope != *self.original_envelope {
            return Err(CanonicalIntelligenceError::SnapshotMismatch);
        }
        let expected = canonical_dispatch_proposal_digest_v2(
            self.original_envelope.envelope_digest,
            self.snapshot.revocation_frontier_digest(),
            self.canonical_request_digest,
        );
        if self.dispatch_proposal_digest != expected {
            return Err(CanonicalIntelligenceError::InvalidSnapshot(
                "dispatch proposal digest",
            ));
        }
        if let Some(prompt) = &self.prompt_delivery {
            let binding =
                prompt.require_stage(self.snapshot.objective_digest(), self.snapshot.digest())?;
            if self.envelope.prompt_receipt_digest != binding.prompt_stage_digest
                || self.envelope.context_receipt_digest != binding.context_attachment_digest
            {
                return Err(CanonicalIntelligenceError::InvalidSnapshot(
                    "physical prompt envelope",
                ));
            }
        }
        Ok(())
    }
}
