use super::*;

/// Durable learning-ledger owner for the lifecycle journal.
///
/// This adapter is intentionally separate from [`CellSplitTaskFlowJournalOwnerV1`].
/// The learning ledger supplies the append-only, fsync and independently
/// witnessed lifecycle chain; a production deployment that also uses TaskFlow
/// must bind the two chains at the host boundary.  The deterministic
/// `taskflow_event_digest` field in the ledger record is therefore an owner
/// event binding, not evidence that a TaskFlow run was executed.  Callers must
/// keep the TaskFlow owner in the same transaction/fence protocol before
/// claiming the combined target-host qualification gate.
pub struct CellSplitLearningLedgerJournalOwnerV1 {
    pub(super) ledger: CellSplitLearningLedgerV1,
    pub(super) max_records: usize,
}

impl CellSplitLearningLedgerJournalOwnerV1 {
    pub fn create(
        file: std::fs::File,
        witness_file: std::fs::File,
        binding: Digest32,
        max_records: usize,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        Ok(Self {
            ledger: CellSplitLearningLedgerV1::create(file, witness_file, binding, max_records)
                .map_err(learning_ledger_error)?,
            max_records,
        })
    }

    pub fn recover(
        file: std::fs::File,
        witness_file: std::fs::File,
        binding: Digest32,
        max_records: usize,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        Ok(Self {
            ledger: CellSplitLearningLedgerV1::recover(file, witness_file, binding, max_records)
                .map_err(learning_ledger_error)?,
            max_records,
        })
    }

    #[must_use]
    pub fn ledger(&self) -> &CellSplitLearningLedgerV1 {
        &self.ledger
    }

    #[must_use]
    pub fn ledger_mut(&mut self) -> &mut CellSplitLearningLedgerV1 {
        &mut self.ledger
    }

