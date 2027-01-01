//! Optional same-process host join of the two actual, non-hydratable owner
//! observations. This records historical association, never a new-use grant.
use codex_hepta_agentd::AgentContextAttachment;
use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_agentd::AgentRunSnapshot;
use codex_hepta_agentd::AgentdObservedObjectiveInputV1;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use serde::Deserialize;

use super::super::Result;
use super::NativeObservedIntelligenceSourceV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeObservedCanonicalHistoryV1 {
    objective: AgentdObservedObjectiveInputV1,
    native_source_digest: Digest32,
    digest: Digest32,
}

impl NativeObservedCanonicalHistoryV1 {
    pub fn objective(&self) -> &AgentdObservedObjectiveInputV1 {
        &self.objective
    }
    pub fn native_source_digest(&self) -> Digest32 {
        self.native_source_digest
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub(super) fn join(
        objective: AgentdObservedObjectiveInputV1,
        source: &NativeObservedIntelligenceSourceV1,
    ) -> Result<Self> {
        let handoff = objective
            .canonical_handoff()
            .ok_or("historical objective lacks an actual canonical admission")?;
        let left: Handoff = serde_json::from_slice(handoff.payload_bytes())?;
        let right: Source = serde_json::from_slice(source.payload())?;
        require_handoff_match(&left, &right)?;
        if left.owner != objective.owner().as_str()
            || left.spawn_generation != objective.generation()
            || left.objective_observation_digest != objective.observation_digest().to_string()
            || left.publication_sequence != objective.publication_sequence()
            || left.publication_record_digest != objective.record_digest().to_string()
            || left.publication_chain_digest != objective.chain_digest().to_string()
            || left.snapshot.run_id != objective.record().snapshot.run_id.as_str()
            || left.snapshot.objective_digest
                != objective.record().snapshot.objective_digest.to_string()
            || source.observed_turn_digest().is_zero()
            || source.settled_revision() <= right.native_dispatch_revision
        {
            return Err("historical owner/publication/settlement mismatch".into());
        }
        let digest = Digest32::of_parts(&[
            b"hepta.native.observed-canonical-history.v1",
            objective.observation_digest().as_array(),
            handoff.digest().as_array(),
            source.digest().as_array(),
        ]);
        Ok(Self {
            objective,
            native_source_digest: source.digest(),
            digest,
        })
    }
}

pub(super) fn retained_objective_bytes(value: &AgentdObservedObjectiveInputV1) -> usize {
    value.record().objective_semantic_bytes.len()
        + value.record().objective_function_v1_bytes.len()
        + value
            .canonical_handoff()
            .map_or(0, |handoff| handoff.payload_bytes().len())
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Handoff {
    schema: String,
    owner: String,
    spawn_generation: u64,
    objective_observation_digest: String,
    publication_sequence: u64,
    publication_record_digest: String,
    publication_chain_digest: String,
    snapshot: AgentRunSnapshot,
    attachment: AgentContextAttachment,
    run_receipt: AgentRunReceipt,
    #[serde(rename = "dispatch_proposal_digest")]
    _dispatch_proposal_digest: String,
    admission_policy_binding_digest: Option<String>,
    policy_service_receipt_digest: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Source {
    schema: String,
    native_request: NativeRequest,
    native_dispatch_revision: u64,
    #[serde(rename = "native_dispatch")]
    _native_dispatch: NativeDispatch,
    intelligence_run_id: String,
    expected_run_revision: u64,
    context_digest: String,
    envelope_digest: String,
    dispatch_ack: AgentRunReceipt,
}

fn require_handoff_match(left: &Handoff, right: &Source) -> Result<()> {
    let prepared = &left.run_receipt;
    let ack = &right.dispatch_ack;
    if left.schema != "hepta.agentd.observed-canonical-handoff.v1"
        || right.schema != "hepta.native.intelligence-source.v1"
        || left.owner != right.native_request.principal_id
        || left.spawn_generation != right.native_request.worker_generation
        || left.spawn_generation == 0
        || left.snapshot.run_id != right.intelligence_run_id
        || left.attachment.run_id != right.intelligence_run_id
        || prepared.run_id != right.intelligence_run_id
        || ack.run_id != right.intelligence_run_id
        || prepared.phase != AgentRunPhase::ContextAttached
        || prepared.revision != right.expected_run_revision
        || prepared.revision == 0
        || ack.phase != AgentRunPhase::Dispatched
        || ack.revision <= prepared.revision
        || ack.idempotent
        || prepared.authority_epoch != ack.authority_epoch
        || prepared.generation != ack.generation
        || prepared.fence_digest != ack.fence_digest
        || prepared.deadline_ms != ack.deadline_ms
        || prepared.authority_epoch != left.snapshot.authority_epoch
        || prepared.generation != left.snapshot.generation
        || prepared.fence_digest != left.snapshot.fence_digest
        || prepared.deadline_ms != left.snapshot.deadline_ms
        || prepared.context_digest.as_deref() != Some(right.context_digest.as_str())
        || prepared.compilation_receipt_digest.as_deref() != Some(right.envelope_digest.as_str())
        || ack.context_digest != prepared.context_digest
        || ack.compilation_receipt_digest != prepared.compilation_receipt_digest
        || left.attachment.context_digest != right.context_digest
        || left.attachment.compilation_receipt_digest != right.envelope_digest
        || prepared.terminal_observed
        || ack.terminal_observed
        || prepared.cancel_reason.is_some()
        || ack.cancel_reason.is_some()
        || prepared.cancel_ack_deadline_ms.is_some()
        || ack.cancel_ack_deadline_ms.is_some()
        || left.admission_policy_binding_digest.is_some()
            != left.policy_service_receipt_digest.is_some()
    {
        return Err("canonical historical handoff/ACK mismatch".into());
    }
    Ok(())
}

#[cfg(test)]
#[path = "native_turn_history_tests.rs"]
mod tests;
