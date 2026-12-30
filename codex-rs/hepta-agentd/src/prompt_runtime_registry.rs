//! Read the original Prompt owner without granting selection or final-use rights.

use std::sync::MutexGuard;
use std::sync::TryLockError;

use codex_hepta_prompt_optimizer::canonical::CanonicalPromptError;
use codex_hepta_prompt_optimizer::canonical::MAX_CANONICAL_PROMPT_FACTORS;
use codex_hepta_prompt_registry::PromptRegistry;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;

use super::AgentdPromptPipelineError;
use super::AgentdPromptPipelineOwner;
use super::DurablePromptRegistry;
use super::EnumeratedPromptCandidatesV1;
use super::PromptEnumerationRequestV1;
use super::enumerate_factors_v1;

/// A historical observation of this owner's exact registry image. It grants no
/// currentness lease; enumeration and final use must revalidate their inputs.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PromptRegistryCurrentV1 {
    pub revision: Revision,
    pub lifecycle_frontier: u64,
    pub revocation_frontier: u64,
    pub snapshot_digest: Digest32,
}

impl PromptRegistryCurrentV1 {
    fn observe(registry: &PromptRegistry) -> Self {
        Self {
            revision: registry.revision(),
            lifecycle_frontier: registry.lifecycle_frontier(),
            revocation_frontier: registry.revocation_frontier(),
            snapshot_digest: registry.snapshot_digest(),
        }
    }
}

impl AgentdPromptPipelineOwner {
    fn registry_for_read(
        &self,
    ) -> Result<MutexGuard<'_, DurablePromptRegistry>, AgentdPromptPipelineError> {
        match self.registry.try_lock() {
            Ok(registry) => Ok(registry),
            Err(TryLockError::WouldBlock) => Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry owner is busy".to_string(),
            )),
            Err(TryLockError::Poisoned(_)) => Err(AgentdPromptPipelineError::StatePoisoned),
        }
    }

    /// Read this live owner, without reopening its directory or waiting on a
    /// mutation. Busy, poisoned and unreconciled owners remain unavailable.
    pub fn current_registry(&self) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
        let owner = self.registry_for_read()?;
        let registry = owner
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        Ok(PromptRegistryCurrentV1::observe(registry))
    }

    pub(crate) fn enumerate_current_candidates(
        &self,
        objective_digest: Digest32,
        expected: &PromptRegistryCurrentV1,
        mut request: PromptEnumerationRequestV1,
    ) -> Result<EnumeratedPromptCandidatesV1, AgentdPromptPipelineError> {
        let owner = self.registry_for_read()?;
        let registry = owner
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        if request.objective_digest != objective_digest {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt enumeration objective differs from the admitted objective".to_string(),
            ));
        }
        if PromptRegistryCurrentV1::observe(registry) != *expected {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry changed since the expected observation".to_string(),
            ));
        }
        if request.required_factor_ids.len() > MAX_CANONICAL_PROMPT_FACTORS {
            return Err(AgentdPromptPipelineError::CandidateSource(
                CanonicalPromptError::CandidateLimit.to_string(),
            ));
        }
        if request.now_unix_ms == 0 {
            return Err(AgentdPromptPipelineError::CandidateSource(
                CanonicalPromptError::InvalidTime.to_string(),
            ));
        }
        // A caller may request a stricter future cutoff, but cannot revive an
        // expired realization by backdating this current-owner read.
        let now = crate::authbus_ingress::now_ms()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        request.now_unix_ms = request.now_unix_ms.max(now);
        let candidates = enumerate_factors_v1(registry, request)
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        if candidates.candidates.is_empty() {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry has no compatible candidates".to_string(),
            ));
        }
        Ok(candidates)
    }
}

#[cfg(test)]
#[path = "prompt_runtime_registry_tests.rs"]
mod tests;

#[cfg(test)]
pub(crate) use tests::RegisteredPromptFixture;