    /// Append a lifecycle journal and retain the complete, bounded typed role
    /// qualification/evaluator payload in the same witnessed ledger frame as
    /// the final newly appended transition.  The payload is deliberately
    /// opaque to this owner: the role owner validates its schema, while this
    /// owner guarantees durability, idempotent retry and replay.  An empty
    /// payload is equivalent to [`CellSplitAutomationJournalOwnerV1::commit`].
    pub fn commit_with_role_qualification_payload(
        &mut self,
        journal: &CellSplitLifecycleJournalV1,
        payload: &[u8],
    ) -> Result<(), CellSplitAutomationErrorV1> {
        if payload.len() > 16 * 1024 {
            return Err(CellSplitAutomationErrorV1::Store(
                "role qualification payload exceeds bounded ledger capacity".to_string(),
            ));
        }
        let replayed =
            CellSplitLifecycleJournalV1::replay(journal.split_id.clone(), journal.events.clone())
                .map_err(CellSplitAutomationErrorV1::Lifecycle)?;
        if replayed != *journal {
            return Err(CellSplitAutomationErrorV1::Store(
                "journal replay does not match learning-ledger commit".to_string(),
            ));
        }
        let current = self.load(&journal.split_id)?;
        let current_len = current
            .as_ref()
            .map_or(/*default*/ 0, |value| value.events.len());
        if current_len > journal.events.len()
            || current
                .as_ref()
                .is_some_and(|value| value.events != journal.events[..value.events.len()])
        {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger append regressed or rewrote history".to_string(),
            ));
        }
        if current_len == journal.events.len() {
            let records = self.ledger.records().map_err(learning_ledger_error)?;
            let persisted = records
                .iter()
                .rev()
                .find(|record| record.split_id == journal.split_id)
                .map_or(&[][..], |record| {
                    record.role_qualification_payload.as_slice()
                });
            if persisted != payload {
                return Err(CellSplitAutomationErrorV1::Store(
                    "role qualification payload differs on idempotent retry".to_string(),
                ));
            }
            return Ok(());
        }
        for (offset, event) in journal.events[current_len..].iter().enumerate() {
            let sequence = event.sequence;
            let prefix_end = usize::try_from(sequence).map_err(|_| {
                CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle sequence exceeds addressable range".to_string(),
                )
            })?;
            if prefix_end >= journal.events.len() {
                return Err(CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle sequence is outside journal".to_string(),
                ));
            }
            let prefix = CellSplitLifecycleJournalV1::replay(
                journal.split_id.clone(),
                journal.events[..=prefix_end].to_vec(),
            )
            .map_err(CellSplitAutomationErrorV1::Lifecycle)?;
            let record = CellSplitLifecycleRecordV1 {
                record_id: lifecycle_record_id(&journal.split_id, sequence)?,
                split_id: journal.split_id.clone(),
                lifecycle_sequence: sequence,
                from_state: ledger_lifecycle_state_tag(event.from),
                to_state: ledger_lifecycle_state_tag(event.to),
                evidence_digest: event.evidence_digest,
                state_digest: event.state_digest,
                taskflow_event_digest: owner_event_digest(&journal.split_id, event),
                support_digest: lifecycle_support_digest(&prefix),
                role_qualification_payload: if offset + 1 == journal.events.len() - current_len {
                    payload.to_vec()
                } else {
                    Vec::new()
                },
            };
            let predecessor = self
                .ledger
                .anchor()
                .map_err(learning_ledger_error)?
                .chain_digest;
            self.ledger
                .append(predecessor, record)
                .map_err(learning_ledger_error)?;
        }
        let persisted = self.load(&journal.split_id)?.ok_or_else(|| {
            CellSplitAutomationErrorV1::Store(
                "learning-ledger journal disappeared after commit".to_string(),
            )
        })?;
        if persisted != *journal {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger replay differs after commit".to_string(),
            ));
        }
        Ok(())
    }

    /// Return the complete typed payloads retained alongside this split's
    /// lifecycle transitions.  Empty payloads are omitted.  The ledger itself
    /// does not decode them, preserving the external role/target-host evidence
    /// boundary.
    pub fn role_qualification_payloads(
        &self,
        split_id: &StableId,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        let records = self.ledger.records().map_err(learning_ledger_error)?;
        if records.iter().any(|record| &record.split_id != split_id) {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger contains another split".to_string(),
            ));
        }
        Ok(records
            .iter()
            .filter(|record| &record.split_id == split_id)
            .filter(|record| !record.role_qualification_payload.is_empty())
            .map(|record| record.role_qualification_payload.clone())
            .collect())
    }
}

impl CellSplitAutomationJournalOwnerV1 for CellSplitLearningLedgerJournalOwnerV1 {
    fn load(
        &self,
        split_id: &StableId,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        let records = self.ledger.records().map_err(learning_ledger_error)?;
        if records.is_empty() {
            return Ok(None);
        }
        if records.iter().any(|record| &record.split_id != split_id) {
            return Err(CellSplitAutomationErrorV1::Store(
                "learning-ledger contains another split".to_string(),
            ));
        }
        let mut events = Vec::with_capacity(records.len());
        for (index, record) in records.iter().enumerate() {
            let sequence = u64::try_from(index)
                .map_err(|_| CellSplitAutomationErrorV1::Store("sequence overflow".into()))?;
            if record.lifecycle_sequence != sequence
                || record.record_id != lifecycle_record_id(split_id, sequence)?
            {
                return Err(CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle sequence is not replayable".to_string(),
                ));
            }
            let from = ledger_lifecycle_state_from_tag(record.from_state)?;
            let to = ledger_lifecycle_state_from_tag(record.to_state)?;
            let event = CellSplitLifecycleEventV1 {
                sequence,
                from,
                to,
                evidence_digest: record.evidence_digest,
                state_digest: record.state_digest,
            };
            if record.taskflow_event_digest != owner_event_digest(split_id, &event)
                || record.support_digest
                    != lifecycle_support_digest(
                        &CellSplitLifecycleJournalV1::replay(
                            split_id.clone(),
                            events
                                .iter()
                                .cloned()
                                .chain(std::iter::once(event.clone()))
                                .collect(),
                        )
                        .map_err(CellSplitAutomationErrorV1::Lifecycle)?,
                    )
            {
                return Err(CellSplitAutomationErrorV1::Store(
                    "learning-ledger lifecycle evidence binding mismatch".to_string(),
                ));
            }
            events.push(event);
        }
        CellSplitLifecycleJournalV1::replay(split_id.clone(), events)
            .map(Some)
            .map_err(CellSplitAutomationErrorV1::Lifecycle)
    }

    fn commit(
        &mut self,
        journal: &CellSplitLifecycleJournalV1,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        self.commit_with_role_qualification_payload(journal, &[])
    }
}

