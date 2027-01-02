//! Host-supplied, generation-bound retrieval-context lease adapter.
//!
//! Local snapshot digests prove structural integrity and local revision CAS;
//! they do not authenticate a snapshot or establish independent rollback safety.
//! The host must supply its current authenticated source explicitly, including
//! after recovery. Every use delegates to that source outside the local lock,
//! then rechecks the exact local revision, context, and original lease interval.

use std::sync::Arc;
use std::sync::RwLock;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_types::Digest32;

use crate::CurrentMemoryRetrievalContext;

const GENERATION_IDENTITY_DOMAIN: &[u8] = b"hepta.agentd.retrieval-generation-identity.v1";
const PROVIDER_SNAPSHOT_DOMAIN: &[u8] = b"hepta.agentd.retrieval-provider-snapshot.v1";

/// Host-managed snapshot of a local lease and revision, not an authority token.
///
/// The host owns authentic/latest snapshot selection at recovery. Validation
/// checks structural bindings; it does not supply a durable rollback witness.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryRetrievalContextSnapshotV1 {
    pub owner: AgentId,
    pub body_generation: u64,
    pub revision: u64,
    pub issued_at_unix_ms: u64,
    pub expires_at_unix_ms: u64,
    pub revoked: bool,
    pub context: RetrievalExecutionContextV1,
    pub context_binding_digest: Digest32,
    pub generation_identity_digest: Digest32,
    pub snapshot_digest: Digest32,
}

impl MemoryRetrievalContextSnapshotV1 {
    fn new(
        owner: AgentId,
        body_generation: u64,
        revision: u64,
        issued_at_unix_ms: u64,
        expires_at_unix_ms: u64,
        revoked: bool,
        context: RetrievalExecutionContextV1,
    ) -> Result<Self, String> {
        let mut value = Self {
            owner,
            body_generation,
            revision,
            issued_at_unix_ms,
            expires_at_unix_ms,
            revoked,
            context_binding_digest: context.binding_digest(),
            generation_identity_digest: generation_identity_digest(&context),
            context,
            snapshot_digest: Digest32::ZERO,
        };
        value.snapshot_digest = value.compute_snapshot_digest();
        value.validate()?;
        Ok(value)
    }

    /// Validate structural bindings without authenticating the snapshot source.
    pub fn validate(&self) -> Result<(), String> {
        if self.body_generation == 0 {
            return Err("retrieval provider body generation must be non-zero".to_string());
        }
        if self.revision == 0 {
            return Err("retrieval provider revision must be non-zero".to_string());
        }
        if self.issued_at_unix_ms >= self.expires_at_unix_ms {
            return Err("retrieval provider lease interval is empty".to_string());
        }
        self.context
            .validate()
            .map_err(|error| format!("invalid retrieval execution context: {error}"))?;
        if self.context_binding_digest != self.context.binding_digest() {
            return Err("retrieval provider context binding digest mismatch".to_string());
        }
        if self.generation_identity_digest != generation_identity_digest(&self.context) {
            return Err("retrieval provider generation identity mismatch".to_string());
        }
        if self.snapshot_digest != self.compute_snapshot_digest() {
            return Err("retrieval provider snapshot digest mismatch".to_string());
        }
        Ok(())
    }

    #[must_use]
    pub fn compute_snapshot_digest(&self) -> Digest32 {
        let mut bytes = PROVIDER_SNAPSHOT_DOMAIN.to_vec();
        push_bytes(&mut bytes, self.owner.as_str().as_bytes());
        bytes.extend_from_slice(&self.body_generation.to_be_bytes());
        bytes.extend_from_slice(&self.revision.to_be_bytes());
        bytes.extend_from_slice(&self.issued_at_unix_ms.to_be_bytes());
        bytes.extend_from_slice(&self.expires_at_unix_ms.to_be_bytes());
        bytes.push(u8::from(self.revoked));
        bytes.extend_from_slice(self.context_binding_digest.as_array());
        bytes.extend_from_slice(self.generation_identity_digest.as_array());
        Digest32::of_bytes(&bytes)
    }
}

/// A local lease/revision guard around an independently authenticated source.
///
/// No context is manufactured or loaded from ambient files. Revocation, expiry,
/// current-source errors, and any local change during a delegated read fail
/// closed. The delegate retains the existing trait's bounded-I/O obligation.
pub struct ProductMemoryRetrievalContextV1 {
    state: RwLock<MemoryRetrievalContextSnapshotV1>,
    authoritative: Arc<dyn CurrentMemoryRetrievalContext>,
}

impl ProductMemoryRetrievalContextV1 {
    /// Bind a host-supplied context to a local lease and explicit current source.
    pub fn new(
        owner: AgentId,
        body_generation: u64,
        context: RetrievalExecutionContextV1,
        issued_at_unix_ms: u64,
        expires_at_unix_ms: u64,
        authoritative: Arc<dyn CurrentMemoryRetrievalContext>,
    ) -> Result<Self, String> {
        Ok(Self {
            state: RwLock::new(MemoryRetrievalContextSnapshotV1::new(
                owner,
                body_generation,
                /*revision*/ 1,
                issued_at_unix_ms,
                expires_at_unix_ms,
                /*revoked*/ false,
                context,
            )?),
            authoritative,
        })
    }

