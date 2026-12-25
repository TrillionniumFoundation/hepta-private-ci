//! Explicit host-owned current context for generation-bound memory retrieval.
//!
//! The provider authenticates and freezes generations owned outside the SQLite
//! memory store. Agentd never fabricates model, prompt, encoder, compact,
//! authority, retrieval-profile, or engram generations.

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;

/// Host-owned currentness boundary for HNMF retrieval composition.
///
/// Implementations must authenticate their registry/source independently,
/// return the exact current context for the requested Agent generation, bound
/// any blocking I/O, and fail closed after revocation. Agentd compares the
/// returned context digest again immediately before response publication.
pub trait CurrentMemoryRetrievalContext: Send + Sync {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String>;

    /// Select a subsequent request by its real approved input identity. The
    /// default preserves existing providers while rejecting a mismatched input;
    /// an authenticated provider may override this to select among concurrent runs.
    /// Startup still calls `current`, before any run exists.
    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        if request.owner() != owner || request.spawn_generation() != body_generation {
            return Err("approved request belongs to another Agentd owner".to_string());
        }
        let context = self.current(owner, body_generation)?;
        request.require_context(&context)?;
        Ok(context)
    }

    /// The exact request owner, when this provider is bound by the control route.
    /// Transparent wrappers must forward this handle; it is not a CURRENT cache.
    fn request_source(&self) -> Option<std::sync::Arc<crate::CurrentMemoryRequestSourceV1>> {
        None
    }

    /// An optional, stable existing Compact owner. Agentd awaits its pure
    /// CURRENT read after this provider's original blocking-pool call and at
    /// each existing revalidation boundary. None preserves the original path.
    fn compact_source(
        &self,
    ) -> Option<std::sync::Arc<crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1>>
    {
        None
    }

    /// A stable, explicitly attached production owner, never a fabricated epoch.
    /// Wrappers must forward this handle unchanged. Agentd performs live
    /// verification asynchronously; returning a handle grants no read permission.
    fn production_authority(&self) -> Option<std::sync::Arc<crate::AgentdProductionWriterHost>> {
        None
    }

    /// A stable source choice. Existing providers retain their original graph.
    /// Selecting the attached owner does not authenticate external generations.
    fn engram_source(&self) -> MemoryRetrievalEngramSource {
        MemoryRetrievalEngramSource::Provider
    }
}
/// Select the Engram authority without changing the external current context.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MemoryRetrievalEngramSource {
    Provider,
    CognitiveStore,
}

/// Opt in to the attached SQLite owner's current Engram and its exact read cut.
///
/// The supplied provider still authenticates every external field and keeps its
/// original full validation and reread contract. This adapter supplies neither
/// those fields nor a default CURRENT provider. Agentd performs the owner read
/// on its existing asynchronous path; `current` opens no owner or runtime.
pub struct OwnerEngramRetrievalContext {
    external: std::sync::Arc<dyn CurrentMemoryRetrievalContext>,
}

impl OwnerEngramRetrievalContext {
    pub fn new(external: std::sync::Arc<dyn CurrentMemoryRetrievalContext>) -> Self {
        Self { external }
    }
}

impl CurrentMemoryRetrievalContext for OwnerEngramRetrievalContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        self.external.current(owner, body_generation)
    }

    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        self.external
            .current_for_request(owner, body_generation, request)
    }

    fn request_source(&self) -> Option<std::sync::Arc<crate::CurrentMemoryRequestSourceV1>> {
        self.external.request_source()
    }

    fn engram_source(&self) -> MemoryRetrievalEngramSource {
        MemoryRetrievalEngramSource::CognitiveStore
    }

    fn production_authority(&self) -> Option<std::sync::Arc<crate::AgentdProductionWriterHost>> {
        self.external.production_authority()
    }

    fn compact_source(
        &self,
    ) -> Option<std::sync::Arc<crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1>>
    {
        self.external.compact_source()
    }
}
