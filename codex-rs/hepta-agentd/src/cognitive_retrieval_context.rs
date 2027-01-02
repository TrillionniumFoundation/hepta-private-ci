//! Explicit host-owned current context for generation-bound memory retrieval.
//!
//! The provider authenticates and freezes generations owned outside the SQLite
//! memory store. Agentd never fabricates model, prompt, encoder, compact,
//! authority, retrieval-profile, or engram generations.

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory_retrieval::MAX_ENGRAM_NODES;
use codex_hepta_memory_retrieval::MAX_ENGRAM_SETTLING_STEPS;
use codex_hepta_memory_retrieval::MAX_ENGRAM_SYNAPSES;
use codex_hepta_memory_retrieval::MAX_GENERATION_BOUND_CANDIDATES;
use codex_hepta_types::Digest32;

pub(crate) const DEFAULT_CANARY_THRESHOLD_PPM: u32 = 50_000;
pub(crate) const DEFAULT_CANARY_COHORT_DOMAIN: &[u8] = b"hepta.retrieval.default-canary-cohort.v1";

// Source descriptor rollout metadata is retained as explicit host input.
// AgentdConfig still owns current request-ID mode selection; these accessors
// do not silently switch the serving profile or its failure policy.

/// Host-owned currentness boundary for HNMF retrieval composition.
///
/// Implementations must authenticate their registry/source independently,
/// return the exact current context for the requested Agent generation, bound
/// any blocking I/O, and fail closed after revocation. Agentd compares the
/// returned context digest again immediately before response publication.
pub trait CurrentMemoryRetrievalContext: Send + Sync {
    /// Delivery arm is fixed by the host. Shadow observations are not exposure.
    fn delivers_hnmf(&self, _owner: &AgentId) -> bool {
        true
    }

    /// Version 1 preserves the historical fixed five-percent cohort. Version 2
    /// uses the protected descriptor ppm/salt policy.
    fn canary_policy_version(&self) -> u8 {
        1
    }

    /// Host-owned canary allocation. One million means every owner; zero means
    /// no owner. Product bootstrap v2 overrides this only from a pinned,
    /// protected descriptor.
    fn canary_threshold_ppm(&self) -> u32 {
        DEFAULT_CANARY_THRESHOLD_PPM
    }

    /// Salt is part of the rollout identity so an owner cohort cannot be
    /// silently reused across independent policy generations.
    fn canary_cohort_salt(&self) -> Digest32 {
        Digest32::of_bytes(DEFAULT_CANARY_COHORT_DOMAIN)
    }

    /// Shadow evaluation has a separate structural budget. Exceeding it skips
    /// shadow work and preserves compatibility delivery; canary/required
    /// delivery continues to use the independently validated product limits.
    fn shadow_maximum_channel_candidates(&self) -> u32 {
        u32::try_from(MAX_GENERATION_BOUND_CANDIDATES).unwrap_or(u32::MAX)
    }

    fn shadow_maximum_nodes(&self) -> usize {
        MAX_ENGRAM_NODES
    }

    fn shadow_maximum_synapses(&self) -> usize {
        MAX_ENGRAM_SYNAPSES
    }

    fn shadow_maximum_settling_steps(&self) -> u8 {
        MAX_ENGRAM_SETTLING_STEPS
    }

    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String>;

    /// Acquire within the request's existing absolute budget. Custom providers
    /// must override this to pass the deadline to blocking transports. The
    /// compatibility default rejects expired/late results but cannot preempt I/O.
    fn acquire_context_before(
        &self,
        owner: &AgentId,
        body_generation: u64,
        deadline: std::time::Instant,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        check_retrieval_deadline(deadline)?;
        let result = self.acquire_context(owner, body_generation)?;
        check_retrieval_deadline(deadline)?;
        Ok(result)
    }

    /// Atomically return payload, lifecycle binding and absolute lease deadline.
    /// The binding must cover the payload AND publication epoch/sequence/lease.
    /// Separate current/epoch/deadline reads are not an atomic observation.
    /// The legacy default preserves the prior payload-only host contract; None
    /// is explicitly NOT evidence of a signed product lease.
    fn acquire_context(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        let context = self.current(owner, body_generation)?;
        context.validate().map_err(|error| error.to_string())?;
        let binding = context.binding_digest();
        Ok((context, binding, None))
    }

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

    /// Atomically select a real approved request and retain its lifecycle proof.
    /// Legacy selectors keep their original request behavior and explicitly return
    /// no signed lease. Signed providers override this with one atomic observation.
    fn acquire_context_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        require_retrieval_request_identity(owner, body_generation, request)?;
        let context = self.current_for_request(owner, body_generation, request)?;
        context.validate().map_err(|error| error.to_string())?;
        request.require_context(&context)?;
        let binding = context.binding_digest();
        Ok((context, binding, None))
    }

    /// Preserve the caller's absolute deadline across request selection.
    /// Blocking transports must forward this same deadline to their observation.
    fn acquire_context_for_request_before(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
        deadline: std::time::Instant,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        check_retrieval_deadline(deadline)?;
        let result = self.acquire_context_for_request(owner, body_generation, request)?;
        check_retrieval_deadline(deadline)?;
        Ok(result)
    }
}

/// Expiry cannot be renewed by moving to another stage or provider operation.
pub(crate) fn check_retrieval_deadline(deadline: std::time::Instant) -> Result<(), String> {
    if std::time::Instant::now() >= deadline {
        Err("retrieval provider request deadline exceeded".to_string())
    } else {
        Ok(())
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
        let result = self.external.acquire_context(owner, body_generation)?;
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
        let result = self
            .external
            .acquire_context_before(owner, body_generation, deadline)?;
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
        let result = self
            .external
            .acquire_context_for_request(owner, body_generation, request)?;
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
        let result = self.external.acquire_context_for_request_before(
            owner,
            body_generation,
            request,
            deadline,
        )?;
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

pub(crate) fn require_retrieval_request_identity(
    owner: &AgentId,
    body_generation: u64,
    request: &crate::MemoryRetrievalRequestV1,
) -> Result<(), String> {
    if request.owner() != owner || request.spawn_generation() != body_generation {
        return Err("approved request belongs to another Agentd owner".to_string());
    }
    Ok(())
}
