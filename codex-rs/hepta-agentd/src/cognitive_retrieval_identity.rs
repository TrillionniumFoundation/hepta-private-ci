//! Stable operation identity is separate from the transport RPC counter.
//! The caller must retain its original operation; this module allocates no ID,
//! proves no durable caller intent, and never grants permission to redispatch.
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::RetrievalRecordingErrorV2;

const REQUEST_DOMAIN: &[u8] = b"hepta.agentd.retrieval-input.v2\0";
const RECORD_DOMAIN: &[u8] = b"hepta.agentd.retrieval-operation-record.v2\0";
const EPISODE_DOMAIN: &[u8] = b"hepta.agentd.retrieval-operation-episode.v2\0";

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct RetrievalCommitQueryV2 {
    owner: AgentId,
    body_generation: u64,
    operation_id: StableId,
    ledger_binding: Digest32,
    request_digest: Digest32,
    record_id: StableId,
    episode_id: StableId,
}

impl RetrievalCommitQueryV2 {
    /// Constructs a read-only lookup from already retained original identity.
    /// A digest here is a lookup constraint, not a reconstructed query or grant.
    pub(crate) fn new(
        owner: AgentId,
        body_generation: u64,
        operation_id: StableId,
        ledger_binding: Digest32,
        request_digest: Digest32,
    ) -> Result<Self, RetrievalRecordingErrorV2> {
        if body_generation == 0 || ledger_binding.is_zero() || request_digest.is_zero() {
            return Err(RetrievalRecordingErrorV2::InvalidIdentity);
        }
        let mut record = RECORD_DOMAIN.to_vec();
        push(&mut record, owner.as_str().as_bytes());
        record.extend_from_slice(&body_generation.to_be_bytes());
        push(&mut record, operation_id.as_str().as_bytes());
        let record_digest = Digest32::of_bytes(&record);
        let mut episode = EPISODE_DOMAIN.to_vec();
        episode.extend_from_slice(record_digest.as_array());
        episode.extend_from_slice(ledger_binding.as_array());
        episode.extend_from_slice(request_digest.as_array());
        let record_id = StableId::new(format!("retrieval.v2:{record_digest}"))
            .map_err(|_| RetrievalRecordingErrorV2::InvalidIdentity)?;
        let episode_id = StableId::new(format!(
            "retrieval-episode.v2:{}",
            Digest32::of_bytes(&episode)
        ))
        .map_err(|_| RetrievalRecordingErrorV2::InvalidIdentity)?;
        Ok(Self {
            owner,
            body_generation,
            operation_id,
            ledger_binding,
            request_digest,
            record_id,
            episode_id,
        })
    }

    /// Hashes the actual bounded input before any Memory read or writer lookup.
    pub(crate) fn for_request(
        owner: AgentId,
        body_generation: u64,
        operation_id: StableId,
        ledger_binding: Digest32,
        query: &str,
        limit: u16,
    ) -> Result<Self, RetrievalRecordingErrorV2> {
        Self::new(
            owner,
            body_generation,
            operation_id,
            ledger_binding,
            request_digest(query, limit)?,
        )
    }

    pub(crate) fn matches_request(&self, query: &str, limit: u16) -> bool {
        request_digest(query, limit).is_ok_and(|digest| digest == self.request_digest)
    }
    pub(crate) fn owner(&self) -> &AgentId {
        &self.owner
    }
    pub(crate) fn body_generation(&self) -> u64 {
        self.body_generation
    }
    pub(crate) fn operation_id(&self) -> &StableId {
        &self.operation_id
    }
    pub(crate) fn ledger_binding(&self) -> Digest32 {
        self.ledger_binding
    }
    pub(crate) fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
    pub(crate) fn record_id(&self) -> &StableId {
        &self.record_id
    }
    pub(crate) fn episode_id(&self) -> &StableId {
        &self.episode_id
    }
}

fn request_digest(query: &str, limit: u16) -> Result<Digest32, RetrievalRecordingErrorV2> {
    if query.is_empty() || query.len() > 2_048 || !(1..=4).contains(&limit) {
        return Err(RetrievalRecordingErrorV2::InvalidIdentity);
    }
    let mut bytes = REQUEST_DOMAIN.to_vec();
    push(&mut bytes, query.as_bytes());
    bytes.extend_from_slice(&limit.to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

fn push(bytes: &mut Vec<u8>, value: &[u8]) {
    // All inputs are bounded: AgentId, StableId (128 bytes), or query (2048).
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}
