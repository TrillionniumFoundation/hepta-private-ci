//! Retain the negotiated ACK and compose read-only observations of both owners.
//!
//! Agentd owns the retrieval Ledger; this Worker owns the inference journal.
//! Their bindings remain separate. No receipt is inserted into a Decision
//! index, and neither a delivery ACK nor model completion creates a reward.

use codex_hepta_agentd::CognitiveContextAcknowledgmentV1;
use codex_hepta_agentd::CognitiveContextSnapshot;
use codex_hepta_agentd::CognitiveRetrievalAssignmentCurrentV1;
use codex_hepta_agentd::CognitiveRetrievalAssignmentSelectorV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalAssignmentSelectorV1;
use codex_hepta_infer_core::durable_control::NativeRetrievalAssignmentTerminalViewV1;
use codex_hepta_infer_core::durable_control::native::NativePreEffectAbortToken;

use super::AgentdClient;
use super::AppServerModelDriver;
use super::Digest32;
use super::DurableInferenceControl;
use super::NativeRunControl;
use super::Result;

pub(super) async fn retain_acknowledged_selector(
    owner: &AgentdClient,
    control: &mut NativeRunControl<'_>,
    token: NativePreEffectAbortToken,
    snapshot: &CognitiveContextSnapshot,
) -> Result<(NativePreEffectAbortToken, Result<Option<Digest32>>)> {
    let selector = match owner.acknowledge_cognitive_context_v1(snapshot).await {
        Ok(acknowledgment) => validated_selector(snapshot, acknowledgment),
        Err(error) => Err(error.into()),
    };
    match selector {
        Ok(Some(selector)) => {
            let (token, retained) = control
                .retain_native_retrieval_selector(token, native_selector(selector))
                .await?;
            Ok((token, retained.map(Some)))
        }
        Ok(None) => Ok((token, Ok(None))),
        Err(error) => Ok((token, Err(error))),
    }
}

/// The explicit typed retrieval route already retained its original assignment
/// ACK under its own operation identity. Its serving lease has no legacy
/// publication-learning input, so this final-use ACK must not return a legacy
/// selector. Never translate that selector into the typed delivery proof.
pub(super) async fn acknowledge_typed_context(
    owner: &AgentdClient,
    snapshot: &CognitiveContextSnapshot,
) -> Result<()> {
    let acknowledgment = owner.acknowledge_cognitive_context_v1(snapshot).await?;
    validate_typed_acknowledgment(snapshot, acknowledgment)
}

fn validate_typed_acknowledgment(
    snapshot: &CognitiveContextSnapshot,
    acknowledgment: CognitiveContextAcknowledgmentV1,
) -> Result<()> {
    if validated_selector(snapshot, acknowledgment)?.is_some() {
        return Err("typed retrieval Context returned a legacy publication selector".into());
    }
    Ok(())
}

fn validated_selector(
    snapshot: &CognitiveContextSnapshot,
    acknowledgment: CognitiveContextAcknowledgmentV1,
) -> Result<Option<CognitiveRetrievalAssignmentSelectorV1>> {
    acknowledgment.validate()?;
    let current = &acknowledgment.revalidation;
    if current.snapshot_digest != snapshot.snapshot_digest
        || current.read_digest != snapshot.read_digest
        || usize::from(current.verified_item_count) != snapshot.items.len()
    {
        return Err("retrieval ACK returned a different exact response".into());
    }
    if let Some(selector) = &acknowledgment.retrieval_assignment {
        if selector.context_exposed == snapshot.items.is_empty() {
            return Err("retrieval ACK exposure differs from the actual context".into());
        }
        let expected = (!snapshot.items.is_empty())
            .then(|| {
                serde_json::to_vec(snapshot).map(|bytes| Digest32::of_bytes(&bytes).to_string())
            })
            .transpose()?;
        if selector.published_context_digest != expected {
            return Err("retrieval ACK does not bind the exact serialized owner context".into());
        }
    }
    Ok(acknowledgment.retrieval_assignment)
}

fn native_selector(
    value: CognitiveRetrievalAssignmentSelectorV1,
) -> NativeRetrievalAssignmentSelectorV1 {
    NativeRetrievalAssignmentSelectorV1 {
        schema_version: value.schema_version,
        owner_agent_id: value.owner_agent_id.to_string(),
        owner_generation: value.owner_generation,
        publication_id: value.publication_id,
        original_request_id: value.original_request_id,
        ledger_binding_digest: value.ledger_binding_digest,
        record_id: value.record_id,
        episode_id: value.episode_id,
        sequence: value.sequence,
        event_digest: value.event_digest,
        predecessor_chain_digest: value.predecessor_chain_digest,
        chain_digest: value.chain_digest,
        context_exposed: value.context_exposed,
        published_context_digest: value.published_context_digest,
    }
}

fn owner_selector(
    value: &NativeRetrievalAssignmentSelectorV1,
) -> Result<CognitiveRetrievalAssignmentSelectorV1> {
    let selector = CognitiveRetrievalAssignmentSelectorV1 {
        schema_version: value.schema_version,
        owner_agent_id: codex_hepta_contracts::AgentId::parse(&value.owner_agent_id)?,
        owner_generation: value.owner_generation,
        publication_id: value.publication_id.clone(),
        original_request_id: value.original_request_id,
        ledger_binding_digest: value.ledger_binding_digest.clone(),
        record_id: value.record_id.clone(),
        episode_id: value.episode_id.clone(),
        sequence: value.sequence,
        event_digest: value.event_digest.clone(),
        predecessor_chain_digest: value.predecessor_chain_digest.clone(),
        chain_digest: value.chain_digest.clone(),
        context_exposed: value.context_exposed,
        published_context_digest: value.published_context_digest.clone(),
    };
    selector.validate()?;
    Ok(selector)
}

/// A borrowed native terminal plus a fresh observation of the separately owned
/// original retrieval Ledger. This is not an atomic transaction across owners.
/// A later training consumer must repeat currentness checks and still provide
/// its actual authenticated Decision/outcome/credit lineage independently.
#[derive(Debug)]
pub struct NativeRetrievalRelationV1<'owner> {
    native: NativeRetrievalAssignmentTerminalViewV1<'owner>,
    ledger: CognitiveRetrievalAssignmentCurrentV1,
}

impl<'owner> NativeRetrievalRelationV1<'owner> {
    pub fn native(&self) -> &NativeRetrievalAssignmentTerminalViewV1<'owner> {
        &self.native
    }

    pub fn ledger_observation(&self) -> &CognitiveRetrievalAssignmentCurrentV1 {
        &self.ledger
    }
}

impl AppServerModelDriver {
    /// Read the selected terminal and query the original Agentd-owned Ledger.
    /// This never runs a model, writes either journal, opens another writer,
    /// consults an expired serving registry, or manufactures learning evidence.
    pub async fn current_retrieval_relation_v1<'owner>(
        &self,
        control: &'owner DurableInferenceControl,
        request_id: &str,
        expected_physical_record_digest: Digest32,
        expected_binding_digest: Digest32,
    ) -> Result<NativeRetrievalRelationV1<'owner>> {
        let native = control.current_native_retrieval_assignment_terminal(
            request_id,
            expected_physical_record_digest,
            expected_binding_digest,
        )?;
        let selector = owner_selector(native.selector())?;
        let owner = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )?;
        let ledger = owner.current_retrieval_assignment_v1(selector).await?;
        Ok(NativeRetrievalRelationV1 { native, ledger })
    }
}

#[cfg(test)]
#[path = "native_retrieval_selector_tests.rs"]
mod tests;
