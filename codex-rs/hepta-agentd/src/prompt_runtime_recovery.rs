//! Canonical recovery evidence held by the original Prompt runtime writer.
//! Its checkpoint precedes Memory preparation; the original dispatch commit
//! then joins the actual physical attempt. No checkpoint authorizes a resend.

use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use crate::PreparedAgentdIntelligenceRunV1;
use crate::RunPhase;
use crate::RunReceipt;
use crate::RunRecovery;
use crate::RunSnapshot;
use super::*;

pub(super) const CANONICAL_RUNTIME_SCHEMA: u32 = 2;
pub(super) const MAX_CANONICAL_CHECKPOINTS: usize = MAX_STAGED_TURNS + MAX_DISPATCH_RECORDS;

/// Only the retained original Prompt plan mints this private write input.
pub(super) struct CanonicalRecoveryDraft {
    publication: RunStartAppendReceipt,
    snapshot: StoredRunSnapshot,
    attached: RunReceipt,
}

impl CanonicalRecoveryDraft {
    pub(super) fn new(record: &RunStartRecordV1, publication: &RunStartAppendReceipt,
        prepared: &PreparedAgentdIntelligenceRunV1, attached: &RunReceipt,
    ) -> Result<Self, AgentdPromptRuntimeError> {
        let snapshot = StoredRunSnapshot::from(prepared.run_snapshot());
        let context = prepared.context_attachment();
        if prepared.original_context_binding().is_none()
            || publication.disposition != RunStartAppendDisposition::Appended
            || publication.sequence == 0 || publication.record_digest.is_zero()
            || publication.chain_digest.is_zero()
            || !snapshot_matches_publication(&snapshot.snapshot(), record)
            || attached.idempotent || attached.phase != RunPhase::ContextAttached
            || attached.revision == 0 || attached.run_id != snapshot.run_id
            || attached.authority_epoch != snapshot.authority_epoch
            || attached.generation != snapshot.generation || attached.fence_digest != snapshot.fence_digest
            || attached.deadline_ms != snapshot.deadline_ms
            || attached.context_digest.as_ref() != Some(&context.context_digest)
            || attached.compilation_receipt_digest.as_ref() != Some(&context.compilation_receipt_digest)
            || attached.terminal_observed || attached.cancel_reason.is_some()
            || attached.cancel_ack_deadline_ms.is_some()
        { return Err(AgentdPromptRuntimeError::SourceValidationFailed); }
        Ok(Self { publication: publication.clone(), snapshot, attached: attached.clone() })
    }

    pub(super) fn finish(self, key: &PromptRuntimeKey, attachment: &PromptRuntimeAttachmentV1)
        -> Result<CanonicalRunCheckpoint, AgentdPromptRuntimeError>
    {
        let checkpoint = CanonicalRunCheckpoint {
            thread_id: key.thread_id.clone(), turn_id: key.turn_id.clone(),
            publication_sequence: self.publication.sequence,
            publication_record_digest: *self.publication.record_digest.as_array(),
            publication_chain_digest: *self.publication.chain_digest.as_array(),
            run: self.snapshot, context_attached_revision: self.attached.revision,
            context_digest: self.attached.context_digest.ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?,
            compilation_receipt_digest: self.attached.compilation_receipt_digest
                .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?,
            prompt_compilation_id: attachment.compilation_id.to_string(),
            prompt_attachment_digest: *attachment.context_attachment_digest.as_array(),
            prompt_payload_digest: *attachment.context_payload_digest.as_array(),
            prompt_source_binding_digest: *attachment.source_binding_digest.as_array(),
            model: attachment.model.clone(), stage_deadline_ms: attachment.deadline_ms,
        };
        checkpoint.validate()?;
        Ok(checkpoint)
    }
}

/// Versioned private storage adds no Memory or user plaintext.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CanonicalRunCheckpoint {
    thread_id: String,
    turn_id: String,
    publication_sequence: u64,
    publication_record_digest: [u8; 32],
    publication_chain_digest: [u8; 32],
    run: StoredRunSnapshot,
    context_attached_revision: u64,
    context_digest: String,
    compilation_receipt_digest: String,
    prompt_compilation_id: String,
    prompt_attachment_digest: [u8; 32],
    prompt_payload_digest: [u8; 32],
    prompt_source_binding_digest: [u8; 32],
    model: String,
    stage_deadline_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredRunSnapshot {
    run_id: String,
    request_digest: String,
    objective_digest: String,
    body_digest: String,
    artifact_set_digest: String,
    authority_epoch: u64,
    generation: u64,
    fence_digest: String,
    deadline_ms: u64,
}

