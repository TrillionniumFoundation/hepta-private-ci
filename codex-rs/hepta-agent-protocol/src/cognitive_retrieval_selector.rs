//! Versioned transport for an original owner's historical retrieval ACK.
//!
//! Every field is an untrusted lookup coordinate after transport. This is not
//! a signed grant, a model-use receipt, or permission to train. A consumer must
//! ask the configured original Ledger owner to check current active state and
//! its independent witness before using the selected assignment again.

pub use codex_hepta_contracts::COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1;
pub use codex_hepta_contracts::CognitiveRetrievalAssignmentSelectorV1;
use serde::Deserialize;
use serde::Serialize;

use crate::CognitiveContextRevalidation;

pub const COGNITIVE_RETRIEVAL_OWNER_SELECTOR_CAPABILITY: &str =
    "cognitive.retrieval.owner-selector";

/// An explicitly negotiated response. The old three-field revalidation wire
/// shape remains unchanged, including its denial of unknown fields.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CognitiveContextAcknowledgmentV1 {
    pub schema_version: u32,
    pub revalidation: CognitiveContextRevalidation,
    pub retrieval_assignment: Option<CognitiveRetrievalAssignmentSelectorV1>,
}

impl CognitiveContextAcknowledgmentV1 {
    pub fn validate(&self) -> Result<(), String> {
        if self.schema_version != COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1 {
            return Err("unsupported cognitive acknowledgment version".to_string());
        }
        if let Some(selector) = &self.retrieval_assignment {
            selector.validate()?;
        }
        Ok(())
    }
}

/// A fresh read-only observation returned by the configured original owner.
/// This says nothing about active state after the observation or another
/// learning Ledger; no outcome, reward or activation is included.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CognitiveRetrievalAssignmentCurrentV1 {
    pub schema_version: u32,
    pub selector: CognitiveRetrievalAssignmentSelectorV1,
    pub witness_sequence: u64,
    pub witness_chain_digest: String,
}

impl CognitiveRetrievalAssignmentCurrentV1 {
    pub fn validate(&self) -> Result<(), String> {
        self.selector.validate()?;
        if self.schema_version != COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1
            || self.witness_sequence < self.selector.sequence
            || (self.witness_sequence == self.selector.sequence
                && self.witness_chain_digest != self.selector.chain_digest)
        {
            return Err("retrieval selector is not covered by its observed witness".to_string());
        }
        digest(&self.witness_chain_digest, false)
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
#[path = "cognitive_retrieval_selector_tests.rs"]
mod tests;
