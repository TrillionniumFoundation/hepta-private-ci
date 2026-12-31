//! Historical retrieval lookup coordinates shared by owners and protocol adapters.
//!
//! This is an untrusted transport value, not an authority grant, a model-use
//! receipt, or permission to train. The configured original Ledger owner must
//! independently verify its active record and witness before every later use.

use serde::Deserialize;
use serde::Serialize;

use crate::AgentId;

pub const COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1: u32 = 1;

/// Exact coordinates retained from the original successful append. The client
/// request ID is correlation data; owner generation and publication identity
/// make the record identity independent of a client's local counter.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CognitiveRetrievalAssignmentSelectorV1 {
    pub schema_version: u32,
    pub owner_agent_id: AgentId,
    pub owner_generation: u64,
    pub publication_id: String,
    pub original_request_id: u64,
    pub ledger_binding_digest: String,
    pub record_id: String,
    pub episode_id: String,
    pub sequence: u64,
    pub event_digest: String,
    pub predecessor_chain_digest: String,
    pub chain_digest: String,
    pub context_exposed: bool,
    pub published_context_digest: Option<String>,
}

impl CognitiveRetrievalAssignmentSelectorV1 {
    pub fn validate(&self) -> Result<(), String> {
        if self.schema_version != COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1
            || self.owner_generation == 0
            || self.sequence == 0
        {
            return Err("invalid retrieval selector version, generation or sequence".to_string());
        }
        for value in [
            &self.publication_id,
            &self.ledger_binding_digest,
            &self.event_digest,
            &self.chain_digest,
        ] {
            digest(value, false)?;
        }
        digest(&self.predecessor_chain_digest, self.sequence == 1)?;
        if (self.sequence == 1)
            != self
                .predecessor_chain_digest
                .bytes()
                .all(|byte| byte == b'0')
        {
            return Err("retrieval selector predecessor disagrees with sequence".to_string());
        }
        let record_digest = self
            .record_id
            .strip_prefix("retrieval-assignment-v2:")
            .ok_or_else(|| "invalid retrieval selector record identity".to_string())?;
        digest(record_digest, false)?;
        if self.episode_id
            != format!(
                "retrieval-episode-v2:{}:{}",
                self.original_request_id, self.publication_id
            )
        {
            return Err(
                "retrieval selector episode disagrees with original publication".to_string(),
            );
        }
        if self.context_exposed != self.published_context_digest.is_some() {
            return Err("retrieval selector exposure disagrees with context binding".to_string());
        }
        if let Some(value) = &self.published_context_digest {
            digest(value, false)?;
        }
        Ok(())
    }
}

fn digest(value: &str, allow_zero: bool) -> Result<(), String> {
    if value.len() != 64
        || (!allow_zero && value.bytes().all(|byte| byte == b'0'))
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err("invalid retrieval selector digest".to_string());
    }
    Ok(())
}

#[cfg(test)]
#[path = "retrieval_selector_tests.rs"]
mod tests;
