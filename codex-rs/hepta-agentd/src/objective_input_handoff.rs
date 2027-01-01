//! Read-only association between an actual canonical admission and its retained
//! ObjectiveStart publication. This is historical provenance, not use authority.
use super::*;
use crate::RunPhase;
use crate::intuition_policy_service::CanonicalIntuitionAdmissionV2;

/// Private construction requires the same ObjectiveRuntime submission's opaque
/// admission. The JSON is bounded metadata, not a transport or authority token.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdObservedCanonicalHandoffV1 {
    payload: Arc<[u8]>,
    digest: Digest32,
}

impl AgentdObservedCanonicalHandoffV1 {
    pub fn payload_bytes(&self) -> &[u8] {
        &self.payload
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl AgentdObjectiveInputOwnerV1 {
    // The upstream publication, run and policy guards have already been dropped.
    // No await, RPC, journal mutation or current authorization occurs under this lock.
    pub(in crate::objective_runtime) fn observe_canonical_handoff(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt,
        admission: &CanonicalIntuitionAdmissionV2,
    ) -> Result<(), AgentdError> {
        self.require_identity(identity)?;
        let Some((prepared, receipt)) = admission.ready() else {
            return Ok(());
        };
        let mut state = self.state.lock().map_err(|_| invalid("owner poisoned"))?;
        let Some(previous) = state.rows.get(&record.snapshot.run_id) else {
            // Capacity refusal or a host drain must not manufacture a new parent.
            return Ok(());
        };
        if previous.record.as_ref() != record
            || previous.publication_sequence != publication.sequence
            || previous.record_digest != publication.record_digest
            || previous.chain_digest != publication.chain_digest
        {
            return Err(invalid("canonical handoff publication"));
        }
        let snapshot = prepared.run_snapshot();
        let attachment = prepared.context_attachment();
        let attached_snapshot = crate::AgentRunSnapshot {
            run_id: attachment.run_id.clone(),
            request_digest: attachment.request_digest.clone(),
            objective_digest: attachment.objective_digest.clone(),
            body_digest: attachment.body_digest.clone(),
            artifact_set_digest: attachment.artifact_set_digest.clone(),
            authority_epoch: attachment.authority_epoch,
            generation: attachment.generation,
            fence_digest: attachment.fence_digest.clone(),
            deadline_ms: attachment.deadline_ms,
        };
        if snapshot != attached_snapshot
            || snapshot.run_id != record.snapshot.run_id.as_str()
            || snapshot.objective_digest != record.snapshot.objective_digest.to_string()
            || snapshot.authority_epoch != record.snapshot.authority_epoch
            || snapshot.generation != record.snapshot.generation
            || snapshot.fence_digest != record.snapshot.fence_digest.to_string()
            || snapshot.request_digest != prepared.envelope.trace_digest.to_string()
            || attachment.context_digest != prepared.envelope.context_receipt_digest.to_string()
            || attachment.compilation_receipt_digest
                != prepared.envelope.envelope_digest.to_string()
            || prepared.dispatch_proposal_digest.is_zero()
            || receipt.run_id != snapshot.run_id
            || receipt.revision == 0
            || receipt.phase != RunPhase::ContextAttached
            || receipt.authority_epoch != snapshot.authority_epoch
            || receipt.generation != snapshot.generation
            || receipt.fence_digest != snapshot.fence_digest
            || receipt.deadline_ms != snapshot.deadline_ms
            || receipt.context_digest.as_ref() != Some(&attachment.context_digest)
            || receipt.compilation_receipt_digest.as_ref()
                != Some(&attachment.compilation_receipt_digest)
            || receipt.terminal_observed
            || receipt.cancel_reason.is_some()
            || receipt.cancel_ack_deadline_ms.is_some()
        {
            return Err(invalid("canonical handoff identity"));
        }
        let payload = serde_json::to_vec(&serde_json::json!({
            "schema": "hepta.agentd.observed-canonical-handoff.v1",
            "owner": self.owner.as_str(),
            "spawn_generation": self.generation,
            "objective_observation_digest": previous.observation_digest.to_string(),
            "publication_sequence": previous.publication_sequence,
            "publication_record_digest": previous.record_digest.to_string(),
            "publication_chain_digest": previous.chain_digest.to_string(),
            "snapshot": snapshot,
            "attachment": attachment,
            "dispatch_proposal_digest": prepared.dispatch_proposal_digest.to_string(),
            "run_receipt": {
                "run_id": receipt.run_id, "revision": receipt.revision,
                "phase": "context_attached", "context_digest": receipt.context_digest,
                "compilation_receipt_digest": receipt.compilation_receipt_digest,
                "authority_epoch": receipt.authority_epoch, "generation": receipt.generation,
                "fence_digest": receipt.fence_digest, "deadline_ms": receipt.deadline_ms,
                "cancel_reason": receipt.cancel_reason,
                "cancel_ack_deadline_ms": receipt.cancel_ack_deadline_ms,
                "terminal_observed": receipt.terminal_observed, "idempotent": receipt.idempotent,
            },
            "admission_policy_binding_digest": admission.binding_digest().map(|d| d.to_string()),
            "policy_service_receipt_digest": admission.policy_receipt()
                .map(|r| r.service_receipt_digest.to_string()),
        }))?;
        if payload.len() > 8192 {
            state.capacity_refusals = state.capacity_refusals.saturating_add(1);
            return Ok(());
        }
        let value = AgentdObservedCanonicalHandoffV1 {
            digest: Digest32::of_parts(&[
                b"hepta.agentd.observed-canonical-handoff.v1",
                previous.observation_digest.as_array(),
                &payload,
            ]),
            payload: Arc::from(payload),
        };
        if let Some(original) = &previous.canonical_handoff {
            if original != &value {
                // Preserve the first exact observation, including its original
                // idempotent bit and policy receipt. Do not rewrite history on retry.
                return Err(invalid("changed canonical handoff replay"));
            }
            return Ok(());
        }
        state
            .rows
            .get_mut(&record.snapshot.run_id)
            .ok_or_else(|| invalid("retained row disappeared"))?
            .canonical_handoff = Some(value);
        Ok(())
    }
}

#[cfg(test)]
#[path = "objective_input_handoff_tests.rs"]
mod tests;
