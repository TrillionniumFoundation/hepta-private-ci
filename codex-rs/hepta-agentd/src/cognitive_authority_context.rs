//! Read current production authority through the already attached SQLite owner.
//! This binds retrieval currentness, not permission to read or perform effects.

use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::LocalLeaseOutboxError;
use codex_hepta_memory::ProductionWriterError;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdProductionWriterHost;
use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalEngramSource;
use crate::cognitive_context::CognitiveContextError;

/// Bind an existing external context to the exact attached production writer.
///
/// Construction opens no store, creates no lease, and grants no read authority.
/// Attach the same host to `AgentdConfig` first. Agentd's asynchronous read and
/// final-use boundaries recheck its retained live verifier and durable lease;
/// the external provider still supplies and validates every context field.
pub struct ProductionAuthorityRetrievalContext {
    host: Arc<AgentdProductionWriterHost>,
    external: Arc<dyn CurrentMemoryRetrievalContext>,
}

impl ProductionAuthorityRetrievalContext {
    pub fn new(
        host: Arc<AgentdProductionWriterHost>,
        external: Arc<dyn CurrentMemoryRetrievalContext>,
    ) -> Result<Self, AgentdError> {
        if host.production_mutation().is_none() {
            return Err(ProductionWriterError::LiveVerifierRequired.into());
        }
        if external
            .production_authority()
            .is_some_and(|current| !Arc::ptr_eq(&host, &current))
        {
            return Err(AgentdError::Invalid(
                "retrieval context already binds a different production owner".to_string(),
            ));
        }
        Ok(Self { host, external })
    }
}

