//! Bind a subsequent Memory request to an existing, approved run input.
//! This supplies request identity, not model/encoder CURRENT or read authority.

use std::sync::Arc;
use std::sync::OnceLock;
use std::sync::Weak;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_types::Digest32;

use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalEngramSource;
use crate::RunPhase;
use crate::RunReceipt;
use crate::RunSnapshot;
use crate::cognitive_context::CognitiveContextError;
use crate::lane_b_runtime::CurrentRunMemoryInputV1;
use crate::state::AgentdState;

/// An opaque observation of the same existing Objective and run owners.
///
/// The approved input comes from a completed canonical preparation and actual
/// context attachment. It is never the ContextPlan returned by this retrieval.
/// This cannot bootstrap the first Objective-to-Memory retrieval: that request
/// still needs its own independently approved input CURRENT source.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryRetrievalRequestV1 {
    owner: AgentId,
    spawn_generation: u64,
    input: CurrentRunMemoryInputV1,
    objective_digest: Digest32,
    approved_context_digest: Digest32,
}

impl MemoryRetrievalRequestV1 {
    pub(crate) fn new(
        owner: AgentId,
        spawn_generation: u64,
        input: CurrentRunMemoryInputV1,
    ) -> Result<Self, String> {
        let objective_digest = input
            .snapshot
            .objective_digest
            .parse()
            .map_err(|_| "approved run objective digest is invalid".to_string())?;
        let approved_context_digest = input
            .receipt
            .context_digest
            .as_deref()
            .ok_or_else(|| "approved run has no attached input".to_string())?
            .parse()
            .map_err(|_| "approved run input digest is invalid".to_string())?;
        Ok(Self {
            owner,
            spawn_generation,
            input,
            objective_digest,
            approved_context_digest,
        })
    }

    pub fn owner(&self) -> &AgentId {
        &self.owner
    }
    pub fn spawn_generation(&self) -> u64 {
        self.spawn_generation
    }
    pub fn run_id(&self) -> &str {
        &self.input.snapshot.run_id
    }
    pub fn revision(&self) -> u64 {
        self.input.receipt.revision
    }
    pub fn run_snapshot(&self) -> &RunSnapshot {
        &self.input.snapshot
    }
    pub fn run_receipt(&self) -> &RunReceipt {
        &self.input.receipt
    }
    pub fn objective_digest(&self) -> Digest32 {
        self.objective_digest
    }
    pub fn approved_context_digest(&self) -> Digest32 {
        self.approved_context_digest
    }

    /// Compare, never repair, the external provider's complete current context.
    pub fn require_context(&self, context: &RetrievalExecutionContextV1) -> Result<(), String> {
        context.validate().map_err(|error| error.to_string())?;
        if context.objective_digest != self.objective_digest
            || context.approved_context_digest != self.approved_context_digest
            || context.generation_vector.authority_epoch != self.input.snapshot.authority_epoch
        {
            return Err("retrieval context belongs to another approved run input".to_string());
        }
        Ok(())
    }

    pub(crate) fn binding_digest(&self) -> Result<Digest32, String> {
        let run = &self.input.snapshot;
        let receipt = &self.input.receipt;
        let approval = &self.input.approval;
        let phase = match receipt.phase {
            RunPhase::ContextAttached => "context_attached",
            RunPhase::Dispatched => "dispatched",
            _ => return Err("approved run is no longer readable".to_string()),
        };
        // Explicit tuple framing binds every immutable runtime snapshot field,
        // revision/incarnation, exact attachment and durable publication. The
        // existing full provider digest remains a separate nested input.
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.approved-memory-request.v1",
            (&self.owner, self.spawn_generation),
            (
                &run.run_id,
                &run.request_digest,
                &run.objective_digest,
                &run.body_digest,
                &run.artifact_set_digest,
                run.authority_epoch,
                run.generation,
                &run.fence_digest,
                run.deadline_ms,
            ),
            (
                receipt.revision,
                phase,
                &receipt.context_digest,
                &receipt.compilation_receipt_digest,
            ),
            (
                approval.incarnation,
                approval.publication_sequence,
                approval.record_digest.to_string(),
                approval.chain_digest.to_string(),
                approval.observation_digest.to_string(),
            ),
        ))
        .map_err(|error| error.to_string())?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// A per-request reread handle for the exact Agentd owner, with no constructor
/// exposed to callers. The first identity is only a comparison pin: every read
/// consults both real owners again. Nothing serves a cached CURRENT result.
pub struct CurrentMemoryRequestSourceV1 {
    state: Weak<AgentdState>,
    run_id: String,
    expected_revision: u64,
    expected: OnceLock<MemoryRetrievalRequestV1>,
    #[cfg(test)]
    pub(crate) before_read: Option<Box<dyn Fn() + Send + Sync>>,
}