impl From<&crate::AgentRunSnapshot> for StoredRunSnapshot {
    fn from(value: &crate::AgentRunSnapshot) -> Self {
        Self { run_id: value.run_id.clone(), request_digest: value.request_digest.clone(),
            objective_digest: value.objective_digest.clone(), body_digest: value.body_digest.clone(),
            artifact_set_digest: value.artifact_set_digest.clone(), authority_epoch: value.authority_epoch,
            generation: value.generation, fence_digest: value.fence_digest.clone(), deadline_ms: value.deadline_ms }
    }
}

impl StoredRunSnapshot {
    fn snapshot(&self) -> RunSnapshot {
        RunSnapshot { run_id: self.run_id.clone(), request_digest: self.request_digest.clone(),
            objective_digest: self.objective_digest.clone(), body_digest: self.body_digest.clone(),
            artifact_set_digest: self.artifact_set_digest.clone(), authority_epoch: self.authority_epoch,
            generation: self.generation, fence_digest: self.fence_digest.clone(), deadline_ms: self.deadline_ms }
    }
}

impl CanonicalRunCheckpoint {
    pub(super) fn key(&self) -> PromptRuntimeKey {
        PromptRuntimeKey { thread_id: self.thread_id.clone(), turn_id: self.turn_id.clone() }
    }

    fn recovery(&self) -> RunRecovery {
        RunRecovery { snapshot: self.run.snapshot(), revision: self.context_attached_revision,
            context_digest: self.context_digest.clone(),
            compilation_receipt_digest: self.compilation_receipt_digest.clone(), cancel_reason: None }
    }

    pub(super) fn matches_original_binding(&self, record: &RunStartRecordV1,
        publication: &RunStartAppendReceipt, snapshot_digest: Digest32, context_digest: Digest32,
    ) -> bool {
        snapshot_matches_publication(&self.run.snapshot(), record)
            && self.publication_sequence == publication.sequence
            && self.publication_record_digest == *publication.record_digest.as_array()
            && self.publication_chain_digest == *publication.chain_digest.as_array()
            && self.run.artifact_set_digest == snapshot_digest.to_string()
            && self.context_digest == context_digest.to_string()
    }

    fn matches_attachment(&self, value: &PromptRuntimeAttachmentV1) -> bool {
        self.prompt_compilation_id == value.compilation_id.as_str()
            && self.prompt_attachment_digest == *value.context_attachment_digest.as_array()
            && self.prompt_payload_digest == *value.context_payload_digest.as_array()
            && self.prompt_source_binding_digest == *value.source_binding_digest.as_array()
            && self.model == value.model && self.stage_deadline_ms == value.deadline_ms
    }

    fn matches_dispatch(&self, value: &PromptRuntimeDispatchRecordV1) -> bool {
        self.key() == dispatch_key(value)
            && self.prompt_compilation_id == value.compilation_id.as_str()
            && self.prompt_attachment_digest == *value.context_attachment_digest.as_array()
            && self.prompt_payload_digest == *value.context_payload_digest.as_array()
            && self.prompt_source_binding_digest == *value.source_binding_digest.as_array()
            && value.dispatched_unix_ms < self.stage_deadline_ms
    }

    fn validate(&self) -> Result<(), AgentdPromptRuntimeError> {
        validate_thread_id(&self.thread_id)?;
        validate_turn_id(&self.turn_id)?;
        validate_model(&self.model)?;
        parse_id(self.prompt_compilation_id.clone())?;
        crate::lane_b_runtime::validate_recovery(&self.recovery())
            .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
        if self.publication_sequence == 0 || self.stage_deadline_ms == 0
            || self.stage_deadline_ms > self.run.deadline_ms
            || self.context_attached_revision == u64::MAX
            || [self.publication_record_digest, self.publication_chain_digest,
                self.prompt_attachment_digest, self.prompt_payload_digest,
                self.prompt_source_binding_digest].iter().any(|digest| *digest == [0; 32])
        { return Err(AgentdPromptRuntimeError::CorruptState); }
        Ok(())
    }
}

