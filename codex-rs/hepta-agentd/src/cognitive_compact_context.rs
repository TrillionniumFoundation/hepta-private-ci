//! Compose an already authenticated external context with the existing Compact
//! owner's actual CURRENT. No model, Prompt, authority or Engram value is made
//! here, and the owner is never opened, recovered or mutated by this adapter.

use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::AgentdError;
use crate::CurrentMemoryRetrievalContext;
use crate::MemoryRetrievalEngramSource;
use crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;

const COMPACT_CURRENT_DOMAIN: &[u8] = b"hepta.agentd.compact-current-context.v1\0";

/// Explicit composition of existing authorities, not a default CURRENT source.
///
/// The external provider must supply a valid complete context. Its fifteen
/// non-Compact generation fields must equal the verified publication's source
/// vector; its Compact field must name the resulting checkpoint generation.
/// An incompatible context is rejected rather than overwritten or repaired.
pub struct OwnerCompactRetrievalContext {
    external: Arc<dyn CurrentMemoryRetrievalContext>,
    compact: Arc<AgentdCompactionCheckpointHostV1>,
}

impl OwnerCompactRetrievalContext {
    /// Validate the real owner asynchronously before exposing this composition.
    /// Existing synchronous providers retain their blocking-pool execution.
    pub async fn new(
        external: Arc<dyn CurrentMemoryRetrievalContext>,
        compact: Arc<AgentdCompactionCheckpointHostV1>,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<Self, AgentdError> {
        if external.compact_source().is_some() {
            return Err(AgentdError::Invalid(
                "a Compact CURRENT owner is already configured".to_string(),
            ));
        }
        require_owner(&compact, owner, body_generation).map_err(AgentdError::Invalid)?;
        let current = Arc::clone(&external);
        let owned = owner.clone();
        let context = tokio::task::spawn_blocking(move || current.current(&owned, body_generation))
            .await
            .map_err(|error| AgentdError::Invalid(error.to_string()))?
            .map_err(AgentdError::Invalid)?;
        context
            .validate()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        bind_current_compact(&compact, &context, owner, body_generation)
            .await
            .map_err(AgentdError::Invalid)?;
        Ok(Self { external, compact })
    }
}

impl CurrentMemoryRetrievalContext for OwnerCompactRetrievalContext {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        // This is still only the external provider's synchronous contract.
        // Agentd's async load always reads the advertised Compact owner before
        // returning or binding this value. No blocking runtime is introduced.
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
        self.external.engram_source()
    }

    fn production_authority(&self) -> Option<Arc<crate::AgentdProductionWriterHost>> {
        self.external.production_authority()
    }

    fn compact_source(&self) -> Option<Arc<AgentdCompactionCheckpointHostV1>> {
        Some(Arc::clone(&self.compact))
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

fn require_owner(
    compact: &AgentdCompactionCheckpointHostV1,
    owner: &AgentId,
    body_generation: u64,
) -> Result<(), String> {
    if compact.owner_agent_id() != owner.as_str() || compact.spawn_generation() != body_generation {
        return Err("Compact CURRENT owner or Agent generation mismatch".to_string());
    }
    Ok(())
}

fn now_seconds() -> Result<u64, String> {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .map_err(|_| "Compact CURRENT clock precedes the Unix epoch".to_string())
}

pub(crate) async fn bind_current_compact(
    compact: &AgentdCompactionCheckpointHostV1,
    context: &RetrievalExecutionContextV1,
    owner: &AgentId,
    body_generation: u64,
) -> Result<Digest32, String> {
    require_owner(compact, owner, body_generation)?;
    // The owner validates integer-second lease/manifest deadlines at the
    // supplied time. Accept only a read whose before/after samples are in that
    // same second. A crossed boundary gets one new pure read; a second crossing
    // or regression fails closed instead of using a now-expired selection.
    let mut stable_selection = None;
    let mut previous_after = None;
    for _ in 0..2 {
        let before = now_seconds()?;
        if previous_after.is_some_and(|previous| before < previous) {
            return Err("Compact CURRENT clock regressed between owner reads".to_string());
        }
        let selection = compact
            .read_current_checkpoint(
                context.generation_vector.scope_id.as_str(),
                context.generation_vector.purpose_id.as_str(),
                before,
            )
            .await
            .map_err(|error| error.to_string())?
            .ok_or_else(|| "Compact CURRENT is unavailable".to_string())?;
        let after = now_seconds()?;
        if after < before {
            return Err("Compact CURRENT clock regressed during its owner read".to_string());
        }
        if after == before {
            stable_selection = Some(selection);
            break;
        }
        previous_after = Some(after);
    }
    let selection = stable_selection
        .ok_or_else(|| "Compact CURRENT clock advanced across both owner reads".to_string())?;
    require_owner(compact, owner, body_generation)?;
    if selection.owner_id() != owner.as_str()
        || selection.scope_id() != context.generation_vector.scope_id.as_str()
        || selection.purpose_id() != context.generation_vector.purpose_id.as_str()
    {
        return Err("Compact CURRENT selection belongs to another context".to_string());
    }
    let publication = selection.publication();
    let source = publication.candidate().source_snapshot();
    let checkpoint = publication.candidate().checkpoint();
    let current_generation =
        Generation::new(selection.generation()).map_err(|error| error.to_string())?;
    if checkpoint.generation != current_generation {
        return Err("Compact CURRENT selection and checkpoint generation disagree".to_string());
    }
    // The source vector is the cut that was compressed. For a successor it
    // names the predecessor Compact generation, not the newly published one.
    // Change only the comparison projection; never rewrite the supplied context.
    let mut expected = source.vector.clone();
    expected.compact_checkpoint_generation = current_generation;
    if context.generation_vector != expected {
        return Err(
            "Compact CURRENT and the external generation vector are incoherent".to_string(),
        );
    }
    context.validate().map_err(|error| error.to_string())?;
    let mut bytes = COMPACT_CURRENT_DOMAIN.to_vec();
    bytes.extend_from_slice(context.binding_digest().as_array());
    bytes.extend_from_slice(Digest32::of_bytes(owner.as_str().as_bytes()).as_array());
    bytes.extend_from_slice(&body_generation.to_le_bytes());
    bytes.extend_from_slice(source.vector_digest.as_array());
    bytes.extend_from_slice(&selection.generation().to_le_bytes());
    bytes.extend_from_slice(selection.checkpoint_digest().as_array());
    bytes.extend_from_slice(selection.publication_digest().as_array());
    bytes.extend_from_slice(publication.archive_digest().as_array());
    bytes.extend_from_slice(publication.root_key_digest().as_array());
    bytes.extend_from_slice(publication.registry_digest().as_array());
    bytes.push(u8::from(selection.fell_back_from_revoked_head()));
    Ok(Digest32::of_bytes(&bytes))
}
