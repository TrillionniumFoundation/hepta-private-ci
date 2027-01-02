//! Bind retrieval to the same durable Prompt owner used by the product pipeline.

use std::sync::Arc;
use std::sync::TryLockError;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Revision;

use super::AgentdPromptPipelineError;
use super::AgentdPromptPipelineOwner;
use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalEngramSource;

/// One read of the authoritative registry under the existing pipeline lock.
/// Consumers must acquire this observation again at their final-use boundary.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PromptRegistryCurrentV1 {
    pub revision: Revision,
    pub lifecycle_frontier: u64,
    pub revocation_frontier: u64,
    pub snapshot_digest: Digest32,
}

impl AgentdPromptPipelineOwner {
    /// Observe this exact owner without opening another registry or waiting for
    /// a mutation. An occupied, poisoned, or unreconciled owner is unavailable.
    pub fn current_registry(&self) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
        let owner = match self.registry.try_lock() {
            Ok(owner) => owner,
            Err(TryLockError::WouldBlock) => {
                return Err(AgentdPromptPipelineError::CandidateSource(
                    "prompt registry owner is busy".to_string(),
                ));
            }
            Err(TryLockError::Poisoned(_)) => {
                return Err(AgentdPromptPipelineError::StatePoisoned);
            }
        };
        let registry = owner
            .registry()
            .map_err(|error| AgentdPromptPipelineError::CandidateSource(error.to_string()))?;
        Ok(PromptRegistryCurrentV1 {
            revision: registry.revision(),
            lifecycle_frontier: registry.lifecycle_frontier(),
            revocation_frontier: registry.revocation_frontier(),
            snapshot_digest: registry.snapshot_digest(),
        })
    }
}

/// Authenticate the Prompt revision of an existing retrieval provider against
/// the product's retained durable registry owner on every CURRENT read.
///
/// Other generations and the caller's identity remain the supplied provider's
/// responsibility. The context is returned unchanged: a stale revision cannot
/// be repaired by relabeling its graph or previously approved context.
pub struct PromptBoundRetrievalContext {
    pipeline: Arc<AgentdPromptPipelineOwner>,
    external: Arc<dyn CurrentMemoryRetrievalContext>,
}

impl PromptBoundRetrievalContext {
    pub fn new(
        pipeline: Arc<AgentdPromptPipelineOwner>,
        external: Arc<dyn CurrentMemoryRetrievalContext>,
    ) -> Self {
        Self { pipeline, external }
    }
}

impl CurrentMemoryRetrievalContext for PromptBoundRetrievalContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let before = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        let context = self.external.current(owner, body_generation)?;
        context.validate().map_err(|error| error.to_string())?;
        let after = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        if before != after {
            return Err("prompt registry changed during retrieval context acquisition".to_string());
        }
        if context.generation_vector.prompt_registry_revision != after.revision {
            return Err(
                "retrieval context belongs to another prompt registry revision".to_string(),
            );
        }
        Ok(context)
    }

    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let before = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        let context = self
            .external
            .current_for_request(owner, body_generation, request)?;
        context.validate().map_err(|error| error.to_string())?;
        let after = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        if before != after {
            return Err("prompt registry changed during retrieval context acquisition".to_string());
        }
        if context.generation_vector.prompt_registry_revision != after.revision {
            return Err(
                "retrieval context belongs to another prompt registry revision".to_string(),
            );
        }
        Ok(context)
    }

    fn request_source(&self) -> Option<std::sync::Arc<crate::CurrentMemoryRequestSourceV1>> {
        self.external.request_source()
    }

    fn engram_source(&self) -> MemoryRetrievalEngramSource {
        self.external.engram_source()
    }

    fn production_authority(&self) -> Option<Arc<crate::AgentdProductionWriterHost>> {
        self.external.production_authority()
    }

    fn compact_source(
        &self,
    ) -> Option<Arc<crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1>> {
        self.external.compact_source()
    }
    fn acquire_context(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        let before = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        let result = self.external.acquire_context(owner, body_generation)?;
        result.0.validate().map_err(|error| error.to_string())?;
        let after = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        if before != after {
            return Err("prompt registry changed during retrieval context acquisition".to_string());
        }
        if result.0.generation_vector.prompt_registry_revision != after.revision {
            return Err(
                "retrieval context belongs to another prompt registry revision".to_string(),
            );
        }
        Ok(result)
    }

    fn acquire_context_before(
        &self,
        owner: &AgentId,
        body_generation: u64,
        deadline: std::time::Instant,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        let before = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        let result = self
            .external
            .acquire_context_before(owner, body_generation, deadline)?;
        result.0.validate().map_err(|error| error.to_string())?;
        let after = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        if before != after {
            return Err("prompt registry changed during retrieval context acquisition".to_string());
        }
        if result.0.generation_vector.prompt_registry_revision != after.revision {
            return Err(
                "retrieval context belongs to another prompt registry revision".to_string(),
            );
        }
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        Ok(result)
    }

    fn acquire_context_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        let before = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        let result = self
            .external
            .acquire_context_for_request(owner, body_generation, request)?;
        result.0.validate().map_err(|error| error.to_string())?;
        let after = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        if before != after {
            return Err("prompt registry changed during retrieval context acquisition".to_string());
        }
        if result.0.generation_vector.prompt_registry_revision != after.revision {
            return Err(
                "retrieval context belongs to another prompt registry revision".to_string(),
            );
        }
        Ok(result)
    }

    fn acquire_context_for_request_before(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
        deadline: std::time::Instant,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        let before = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        let result = self.external.acquire_context_for_request_before(
            owner,
            body_generation,
            request,
            deadline,
        )?;
        result.0.validate().map_err(|error| error.to_string())?;
        let after = self
            .pipeline
            .current_registry()
            .map_err(|error| error.to_string())?;
        if before != after {
            return Err("prompt registry changed during retrieval context acquisition".to_string());
        }
        if result.0.generation_vector.prompt_registry_revision != after.revision {
            return Err(
                "retrieval context belongs to another prompt registry revision".to_string(),
            );
        }
        crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        Ok(result)
    }

    fn delivers_hnmf(&self, owner: &AgentId) -> bool {
        self.external.delivers_hnmf(owner)
    }

    fn canary_policy_version(&self) -> u8 {
        self.external.canary_policy_version()
    }

    fn canary_threshold_ppm(&self) -> u32 {
        self.external.canary_threshold_ppm()
    }

    fn canary_cohort_salt(&self) -> codex_hepta_types::Digest32 {
        self.external.canary_cohort_salt()
    }

    fn shadow_maximum_channel_candidates(&self) -> u32 {
        self.external.shadow_maximum_channel_candidates()
    }

    fn shadow_maximum_nodes(&self) -> usize {
        self.external.shadow_maximum_nodes()
    }

    fn shadow_maximum_synapses(&self) -> usize {
        self.external.shadow_maximum_synapses()
    }

    fn shadow_maximum_settling_steps(&self) -> u8 {
        self.external.shadow_maximum_settling_steps()
    }
}

#[cfg(test)]
#[path = "prompt_runtime_current_tests.rs"]
mod tests;