fn snapshot_matches_publication(snapshot: &RunSnapshot, record: &RunStartRecordV1) -> bool {
    record.disposition == RunStartObjectiveDispositionV1::Compiled
        && snapshot.run_id == record.snapshot.run_id.as_str()
        && snapshot.objective_digest == record.snapshot.objective_digest.to_string()
        && snapshot.authority_epoch == record.snapshot.authority_epoch
        && snapshot.generation == record.snapshot.generation
        && snapshot.fence_digest == record.snapshot.fence_digest.to_string()
        && snapshot.deadline_ms <= record.admission.deadline_unix_micros / 1_000
        && snapshot.deadline_ms <= record.authentication.expires_at_ms
}

/// Read from the original locked state. A dispatch's wire-semantic digest is
/// not relabeled as full encoded-body proof or an Objective success receipt.
pub(crate) struct CanonicalPromptRecovery {
    checkpoint: CanonicalRunCheckpoint,
    dispatches: Vec<PromptRuntimeDispatchRecordV1>,
}

impl CanonicalPromptRecovery {
    pub(crate) fn run_id(&self) -> Result<StableId, AgentdPromptRuntimeError> {
        parse_id(self.checkpoint.run.run_id.clone())
    }

    pub(crate) fn verified_checkpoint(&self, record: &RunStartRecordV1, publication: &RunStartAppendReceipt)
        -> Result<RunRecovery, AgentdPromptRuntimeError>
    {
        self.checkpoint.validate()?;
        if !snapshot_matches_publication(&self.checkpoint.run.snapshot(), record)
            || self.checkpoint.publication_sequence != publication.sequence
            || self.checkpoint.publication_record_digest != *publication.record_digest.as_array()
            || self.checkpoint.publication_chain_digest != *publication.chain_digest.as_array()
            || self.dispatches.is_empty()
            || self.dispatches.iter().any(|dispatch| !self.checkpoint.matches_dispatch(dispatch))
        { return Err(AgentdPromptRuntimeError::SourceValidationFailed); }
        Ok(self.checkpoint.recovery())
    }
}

impl AgentdPromptRuntimeOwner {
    /// Reads only canonical stages with a real durable attempt. Empty results
    /// are not evidence that a prior external send never happened.
    pub(crate) fn canonical_dispatched_runs(&self)
        -> Result<Vec<CanonicalPromptRecovery>, AgentdPromptRuntimeError>
    {
        self.ensure_available()?;
        let state = self.state.lock().map_err(|_| AgentdPromptRuntimeError::StatePoisoned)?;
        // A concurrent commit may have become indeterminate while this read
        // waited for the original writer. Reopening is still mandatory.
        self.ensure_available()?;
        validate_state(&state)?;
        Ok(state.canonical_runs.values().filter_map(|checkpoint| {
            let dispatches: Vec<_> = state.dispatch_order.iter()
                .filter_map(|attempt| state.dispatch_records.get(attempt))
                .filter(|dispatch| dispatch_key(dispatch) == checkpoint.key()).cloned().collect();
            (!dispatches.is_empty()).then(|| CanonicalPromptRecovery { checkpoint: checkpoint.clone(), dispatches })
        }).collect())
    }
}

pub(super) fn validate_canonical_state(state: &PromptRuntimeState) -> Result<(), AgentdPromptRuntimeError> {
    if state.canonical_runs.len() > MAX_CANONICAL_CHECKPOINTS
        || (!state.canonical_schema && !state.canonical_runs.is_empty())
    { return Err(AgentdPromptRuntimeError::CorruptState); }
    let mut runs = BTreeSet::new();
    for (key, checkpoint) in &state.canonical_runs {
        checkpoint.validate()?;
        if key != &checkpoint.key() || !runs.insert(checkpoint.run.run_id.clone()) {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        let mut linked = false;
        if let Some(attachment) = state.staged.get(key) {
            if !checkpoint.matches_attachment(attachment) {
                return Err(AgentdPromptRuntimeError::CorruptState);
            }
            linked = true;
        }
        for dispatch in state.dispatch_records.values().filter(|value| dispatch_key(value) == *key) {
            if !checkpoint.matches_dispatch(dispatch) {
                return Err(AgentdPromptRuntimeError::CorruptState);
            }
            linked = true;
        }
        if !linked { return Err(AgentdPromptRuntimeError::CorruptState); }
    }
    Ok(())
}

#[cfg(test)]
#[path = "prompt_runtime_recovery_tests.rs"]
mod tests;
