//! Durable lifecycle records in the existing single-writer effect journal.
//! Schema 1 remains readable. Schema 2 stores the complete owner and exact
//! terminal requests. Schema 3 adds pre-decision admission transitions in the
//! same file; no additional writer, lock, or authority is introduced.

use super::*;
use crate::RunPhase;
use crate::RunReceipt;
use crate::lane_b_runtime::RunRecord;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct TerminalRequest {
    run_id: String,
    expected_revision: u64,
    phase: RunPhase,
    terminal_observed: bool,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum OwnerEvent {
    Admission {
        record: RunRecord,
    },
    Preparation {
        expected_revision: u64,
        record: RunRecord,
    },
    Decision {
        receipt: CodexEffectReceipt,
        legacy: bool,
        record: RunRecord,
    },
    State {
        binding: CodexEffectBinding,
        expected_revision: u64,
        record: RunRecord,
    },
    Observation {
        binding: CodexEffectBinding,
        request: TerminalRequest,
        record: RunRecord,
    },
    Release {
        run_id: String,
        expected_revision: u64,
    },
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct OwnerFrame {
    schema: u32,
    agent_id: String,
    predecessor: String,
    event: OwnerEvent,
}

#[derive(Clone, Debug)]
pub(crate) struct SavedRevision {
    pub(crate) binding: CodexEffectBinding,
    pub(crate) expected_revision: u64,
    pub(crate) record: RunRecord,
    pub(crate) observation: Option<(RunPhase, bool)>,
}

impl CodexEffectJournal {
    pub(crate) fn restored_runs(&self) -> Result<BTreeMap<String, RunRecord>, AgentRunError> {
        self.validate_current()?;
        Ok(self.owners.clone())
    }

    pub(crate) fn maximum_incarnation(&self) -> u64 {
        self.maximum_incarnation
    }

    pub(crate) fn was_reopened(&self, run_id: &str) -> bool {
        self.reopened.contains(run_id)
    }

    pub(crate) fn commit(
        &mut self,
        receipt: &CodexEffectReceipt,
        legacy: bool,
        record: &RunRecord,
    ) -> Result<(), AgentRunError> {
        self.append_owner_event(
            OwnerEvent::Decision {
                receipt: receipt.clone(),
                legacy,
                record: record.clone(),
            },
            "owner",
        )
    }

    pub(crate) fn replay_terminal(
        &self,
        run_id: &str,
        expected_revision: u64,
        phase: RunPhase,
        terminal_observed: bool,
    ) -> Result<Option<RunReceipt>, AgentRunError> {
        self.validate_current()?;
        let Some(saved) = self.revisions.get(&(run_id.to_string(), expected_revision)) else {
            return Ok(None);
        };
        self.validate_saved_revision(saved)?;
        if saved.observation != Some((phase, terminal_observed)) {
            return Ok(None);
        }
        Ok(Some(saved.record.effect_receipt(/*idempotent*/ true)))
    }

    /// Read the actual winner at this original owner's exact CAS revision.
    /// A State winner is not acknowledgement of a terminal observation.
    pub(crate) fn revision_status(
        &self,
        binding: &CodexEffectBinding,
        expected_revision: u64,
    ) -> Result<Option<SavedRevision>, AgentRunError> {
        if expected_revision == 0 || expected_revision == u64::MAX {
            return Err(AgentRunError::InvalidIdentity("revision query"));
        }
        if self.effect_status(binding)?.is_none() {
            return Ok(None);
        }
        let Some(saved) = self
            .revisions
            .get(&(binding.run_id.clone(), expected_revision))
        else {
            return Ok(None);
        };
        self.validate_saved_revision(saved)?;
        if saved.binding != *binding {
            return Err(AgentRunError::Conflict);
        }
        Ok(Some(saved.clone()))
    }

    fn validate_saved_revision(&self, saved: &SavedRevision) -> Result<(), AgentRunError> {
        let invalid = || AgentRunError::EffectFrontierCorrupt;
        saved.record.validate_effect_record()?;
        let decision = self
            .records
            .get(&saved.binding.run_id)
            .ok_or_else(invalid)?;
        let original = self
            .decision_owners
            .get(&saved.binding.run_id)
            .ok_or_else(invalid)?;
        if decision.receipt.binding != saved.binding
            || decision.receipt.decision != CodexEffectDecision::Entered
            || !same_owner(original, &saved.record)
            || saved.record.snapshot.run_id != saved.binding.run_id
            || saved.record.snapshot.generation != saved.binding.generation
            || saved.record.context_digest.as_ref() != Some(&saved.binding.context_digest)
            || saved.record.compilation_receipt_digest.as_ref()
                != Some(&saved.binding.compilation_receipt_digest)
            || saved.expected_revision < decision.receipt.owner_revision
            || saved.expected_revision.checked_add(1) != Some(saved.record.revision)
        {
            return Err(invalid());
        }
        match saved.observation {
            Some((phase, observed))
                if valid_observation(phase, observed)
                    && saved.record.phase == phase
                    && saved
                        .record
                        .effect_receipt(/*idempotent*/ true)
                        .terminal_observed
                        == observed => {}
            None if matches!(
                saved.record.phase,
                RunPhase::Cancelling | RunPhase::Indeterminate
            ) && !saved
                .record
                .effect_receipt(/*idempotent*/ true)
                .terminal_observed => {}
            _ => return Err(invalid()),
        }
        Ok(())
    }

    pub(crate) fn commit_terminal(
        &mut self,
        run_id: &str,
        expected_revision: u64,
        phase: RunPhase,
        terminal_observed: bool,
        record: &RunRecord,
    ) -> Result<(), AgentRunError> {
        self.append_owner_event(
            OwnerEvent::Observation {
                binding: self
                    .records
                    .get(run_id)
                    .ok_or(AgentRunError::RunNotFound)?
                    .receipt
                    .binding
                    .clone(),
                request: TerminalRequest {
                    run_id: run_id.to_string(),
                    expected_revision,
                    phase,
                    terminal_observed,
                },
                record: record.clone(),
            },
            "terminal",
        )
    }

    pub(crate) fn commit_run_changes(
        &mut self,
        before: &BTreeMap<String, RunRecord>,
        after: &BTreeMap<String, RunRecord>,
    ) -> Result<(), AgentRunError> {
        self.validate_current()?;
        let outcome = (|| {
            for (run_id, prior) in before {
                let durable = self
                    .owners
                    .get(run_id)
                    .ok_or(AgentRunError::EffectFrontierCorrupt)?;
                if durable != prior {
                    return Err(AgentRunError::EffectFrontierCorrupt);
                }
                match after.get(run_id) {
                    Some(next) if next != prior && !self.records.contains_key(run_id) => self
                        .append_owner_event(
                            OwnerEvent::Preparation {
                                expected_revision: prior.revision,
                                record: next.clone(),
                            },
                            "preparation",
                        )?,
                    Some(next) if next != prior => self.append_owner_event(
                        OwnerEvent::State {
                            binding: self
                                .records
                                .get(run_id)
                                .ok_or(AgentRunError::EffectFrontierCorrupt)?
                                .receipt
                                .binding
                                .clone(),
                            expected_revision: prior.revision,
                            record: next.clone(),
                        },
                        "lifecycle",
                    )?,
                    None => self.append_owner_event(
                        OwnerEvent::Release {
                            run_id: run_id.clone(),
                            expected_revision: prior.revision,
                        },
                        "lifecycle",
                    )?,
                    Some(_) => {}
                }
            }
            for (run_id, record) in after {
                if !before.contains_key(run_id) {
                    self.append_owner_event(
                        OwnerEvent::Admission {
                            record: record.clone(),
                        },
                        "admission",
                    )?;
                }
            }
            Ok(())
        })();
        if outcome.is_err() {
            // A durable prefix may already exist. Never expose the old RAM
            // frontier after a later frame fails validation or append.
            self.failed = true;
        }
        outcome
    }

    pub(super) fn replay_owner_frame(&mut self, bytes: &[u8]) -> Result<(), AgentRunError> {
        let frame: OwnerFrame =
            serde_json::from_slice(bytes).map_err(|_| AgentRunError::EffectFrontierCorrupt)?;
        self.validate_owner_frame(&frame)?;
        self.install_owner_frame(frame);
        Ok(())
    }

    fn append_owner_event(
        &mut self,
        event: OwnerEvent,
        cut_prefix: &str,
    ) -> Result<(), AgentRunError> {
        self.validate_current()?;
        let schema = match &event {
            OwnerEvent::Admission { .. } | OwnerEvent::Preparation { .. } => 3,
            _ => 2,
        };
        let frame = OwnerFrame {
            schema,
            agent_id: self.agent_id.clone(),
            predecessor: self.predecessor.clone(),
            event,
        };
        self.validate_owner_frame(&frame)?;
        let mut bytes =
            serde_json::to_vec(&frame).map_err(|_| AgentRunError::EffectFrontierCorrupt)?;
        bytes.push(b'\n');
        if bytes.len() > MAX_FRAME || self.bytes + bytes.len() as u64 > MAX_BYTES {
            return Err(AgentRunError::CapacityExceeded);
        }
        // The same descriptor is fenced before any write. Neither RAM nor ACK
        // is published after an uncertain write, sync, or identity check.
        self.failed = true;
        #[cfg(test)]
        crash_cut(&format!("{cut_prefix}-before-write"));
        #[cfg(not(test))]
        let _ = cut_prefix;
        self.file.write(&bytes)?;
        #[cfg(test)]
        crash_cut(&format!("{cut_prefix}-after-write"));
        self.file.sync()?;
        #[cfg(test)]
        crash_cut(&format!("{cut_prefix}-after-fsync"));
        self.file.validate(Some(self.bytes + bytes.len() as u64))?;
        self.bytes += bytes.len() as u64;
        self.predecessor = Digest32::of_bytes(&bytes).to_string();
        self.install_owner_frame(frame);
        self.failed = false;
        Ok(())
    }

    fn validate_owner_frame(&self, frame: &OwnerFrame) -> Result<(), AgentRunError> {
        let invalid = || AgentRunError::EffectFrontierCorrupt;
        let schema = match &frame.event {
            OwnerEvent::Admission { .. } | OwnerEvent::Preparation { .. } => 3,
            _ => 2,
        };
        if frame.schema != schema
            || frame.agent_id != self.agent_id
            || frame.predecessor != self.predecessor
        {
            return Err(invalid());
        }
        match &frame.event {
            OwnerEvent::Admission { record } => {
                record.validate_admission_record()?;
                if record.phase != RunPhase::Admitted
                    || self.has_retained_run_identity(&record.snapshot.run_id)
                    || self.maximum_incarnation.checked_add(1) != Some(record.incarnation)
                    || self.incarnations.contains(&record.incarnation)
                {
                    return Err(invalid());
                }
                if self.retained_run_count() >= MAX_RECORDS {
                    return Err(AgentRunError::CapacityExceeded);
                }
            }
            OwnerEvent::Preparation {
                expected_revision,
                record,
            } => {
                record.validate_admission_record()?;
                let prior = self
                    .owners
                    .get(&record.snapshot.run_id)
                    .ok_or_else(invalid)?;
                if self.records.contains_key(&record.snapshot.run_id)
                    || prior.revision != *expected_revision
                    || prior.revision.checked_add(1) != Some(record.revision)
                    || prior.snapshot != record.snapshot
                    || prior.incarnation != record.incarnation
                    || prior.pre_effect_aborted
                    || self.released.contains_key(&record.snapshot.run_id)
                {
                    return Err(invalid());
                }
                match (prior.phase, record.phase) {
                    (RunPhase::Admitted, RunPhase::ContextAttached) => {}
                    (RunPhase::Admitted | RunPhase::ContextAttached, RunPhase::Cancelled)
                        if prior.context_digest == record.context_digest
                            && prior.compilation_receipt_digest
                                == record.compilation_receipt_digest => {}
                    _ => return Err(invalid()),
                }
            }
            OwnerEvent::Decision {
                receipt,
                legacy,
                record,
            } => {
                validate_frame(&Frame {
                    schema: 1,
                    agent_id: frame.agent_id.clone(),
                    predecessor: frame.predecessor.clone(),
                    receipt: receipt.clone(),
                    legacy: *legacy,
                })?;
                record.validate_effect_record()?;
                if self.records.contains_key(&receipt.binding.run_id)
                    || record.snapshot.run_id != receipt.binding.run_id
                    || record.snapshot.generation != receipt.binding.generation
                    || record.revision != receipt.owner_revision
                    || record.context_digest.as_ref() != Some(&receipt.binding.context_digest)
                    || record.compilation_receipt_digest.as_ref()
                        != Some(&receipt.binding.compilation_receipt_digest)
                {
                    return Err(invalid());
                }
                if let Some(prior) = self.owners.get(&receipt.binding.run_id) {
                    if prior.phase != RunPhase::ContextAttached
                        || prior.revision != receipt.binding.expected_revision
                        || prior.snapshot != record.snapshot
                        || prior.incarnation != record.incarnation
                        || prior.pre_effect_aborted
                        || prior.context_digest != record.context_digest
                        || prior.compilation_receipt_digest != record.compilation_receipt_digest
                        || !self.incarnations.contains(&record.incarnation)
                    {
                        return Err(invalid());
                    }
                } else if self.incarnations.contains(&record.incarnation)
                    || self.released.contains_key(&receipt.binding.run_id)
                {
                    return Err(invalid());
                }
                if !self.owners.contains_key(&receipt.binding.run_id)
                    && self.retained_run_count() >= MAX_RECORDS
                {
                    return Err(AgentRunError::CapacityExceeded);
                }
                // Admitted source and compiled intent are distinct. Retain
                // both digests rather than equating them.
                match receipt.decision {
                    CodexEffectDecision::Entered
                        if record.phase == RunPhase::Dispatched
                            && !record.pre_effect_aborted
                            && record.cancel_reason.is_none() => {}
                    CodexEffectDecision::AbortedBeforeEffect
                        if record.phase == RunPhase::Cancelled
                            && record.pre_effect_aborted
                            && record.cancel_reason == receipt.reason => {}
                    _ => return Err(invalid()),
                }
            }
            OwnerEvent::State {
                binding,
                expected_revision,
                record,
            } => {
                record.validate_effect_record()?;
                let prior = self
                    .owners
                    .get(&record.snapshot.run_id)
                    .ok_or_else(invalid)?;
                if self
                    .records
                    .get(&record.snapshot.run_id)
                    .is_none_or(|decision| decision.receipt.binding != *binding)
                    || self
                        .revisions
                        .contains_key(&(record.snapshot.run_id.clone(), *expected_revision))
                    || prior.revision != *expected_revision
                    || prior.revision.checked_add(1) != Some(record.revision)
                    || !same_owner(prior, record)
                    || prior.pre_effect_aborted
                    || (prior.cancel_reason.is_some()
                        && prior.cancel_reason != record.cancel_reason)
                {
                    return Err(invalid());
                }
                match (prior.phase, record.phase) {
                    (RunPhase::Dispatched, RunPhase::Cancelling)
                    | (RunPhase::Dispatched | RunPhase::Cancelling, RunPhase::Indeterminate) => {}
                    _ => return Err(invalid()),
                }
            }
            OwnerEvent::Observation {
                binding,
                request,
                record,
            } => {
                record.validate_effect_record()?;
                let prior = self.owners.get(&request.run_id).ok_or_else(invalid)?;
                if self
                    .records
                    .get(&request.run_id)
                    .is_none_or(|decision| decision.receipt.binding != *binding)
                    || request.run_id != record.snapshot.run_id
                    || prior.revision != request.expected_revision
                    || prior.revision.checked_add(1) != Some(record.revision)
                    || !same_owner(prior, record)
                    || record.pre_effect_aborted
                    || record.phase != request.phase
                    || record.cancel_ack_deadline_ms.is_some()
                    || record.cancel_reason != prior.cancel_reason
                    || !valid_observation(request.phase, request.terminal_observed)
                    || !matches!(
                        prior.phase,
                        RunPhase::Dispatched | RunPhase::Cancelling | RunPhase::Indeterminate
                    )
                    || self
                        .revisions
                        .contains_key(&(request.run_id.clone(), request.expected_revision))
                {
                    return Err(invalid());
                }
            }
            OwnerEvent::Release {
                run_id,
                expected_revision,
            } => {
                let prior = self.owners.get(run_id).ok_or_else(invalid)?;
                if prior.revision != *expected_revision
                    || !matches!(
                        prior.phase,
                        RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed
                    )
                {
                    return Err(invalid());
                }
            }
        }
        Ok(())
    }

    fn install_owner_frame(&mut self, frame: OwnerFrame) {
        match frame.event {
            OwnerEvent::Admission { record } => {
                self.maximum_incarnation = self.maximum_incarnation.max(record.incarnation);
                self.incarnations.insert(record.incarnation);
                self.owners.insert(record.snapshot.run_id.clone(), record);
            }
            OwnerEvent::Preparation { record, .. } => {
                self.owners.insert(record.snapshot.run_id.clone(), record);
            }
            OwnerEvent::Decision {
                receipt,
                legacy,
                record,
            } => {
                let run_id = receipt.binding.run_id.clone();
                self.maximum_incarnation = self.maximum_incarnation.max(record.incarnation);
                self.incarnations.insert(record.incarnation);
                self.decision_owners.insert(run_id.clone(), record.clone());
                self.owners.insert(run_id.clone(), record);
                self.records.insert(
                    run_id,
                    Frame {
                        schema: 1,
                        agent_id: frame.agent_id,
                        predecessor: frame.predecessor,
                        receipt,
                        legacy,
                    },
                );
            }
            OwnerEvent::State {
                binding,
                expected_revision,
                record,
            } => {
                self.revisions.insert(
                    (record.snapshot.run_id.clone(), expected_revision),
                    SavedRevision {
                        binding,
                        expected_revision,
                        record: record.clone(),
                        observation: None,
                    },
                );
                self.owners.insert(record.snapshot.run_id.clone(), record);
            }
            OwnerEvent::Observation {
                binding,
                request,
                record,
            } => {
                self.revisions.insert(
                    (request.run_id.clone(), request.expected_revision),
                    SavedRevision {
                        binding,
                        expected_revision: request.expected_revision,
                        record: record.clone(),
                        observation: Some((request.phase, request.terminal_observed)),
                    },
                );
                self.owners.insert(request.run_id, record);
            }
            OwnerEvent::Release { run_id, .. } => {
                if let Some(record) = self.owners.remove(&run_id) {
                    self.released.insert(run_id, record);
                }
            }
        }
    }
}

fn valid_observation(phase: RunPhase, terminal_observed: bool) -> bool {
    if terminal_observed {
        matches!(
            phase,
            RunPhase::Cancelled | RunPhase::Succeeded | RunPhase::Failed
        )
    } else {
        phase == RunPhase::Indeterminate
    }
}

fn same_owner(before: &RunRecord, after: &RunRecord) -> bool {
    before.snapshot == after.snapshot
        && before.incarnation == after.incarnation
        && before.pre_effect_aborted == after.pre_effect_aborted
        && before.context_digest == after.context_digest
        && before.compilation_receipt_digest == after.compilation_receipt_digest
}
