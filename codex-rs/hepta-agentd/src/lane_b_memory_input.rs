//! Provenance for a later Memory request, retained by the existing run owner.
//! Raw ContextAttachment and indeterminate recovery never mint this provenance.

use codex_hepta_types::Digest32;

use super::AgentRunCoordinator;
use super::AgentRunError;
use super::RunPhase;
use super::RunReceipt;
use super::RunSnapshot;
use super::receipt;
use super::require_live_deadline;
use super::require_revision;
use super::validate_identity;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct ApprovedMemoryInputV1 {
    pub(crate) incarnation: u64,
    pub(crate) publication_sequence: u64,
    pub(crate) record_digest: Digest32,
    pub(crate) chain_digest: Digest32,
    pub(crate) observation_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct CurrentRunMemoryInputV1 {
    pub(crate) snapshot: RunSnapshot,
    pub(crate) receipt: RunReceipt,
    pub(crate) approval: ApprovedMemoryInputV1,
}

impl AgentRunCoordinator {
    pub(crate) fn retain_prepared_memory_input(
        &mut self,
        prepared: &crate::PreparedAgentdIntelligenceRunV1,
        observed: &crate::AgentdObservedObjectiveInputV1,
    ) -> Result<(), AgentRunError> {
        // Both inputs are opaque owner results. In particular, use the private
        // prepared attachment, not the caller-mutable public envelope field.
        let attachment = prepared.context_attachment();
        let published = &observed.record().snapshot;
        if observed.owner().as_str() != self.composition.agent_id
            || observed.generation() != self.composition.agentd_generation
            || published.run_id.as_str() != attachment.run_id
            || published.objective_digest.to_string() != attachment.objective_digest
            || published.authority_epoch != attachment.authority_epoch
            || published.generation != attachment.generation
            || published.fence_digest.to_string() != attachment.fence_digest
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        let record = self
            .runs
            .get_mut(&attachment.run_id)
            .ok_or(AgentRunError::RunNotFound)?;
        if record.phase != RunPhase::ContextAttached
            || record.snapshot.request_digest != attachment.request_digest
            || record.snapshot.objective_digest != attachment.objective_digest
            || record.snapshot.body_digest != attachment.body_digest
            || record.snapshot.artifact_set_digest != attachment.artifact_set_digest
            || record.snapshot.authority_epoch != attachment.authority_epoch
            || record.snapshot.generation != attachment.generation
            || record.snapshot.fence_digest != attachment.fence_digest
            || record.snapshot.deadline_ms != attachment.deadline_ms
            || record.context_digest.as_deref() != Some(attachment.context_digest.as_str())
            || record.compilation_receipt_digest.as_deref()
                != Some(attachment.compilation_receipt_digest.as_str())
        {
            return Err(AgentRunError::MixedSnapshot);
        }
        if let Some(previous) = &record.approved_memory_input {
            if previous.publication_sequence == observed.publication_sequence()
                && previous.record_digest == observed.record_digest()
                && previous.chain_digest == observed.chain_digest()
                && previous.observation_digest == observed.observation_digest()
            {
                return Ok(());
            }
            return Err(AgentRunError::Conflict);
        }
        let next = self
            .next_memory_input_incarnation
            .checked_add(1)
            .ok_or(AgentRunError::ArithmeticOverflow)?;
        record.approved_memory_input = Some(ApprovedMemoryInputV1 {
            incarnation: self.next_memory_input_incarnation,
            publication_sequence: observed.publication_sequence(),
            record_digest: observed.record_digest(),
            chain_digest: observed.chain_digest(),
            observation_digest: observed.observation_digest(),
        });
        self.next_memory_input_incarnation = next;
        Ok(())
    }

    pub(crate) fn current_memory_input(
        &self,
        now_ms: u64,
        run_id: &str,
        expected_revision: u64,
    ) -> Result<CurrentRunMemoryInputV1, AgentRunError> {
        validate_identity(run_id, "run")?;
        let record = self.runs.get(run_id).ok_or(AgentRunError::RunNotFound)?;
        require_revision(record, expected_revision)?;
        require_live_deadline(record, now_ms)?;
        if !matches!(
            record.phase,
            RunPhase::ContextAttached | RunPhase::Dispatched
        ) {
            return Err(AgentRunError::InvalidTransition);
        }
        let approval = record
            .approved_memory_input
            .clone()
            .ok_or(AgentRunError::ContextRequired)?;
        Ok(CurrentRunMemoryInputV1 {
            snapshot: record.snapshot.clone(),
            receipt: receipt(record, /*idempotent*/ false),
            approval,
        })
    }
}