impl CurrentMemoryRetrievalContext for ProductionAuthorityRetrievalContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let writer = self.host.writer();
        if writer.owner_agent_id() != owner || self.host.spawn_generation() != body_generation {
            return Err("retrieval authority owner or Fleet spawn mismatch".to_string());
        }
        let context = self.external.current(owner, body_generation)?;
        if context.generation_vector.authority_epoch != writer.authority().authority_epoch {
            return Err("retrieval authority epoch differs from the attached writer".to_string());
        }
        Ok(context)
    }

    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        let writer = self.host.writer();
        if writer.owner_agent_id() != owner || self.host.spawn_generation() != body_generation {
            return Err("retrieval authority owner or Fleet spawn mismatch".to_string());
        }
        let context = self
            .external
            .current_for_request(owner, body_generation, request)?;
        if context.generation_vector.authority_epoch != writer.authority().authority_epoch {
            return Err("retrieval authority epoch differs from the attached writer".to_string());
        }
        Ok(context)
    }

    fn request_source(&self) -> Option<std::sync::Arc<crate::CurrentMemoryRequestSourceV1>> {
        self.external.request_source()
    }

    fn engram_source(&self) -> MemoryRetrievalEngramSource {
        self.external.engram_source()
    }

    fn production_authority(&self) -> Option<Arc<AgentdProductionWriterHost>> {
        Some(Arc::clone(&self.host))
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
        let writer = self.host.writer();
        if writer.owner_agent_id() != owner || self.host.spawn_generation() != body_generation {
            return Err("retrieval authority owner or Fleet spawn mismatch".to_string());
        }
        let result = self.external.acquire_context(owner, body_generation)?;
        if result.0.generation_vector.authority_epoch != writer.authority().authority_epoch {
            return Err("retrieval authority epoch differs from the attached writer".to_string());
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
        let writer = self.host.writer();
        if writer.owner_agent_id() != owner || self.host.spawn_generation() != body_generation {
            return Err("retrieval authority owner or Fleet spawn mismatch".to_string());
        }
        let result = self
            .external
            .acquire_context_before(owner, body_generation, deadline)?;
        if result.0.generation_vector.authority_epoch != writer.authority().authority_epoch {
            return Err("retrieval authority epoch differs from the attached writer".to_string());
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
        let writer = self.host.writer();
        if writer.owner_agent_id() != owner || self.host.spawn_generation() != body_generation {
            return Err("retrieval authority owner or Fleet spawn mismatch".to_string());
        }
        let result = self
            .external
            .acquire_context_for_request(owner, body_generation, request)?;
        if result.0.generation_vector.authority_epoch != writer.authority().authority_epoch {
            return Err("retrieval authority epoch differs from the attached writer".to_string());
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
        let writer = self.host.writer();
        if writer.owner_agent_id() != owner || self.host.spawn_generation() != body_generation {
            return Err("retrieval authority owner or Fleet spawn mismatch".to_string());
        }
        let result = self.external.acquire_context_for_request_before(
            owner,
            body_generation,
            request,
            deadline,
        )?;
        if result.0.generation_vector.authority_epoch != writer.authority().authority_epoch {
            return Err("retrieval authority epoch differs from the attached writer".to_string());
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

/// One immutable grant binding, verified again around awaited owner work.
#[derive(Clone)]
pub(crate) struct VerifiedProductionAuthority {
    host: Arc<AgentdProductionWriterHost>,
    pub(crate) digest: Digest32,
    pub(crate) authority_epoch: u64,
}

impl VerifiedProductionAuthority {
    pub(crate) async fn acquire(
        host: Arc<AgentdProductionWriterHost>,
        store: &CognitiveStore,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<Self, CognitiveContextError> {
        let writer = host.writer();
        if writer.owner_agent_id() != owner
            || store.owner_agent_id() != owner
            || host.spawn_generation() != body_generation
            || writer.database_path() != store.path()
        {
            return Err(writer_error(ProductionWriterError::AuthorityRejected(
                "retrieval authority does not belong to this attached owner and Fleet spawn"
                    .to_string(),
            )));
        }
        writer
            .verify_current_authority()
            .await
            .map_err(writer_error)?;
        let authority = writer.authority();
        let bytes = serde_json::to_vec(&(
            "hepta.agentd.retrieval-production-authority.v1",
            owner,
            body_generation,
            writer.lease_id(),
            writer.generation(),
            &authority.grant_digest,
            authority.authority_epoch,
            authority.owner_epoch,
            authority.lease_expires_at_unix_seconds,
        ))
        .map_err(|error| writer_error(ProductionWriterError::Invalid(error.to_string())))?;
        let authority_epoch = authority.authority_epoch;
        Ok(Self {
            host,
            digest: Digest32::of_bytes(&bytes),
            authority_epoch,
        })
    }

    pub(crate) async fn revalidate(
        &self,
        store: &CognitiveStore,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<(), CognitiveContextError> {
        let current = Self::acquire(Arc::clone(&self.host), store, owner, body_generation).await?;
        if current.digest != self.digest {
            return Err(writer_error(ProductionWriterError::StaleReceipt));
        }
        Ok(())
    }
}

fn writer_error(error: ProductionWriterError) -> CognitiveContextError {
    match error {
        ProductionWriterError::Local(LocalLeaseOutboxError::Store(error)) => error.into(),
        ProductionWriterError::Local(LocalLeaseOutboxError::Corrupt(message)) => {
            CognitiveStoreError::Corrupt(message).into()
        }
        ProductionWriterError::Durability(message) => {
            CognitiveStoreError::Unavailable(message).into()
        }
        error @ (ProductionWriterError::Local(_)
        | ProductionWriterError::AuthorityRejected(_)
        | ProductionWriterError::AuthorityExpired { .. }
        | ProductionWriterError::AuthorityAgentMismatch(_)
        | ProductionWriterError::Invalid(_)
        | ProductionWriterError::StaleReceipt
        | ProductionWriterError::WriterBusy
        | ProductionWriterError::FinalUse(_)
        | ProductionWriterError::ConsumerEntryRejected(_)
        | ProductionWriterError::CheckpointFenced
        | ProductionWriterError::LiveVerifierRequired) => {
            CognitiveContextError::ProductionAuthority(error)
        }
    }
}