impl CurrentMemoryRequestSourceV1 {
    pub(crate) fn new(state: &Arc<AgentdState>, run_id: String, expected_revision: u64) -> Self {
        Self {
            state: Arc::downgrade(state),
            run_id,
            expected_revision,
            expected: OnceLock::new(),
            #[cfg(test)]
            before_read: None,
        }
    }

    pub(crate) fn read(&self) -> Result<MemoryRetrievalRequestV1, String> {
        #[cfg(test)]
        if let Some(before_read) = &self.before_read {
            before_read();
        }
        let state = self
            .state
            .upgrade()
            .ok_or_else(|| "the original request owner is unavailable".to_string())?;
        let current = state
            .read_approved_memory_request(&self.run_id, self.expected_revision)
            .map_err(|error| error.to_string())?;
        let expected = self.expected.get_or_init(|| current.clone());
        if expected != &current {
            return Err("approved run input changed during retrieval".to_string());
        }
        Ok(current)
    }
}

pub(crate) struct RequestBoundRetrievalContext {
    external: Option<Arc<dyn CurrentMemoryRetrievalContext>>,
    source: Arc<CurrentMemoryRequestSourceV1>,
}

impl RequestBoundRetrievalContext {
    pub(crate) fn new(
        external: Option<Arc<dyn CurrentMemoryRetrievalContext>>,
        source: Arc<CurrentMemoryRequestSourceV1>,
    ) -> Self {
        Self { external, source }
    }
}

impl RequestBoundRetrievalContext {
    fn acquire_bound_context(
        &self,
        owner: &AgentId,
        spawn_generation: u64,
        supplied_request: Option<&MemoryRetrievalRequestV1>,
        deadline: Option<std::time::Instant>,
    ) -> Result<
        (
            RetrievalExecutionContextV1,
            codex_hepta_types::Digest32,
            Option<u64>,
        ),
        String,
    > {
        if let Some(deadline) = deadline {
            crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        }
        let request = self.source.read()?;
        crate::cognitive_retrieval_context::require_retrieval_request_identity(
            owner,
            spawn_generation,
            &request,
        )?;
        if supplied_request.is_some_and(|supplied| supplied != &request) {
            return Err("approved request differs from the bound Run request".to_string());
        }
        let external = self.external.as_ref().ok_or_else(|| {
            "no authenticated external CURRENT provider is configured".to_string()
        })?;
        let result = match deadline {
            Some(deadline) => external.acquire_context_for_request_before(
                owner,
                spawn_generation,
                &request,
                deadline,
            )?,
            None => external.acquire_context_for_request(owner, spawn_generation, &request)?,
        };
        request.require_context(&result.0)?;
        if self.source.read()? != request {
            return Err("approved request changed during provider acquisition".to_string());
        }
        if let Some(deadline) = deadline {
            crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        }
        Ok(result)
    }
}

impl CurrentMemoryRetrievalContext for RequestBoundRetrievalContext {
    fn current(
        &self,
        owner: &AgentId,
        spawn_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        self.acquire_bound_context(owner, spawn_generation, None, None)
            .map(|(context, _, _)| context)
    }

    fn request_source(&self) -> Option<Arc<CurrentMemoryRequestSourceV1>> {
        Some(Arc::clone(&self.source))
    }

    fn engram_source(&self) -> MemoryRetrievalEngramSource {
        self.external
            .as_ref()
            .map_or(MemoryRetrievalEngramSource::Provider, |p| p.engram_source())
    }

    fn production_authority(&self) -> Option<Arc<crate::AgentdProductionWriterHost>> {
        self.external
            .as_ref()
            .and_then(|p| p.production_authority())
    }

