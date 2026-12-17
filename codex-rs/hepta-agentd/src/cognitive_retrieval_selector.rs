//! Historical selector issuance and fresh reads through the existing owner.
//!
//! The original append result is retained, including its original disposition,
//! sequence and chain digest. Neither a retry nor a later observation substitutes
//! the current tail for that result. There is no second Ledger writer here.

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1;
use crate::CognitiveRetrievalAssignmentCurrentV1;
use crate::CognitiveRetrievalAssignmentSelectorV1;

use super::CognitiveRetrievalLearningSink;

/// Private construction is restricted to an actual append and a borrowed view
/// from that same writer. Clones retain a historical result, not authorization.
#[derive(Clone, Debug)]
pub(crate) struct RetainedRetrievalAssignmentReceiptV1 {
    receipt: AppendReceipt,
    ledger_binding_digest: Digest32,
    record_id: StableId,
    episode_id: StableId,
    predecessor_chain_digest: Digest32,
    context_exposed: bool,
    published_context_digest: Option<Digest32>,
}

impl RetainedRetrievalAssignmentReceiptV1 {
    pub(super) fn from_owner(
        writer: &LedgerWriter,
        assignment: &RetrievalAssignmentFact,
        receipt: AppendReceipt,
    ) -> Result<Self, String> {
        let view = writer
            .current_retrieval_assignment_from_receipt(&assignment.record_id, &receipt)
            .map_err(|error| error.to_string())?;
        if view.assignment() != assignment {
            return Err("retrieval append selected another assignment".to_string());
        }
        Ok(Self {
            receipt,
            ledger_binding_digest: view.ledger_binding_digest(),
            record_id: assignment.record_id.clone(),
            episode_id: assignment.episode_id.clone(),
            predecessor_chain_digest: view.record().predecessor_chain_digest,
            context_exposed: assignment.context_exposed,
            published_context_digest: assignment.published_context_digest,
        })
    }

    #[cfg(test)]
    pub(super) fn append_receipt(&self) -> &AppendReceipt {
        &self.receipt
    }

    pub(crate) fn selector(
        &self,
        owner: &AgentId,
        owner_generation: u64,
    ) -> Result<CognitiveRetrievalAssignmentSelectorV1, String> {
        let episode = self
            .episode_id
            .as_str()
            .strip_prefix("retrieval-episode-v2:")
            .ok_or_else(|| "retrieval append lacks an owner publication identity".to_string())?;
        let (request_id, publication) = episode
            .split_once(':')
            .ok_or_else(|| "retrieval append has an invalid publication identity".to_string())?;
        let original_request_id = request_id
            .parse::<u64>()
            .map_err(|_| "retrieval append has an invalid original request ID".to_string())?;
        let selector = CognitiveRetrievalAssignmentSelectorV1 {
            schema_version: COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1,
            owner_agent_id: owner.clone(),
            owner_generation,
            publication_id: publication.to_string(),
            original_request_id,
            ledger_binding_digest: self.ledger_binding_digest.to_string(),
            record_id: self.record_id.as_str().to_string(),
            episode_id: self.episode_id.as_str().to_string(),
            sequence: self.receipt.sequence.get(),
            event_digest: self.receipt.event_digest.to_string(),
            predecessor_chain_digest: self.predecessor_chain_digest.to_string(),
            chain_digest: self.receipt.chain_digest.to_string(),
            context_exposed: self.context_exposed,
            published_context_digest: self.published_context_digest.map(|value| value.to_string()),
        };
        validate_owner_selector(owner, &selector)?;
        Ok(selector)
    }
}

pub(super) fn record_id_for_publication(
    owner: &AgentId,
    generation: u64,
    original_request_id: u64,
    publication_id: Digest32,
) -> Result<StableId, String> {
    let mut bytes = b"hepta.agentd.retrieval-assignment.v2".to_vec();
    let owner_bytes = owner.as_str().as_bytes();
    bytes.extend_from_slice(
        &u64::try_from(owner_bytes.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    bytes.extend_from_slice(owner_bytes);
    bytes.extend_from_slice(&generation.to_be_bytes());
    bytes.extend_from_slice(&original_request_id.to_be_bytes());
    bytes.extend_from_slice(publication_id.as_array());
    StableId::new(format!(
        "retrieval-assignment-v2:{}",
        Digest32::of_bytes(&bytes)
    ))
    .map_err(|error| error.to_string())
}

fn validate_owner_selector(
    owner: &AgentId,
    selector: &CognitiveRetrievalAssignmentSelectorV1,
) -> Result<(), String> {
    selector.validate()?;
    if &selector.owner_agent_id != owner {
        return Err("retrieval selector belongs to another configured Agent".to_string());
    }
    let publication = selector
        .publication_id
        .parse::<Digest32>()
        .map_err(|error| error.to_string())?;
    if record_id_for_publication(
        owner,
        selector.owner_generation,
        selector.original_request_id,
        publication,
    )?
    .as_str()
        != selector.record_id
    {
        return Err("retrieval selector record is not the issued publication".to_string());
    }
    Ok(())
}

impl CognitiveRetrievalLearningSink {
    /// Recheck the exact historical selector through this existing configured
    /// writer. This does not consult a serving lease, append a fact, repair the
    /// witness, or copy the complete Ledger. Old generations may be observed;
    /// they do not regain permission to serve a new model request.
    pub(crate) fn current_assignment_selector(
        &self,
        owner: &AgentId,
        selector: &CognitiveRetrievalAssignmentSelectorV1,
    ) -> Result<CognitiveRetrievalAssignmentCurrentV1, String> {
        validate_owner_selector(owner, selector)?;
        let writer = self
            .writer
            .lock()
            .map_err(|_| "retrieval learning ledger writer lock poisoned".to_string())?;
        let view = writer
            .current_retrieval_assignment(
                selector
                    .ledger_binding_digest
                    .parse::<Digest32>()
                    .map_err(|error| error.to_string())?,
                &StableId::new(selector.record_id.clone()).map_err(|error| error.to_string())?,
                selector
                    .event_digest
                    .parse::<Digest32>()
                    .map_err(|error| error.to_string())?,
            )
            .map_err(|error| error.to_string())?;
        let fact = view.assignment();
        let record = view.record();
        if record.sequence.get() != selector.sequence
            || record.chain_digest.to_string() != selector.chain_digest
            || record.predecessor_chain_digest.to_string() != selector.predecessor_chain_digest
            || fact.episode_id.as_str() != selector.episode_id
            || fact.context_exposed != selector.context_exposed
            || fact.published_context_digest.map(|value| value.to_string())
                != selector.published_context_digest
        {
            return Err("retrieval selector differs from the original active row".to_string());
        }
        let witness = view.witness();
        let observed = CognitiveRetrievalAssignmentCurrentV1 {
            schema_version: COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1,
            selector: selector.clone(),
            witness_sequence: witness.anchor.sequence,
            witness_chain_digest: witness.anchor.chain_digest.to_string(),
        };
        observed.validate()?;
        Ok(observed)
    }
}

#[cfg(test)]
#[path = "cognitive_retrieval_selector_tests.rs"]
mod tests;