pub(super) fn learning_ledger_error(error: DurableLedgerError) -> CellSplitAutomationErrorV1 {
    CellSplitAutomationErrorV1::Store(format!("learning-ledger: {error:?}"))
}

pub(super) fn lifecycle_record_id(
    split_id: &StableId,
    sequence: u64,
) -> Result<StableId, CellSplitAutomationErrorV1> {
    StableId::new(format!(
        "cell-split-lifecycle:{}:{sequence}",
        split_id.as_str()
    ))
    .map_err(|_| CellSplitAutomationErrorV1::Store("invalid lifecycle record id".to_string()))
}

pub(super) fn ledger_lifecycle_state_tag(state: CellSplitLifecycleStateV1) -> u8 {
    match state {
        CellSplitLifecycleStateV1::Proposed => 0,
        CellSplitLifecycleStateV1::EvaluationPending => 1,
        CellSplitLifecycleStateV1::EvaluationAccepted => 2,
        CellSplitLifecycleStateV1::CanaryRunning => 3,
        CellSplitLifecycleStateV1::Retained => 4,
        CellSplitLifecycleStateV1::Quarantined => 5,
        CellSplitLifecycleStateV1::Retired => 6,
        CellSplitLifecycleStateV1::RolledBack => 7,
    }
}

fn ledger_lifecycle_state_from_tag(
    tag: u8,
) -> Result<CellSplitLifecycleStateV1, CellSplitAutomationErrorV1> {
    match tag {
        0 => Ok(CellSplitLifecycleStateV1::Proposed),
        1 => Ok(CellSplitLifecycleStateV1::EvaluationPending),
        2 => Ok(CellSplitLifecycleStateV1::EvaluationAccepted),
        3 => Ok(CellSplitLifecycleStateV1::CanaryRunning),
        4 => Ok(CellSplitLifecycleStateV1::Retained),
        5 => Ok(CellSplitLifecycleStateV1::Quarantined),
        6 => Ok(CellSplitLifecycleStateV1::Retired),
        7 => Ok(CellSplitLifecycleStateV1::RolledBack),
        _ => Err(CellSplitAutomationErrorV1::Store(
            "learning-ledger lifecycle state tag".to_string(),
        )),
    }
}

pub(super) fn owner_event_digest(
    split_id: &StableId,
    event: &CellSplitLifecycleEventV1,
) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-split.learning-ledger-owner-event.v1".to_vec();
    push_id(&mut bytes, split_id);
    bytes.extend_from_slice(&event.sequence.to_be_bytes());
    bytes.extend_from_slice(event.state_digest.as_array());
    Digest32::of_bytes(&bytes)
}

pub(super) fn lifecycle_support_digest(journal: &CellSplitLifecycleJournalV1) -> Digest32 {
    let mut bytes = b"hepta.learning.cell-split.learning-ledger-support.v1".to_vec();
    bytes.extend_from_slice(&journal.canonical_bytes());
    Digest32::of_bytes(&bytes)
}