    fn compact_source(
        &self,
    ) -> Option<Arc<crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1>> {
        self.external.as_ref().and_then(|p| p.compact_source())
    }

    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        self.acquire_bound_context(owner, body_generation, Some(request), None)
            .map(|(context, _, _)| context)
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
        self.acquire_bound_context(owner, body_generation, None, None)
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
        self.acquire_bound_context(owner, body_generation, None, Some(deadline))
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
        self.acquire_bound_context(owner, body_generation, Some(request), None)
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
        self.acquire_bound_context(owner, body_generation, Some(request), Some(deadline))
    }

    fn delivers_hnmf(&self, owner: &AgentId) -> bool {
        self.external
            .as_ref()
            .map_or_else(|| true, |external| external.delivers_hnmf(owner))
    }

    fn canary_policy_version(&self) -> u8 {
        self.external
            .as_ref()
            .map_or_else(|| 1, |external| external.canary_policy_version())
    }

    fn canary_threshold_ppm(&self) -> u32 {
        self.external.as_ref().map_or_else(
            || crate::cognitive_retrieval_context::DEFAULT_CANARY_THRESHOLD_PPM,
            |external| external.canary_threshold_ppm(),
        )
    }

    fn canary_cohort_salt(&self) -> codex_hepta_types::Digest32 {
        self.external.as_ref().map_or_else(
            || {
                codex_hepta_types::Digest32::of_bytes(
                    crate::cognitive_retrieval_context::DEFAULT_CANARY_COHORT_DOMAIN,
                )
            },
            |external| external.canary_cohort_salt(),
        )
    }

    fn shadow_maximum_channel_candidates(&self) -> u32 {
        self.external.as_ref().map_or_else(
            || {
                u32::try_from(codex_hepta_memory_retrieval::MAX_GENERATION_BOUND_CANDIDATES)
                    .unwrap_or(u32::MAX)
            },
            |external| external.shadow_maximum_channel_candidates(),
        )
    }

    fn shadow_maximum_nodes(&self) -> usize {
        self.external.as_ref().map_or_else(
            || codex_hepta_memory_retrieval::MAX_ENGRAM_NODES,
            |external| external.shadow_maximum_nodes(),
        )
    }

    fn shadow_maximum_synapses(&self) -> usize {
        self.external.as_ref().map_or_else(
            || codex_hepta_memory_retrieval::MAX_ENGRAM_SYNAPSES,
            |external| external.shadow_maximum_synapses(),
        )
    }

    fn shadow_maximum_settling_steps(&self) -> u8 {
        self.external.as_ref().map_or_else(
            || codex_hepta_memory_retrieval::MAX_ENGRAM_SETTLING_STEPS,
            |external| external.shadow_maximum_settling_steps(),
        )
    }
}

pub(crate) async fn revalidate_request(
    source: Arc<CurrentMemoryRequestSourceV1>,
) -> Result<MemoryRetrievalRequestV1, CognitiveContextError> {
    tokio::task::spawn_blocking(move || source.read())
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)
}

pub(crate) async fn revalidate_after<T>(
    result: Result<T, CognitiveContextError>,
    current: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    store: &codex_hepta_memory::CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
) -> Result<T, CognitiveContextError> {
    let value = result?;
    if let Some(source) = current.and_then(|p| p.request_source()) {
        let authority = match current.and_then(|p| p.production_authority()) {
            Some(host) => Some(
                crate::cognitive_authority_context::VerifiedProductionAuthority::acquire(
                    host,
                    store,
                    owner,
                    body_generation,
                )
                .await?,
            ),
            None => None,
        };
        let request = revalidate_request(source).await;
        // Request rereading is an extra await after the original preparation.
        // Preserve the same typed authority rejection priority across it.
        if let Some(authority) = &authority {
            authority.revalidate(store, owner, body_generation).await?;
        }
        request?;
    }
    Ok(value)
}

/// Reobserve the original request through the same request budget and host pool.
#[allow(clippy::too_many_arguments)]
pub(crate) async fn revalidate_after_with_work<T>(
    result: Result<T, CognitiveContextError>,
    current: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    store: &codex_hepta_memory::CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    executor: &crate::retrieval_executor::RetrievalExecutor,
    work: &crate::retrieval_executor::RetrievalRequestWork,
) -> Result<T, CognitiveContextError> {
    let value = result?;
    work.checkpoint()
        .map_err(CognitiveContextError::ReadUnavailable)?;
    if let Some(source) = current.and_then(|p| p.request_source()) {
        let authority = match current.and_then(|p| p.production_authority()) {
            Some(host) => {
                let store = store.clone();
                let owner = owner.clone();
                Some(executor.run_async(work, async move {
                    crate::cognitive_authority_context::VerifiedProductionAuthority::acquire(
                        host, &store, &owner, body_generation,
                    ).await
                }).await.map_err(CognitiveContextError::ReadUnavailable)??)
            }
            None => None,
        };
        let request = executor
            .run(
                work,
                crate::retrieval_executor::RetrievalBlockingKind::Core,
                move |_| source.read(),
            )
            .await
            .map_err(|_| CognitiveContextError::RetrievalContextUnavailable);
        // Keep typed production-authority failure priority across the extra
        // request read without renewing its original deadline or capacity.
        if let Some(authority) = authority {
            let store = store.clone();
            let owner = owner.clone();
            executor
                .run_async(work, async move {
                    authority.revalidate(&store, &owner, body_generation).await
                })
                .await
                .map_err(CognitiveContextError::ReadUnavailable)??;
        }
        request?;
    }
    work.checkpoint()
        .map_err(CognitiveContextError::ReadUnavailable)?;
    Ok(value)
}