    /// Restore local state selected by the host, without restarting its lease.
    ///
    /// Recovery does not establish authenticity or rollback safety. Every
    /// subsequent current call still consults the explicit authoritative
    /// source and rejects a stale, revoked, mismatched, or expired context.
    pub fn recover(
        snapshot: MemoryRetrievalContextSnapshotV1,
        authoritative: Arc<dyn CurrentMemoryRetrievalContext>,
    ) -> Result<Self, String> {
        snapshot.validate()?;
        Ok(Self {
            state: RwLock::new(snapshot),
            authoritative,
        })
    }

    /// Export local state for host-managed persistence; no file is written here.
    pub fn snapshot(&self) -> Result<MemoryRetrievalContextSnapshotV1, String> {
        self.state
            .read()
            .map_err(|_| "retrieval provider read lock poisoned".to_string())
            .map(|state| state.clone())
    }

    /// Replace a local context only at its current revision.
    ///
    /// The authoritative source must also admit it before a read can succeed.
    pub fn rotate(
        &self,
        expected_revision: u64,
        context: RetrievalExecutionContextV1,
        issued_at_unix_ms: u64,
        expires_at_unix_ms: u64,
    ) -> Result<MemoryRetrievalContextSnapshotV1, String> {
        let mut state = self
            .state
            .write()
            .map_err(|_| "retrieval provider write lock poisoned".to_string())?;
        if state.revision != expected_revision {
            return Err(format!(
                "retrieval provider revision conflict: expected {expected_revision}, current {}",
                state.revision
            ));
        }
        let revision = state
            .revision
            .checked_add(1)
            .ok_or_else(|| "retrieval provider revision overflow".to_string())?;
        let next = MemoryRetrievalContextSnapshotV1::new(
            state.owner.clone(),
            state.body_generation,
            revision,
            issued_at_unix_ms,
            expires_at_unix_ms,
            /*revoked*/ false,
            context,
        )?;
        *state = next.clone();
        Ok(next)
    }

    /// Revoke the local lease with the same optimistic revision fence.
    pub fn revoke(
        &self,
        expected_revision: u64,
    ) -> Result<MemoryRetrievalContextSnapshotV1, String> {
        let mut state = self
            .state
            .write()
            .map_err(|_| "retrieval provider write lock poisoned".to_string())?;
        if state.revision != expected_revision {
            return Err(format!(
                "retrieval provider revision conflict: expected {expected_revision}, current {}",
                state.revision
            ));
        }
        let revision = state
            .revision
            .checked_add(1)
            .ok_or_else(|| "retrieval provider revision overflow".to_string())?;
        let next = MemoryRetrievalContextSnapshotV1::new(
            state.owner.clone(),
            state.body_generation,
            revision,
            state.issued_at_unix_ms,
            state.expires_at_unix_ms,
            /*revoked*/ true,
            state.context.clone(),
        )?;
        *state = next.clone();
        Ok(next)
    }
}

impl ProductMemoryRetrievalContextV1 {
    fn acquire_checked(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: Option<&crate::MemoryRetrievalRequestV1>,
        deadline: Option<std::time::Instant>,
    ) -> Result<(RetrievalExecutionContextV1, Digest32, Option<u64>), String> {
        if let Some(deadline) = deadline {
            crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        }
        let state = self.snapshot()?;
        state.validate()?;
        if &state.owner != owner || state.body_generation != body_generation {
            return Err("retrieval provider identity or generation mismatch".to_string());
        }
        if state.revoked {
            return Err("retrieval provider context is revoked".to_string());
        }
        let now = now_unix_ms()?;
        if now < state.issued_at_unix_ms || now >= state.expires_at_unix_ms {
            return Err("retrieval provider lease is not current".to_string());
        }
        // Never hold the local state lock while invoking an external source.
        if let Some(request) = request {
            crate::cognitive_retrieval_context::require_retrieval_request_identity(
                owner,
                body_generation,
                request,
            )?;
        }
        let (authoritative, authoritative_binding, authoritative_lease) = match (request, deadline)
        {
            (Some(request), Some(deadline)) => self
                .authoritative
                .acquire_context_for_request_before(owner, body_generation, request, deadline)?,
            (Some(request), None) => {
                self.authoritative
                    .acquire_context_for_request(owner, body_generation, request)?
            }
            (None, Some(deadline)) => {
                self.authoritative
                    .acquire_context_before(owner, body_generation, deadline)?
            }
            (None, None) => self.authoritative.acquire_context(owner, body_generation)?,
        };
        authoritative
            .validate()
            .map_err(|error| format!("invalid authoritative retrieval context: {error}"))?;
        if authoritative != state.context
            || authoritative.binding_digest() != state.context_binding_digest
            || generation_identity_digest(&authoritative) != state.generation_identity_digest
        {
            return Err(
                "authoritative retrieval context does not match local snapshot".to_string(),
            );
        }
        let current = self
            .state
            .read()
            .map_err(|_| "retrieval provider read lock poisoned".to_string())?;
        if current.revision != state.revision || current.snapshot_digest != state.snapshot_digest {
            return Err("retrieval provider changed during authoritative read".to_string());
        }
        let now = now_unix_ms()?;
        if now < current.issued_at_unix_ms || now >= current.expires_at_unix_ms {
            return Err("retrieval provider lease is not current".to_string());
        }
        // A local snapshot never establishes a signed product lease. Its
        // revision still participates in revalidation of the delegated proof.
        let lease = authoritative_lease.map(|expires| expires.min(state.expires_at_unix_ms));
        if lease.is_some_and(|expires| now >= expires) {
            return Err("retrieval provider lease is not current".to_string());
        }
        let mut binding = b"hepta.agentd.retrieval-local-delegated-lifecycle.v1".to_vec();
        binding.extend_from_slice(state.snapshot_digest.as_array());
        binding.extend_from_slice(authoritative_binding.as_array());
        if let Some(deadline) = deadline {
            crate::cognitive_retrieval_context::check_retrieval_deadline(deadline)?;
        }
        Ok((state.context, Digest32::of_bytes(&binding), lease))
    }
}

impl CurrentMemoryRetrievalContext for ProductMemoryRetrievalContextV1 {
    fn current(
        &self,
        owner: &AgentId,
        body_generation: u64,
    ) -> Result<RetrievalExecutionContextV1, String> {
        self.acquire_checked(owner, body_generation, None, None)
            .map(|(context, _, _)| context)
    }

    fn current_for_request(
        &self,
        owner: &AgentId,
        body_generation: u64,
        request: &crate::MemoryRetrievalRequestV1,
    ) -> Result<RetrievalExecutionContextV1, String> {
        self.acquire_checked(owner, body_generation, Some(request), None)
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
        self.acquire_checked(owner, body_generation, None, None)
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
        self.acquire_checked(owner, body_generation, None, Some(deadline))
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
        self.acquire_checked(owner, body_generation, Some(request), None)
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
        self.acquire_checked(owner, body_generation, Some(request), Some(deadline))
    }

    fn delivers_hnmf(&self, owner: &AgentId) -> bool {
        self.authoritative.delivers_hnmf(owner)
    }

    fn canary_policy_version(&self) -> u8 {
        self.authoritative.canary_policy_version()
    }

    fn canary_threshold_ppm(&self) -> u32 {
        self.authoritative.canary_threshold_ppm()
    }

    fn canary_cohort_salt(&self) -> codex_hepta_types::Digest32 {
        self.authoritative.canary_cohort_salt()
    }

    fn shadow_maximum_channel_candidates(&self) -> u32 {
        self.authoritative.shadow_maximum_channel_candidates()
    }

    fn shadow_maximum_nodes(&self) -> usize {
        self.authoritative.shadow_maximum_nodes()
    }

    fn shadow_maximum_synapses(&self) -> usize {
        self.authoritative.shadow_maximum_synapses()
    }

    fn shadow_maximum_settling_steps(&self) -> u8 {
        self.authoritative.shadow_maximum_settling_steps()
    }
}

fn generation_identity_digest(context: &RetrievalExecutionContextV1) -> Digest32 {
    let vector = &context.generation_vector;
    let mut bytes = GENERATION_IDENTITY_DOMAIN.to_vec();
    bytes.extend_from_slice(vector.digest().as_array());
    bytes.extend_from_slice(vector.retrieval_profile_digest.as_array());
    bytes.extend_from_slice(vector.encoder_preprocessor_digest.as_array());
    bytes.extend_from_slice(vector.model_digest.as_array());
    bytes.extend_from_slice(vector.tokenizer_digest.as_array());
    bytes.extend_from_slice(vector.template_digest.as_array());
    bytes.extend_from_slice(vector.tool_schema_digest.as_array());
    bytes.extend_from_slice(context.retrieval_policy.digest().as_array());
    bytes.extend_from_slice(context.engram_snapshot.snapshot_digest.as_array());
    bytes.extend_from_slice(context.dynamics_policy.digest().as_array());
    Digest32::of_bytes(&bytes)
}

fn now_unix_ms() -> Result<u64, String> {
    u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| format!("system clock before Unix epoch: {error}"))?
            .as_millis(),
    )
    .map_err(|error| format!("system clock milliseconds overflow: {error}"))
}

fn push_bytes(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&u64::try_from(value.len()).unwrap_or(u64::MAX).to_be_bytes());
    bytes.extend_from_slice(value);
}

#[cfg(test)]
#[path = "cognitive_retrieval_provider_tests.rs"]
mod tests;
