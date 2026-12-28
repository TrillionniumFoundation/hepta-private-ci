use super::*;

/// A bounded read of an actual owned, witnessed ledger. This is not an
/// independently constructible completion certificate or an authorization.
pub(super) struct CellSplitRoleLedgerViewV1 {
    pub(super) binding: Digest32,
    pub(super) journal: CellSplitLifecycleJournalV1,
    pub(super) records: Vec<CellSplitLifecycleRecordV1>,
}

impl CellSplitRoleLedgerViewV1 {
    pub(super) fn read(
        owner: &CellSplitLearningLedgerJournalOwnerV1,
        split_id: &StableId,
    ) -> Result<Self, CellSplitAutomationErrorV1> {
        let anchor = owner.ledger.anchor().map_err(learning_ledger_error)?;
        if anchor.sequence > CELL_SPLIT_MAX_LIFECYCLE_EVENTS as u64
            || owner
                .ledger
                .witness_frontier()
                .map_err(learning_ledger_error)?
                .anchor
                != anchor
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger witness or capacity",
            ));
        }
        let records = owner.ledger.records().map_err(learning_ledger_error)?;
        let journal = match owner.load(split_id)? {
            Some(journal) => journal,
            None => CellSplitLifecycleJournalV1::replay(split_id.clone(), Vec::new())?,
        };
        validate_complete_cell_split_journal(&journal)?;
        if records.len() != journal.events.len()
            || records.len() as u64 != anchor.sequence
            || owner.ledger.anchor().map_err(learning_ledger_error)? != anchor
            || owner
                .ledger
                .witness_frontier()
                .map_err(learning_ledger_error)?
                .anchor
                != anchor
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger changed during read",
            ));
        }
        let mut payload_bytes = 0_usize;
        for record in &records {
            payload_bytes = payload_bytes
                .checked_add(record.role_qualification_payload.len())
                .ok_or(CellSplitAutomationErrorV1::Binding(
                    "role ledger payload capacity",
                ))?;
            if record.role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
                || payload_bytes > CELL_SPLIT_MAX_TASKFLOW_PAYLOAD_BYTES
            {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "role ledger payload capacity",
                ));
            }
        }
        Ok(Self {
            binding: owner.ledger.binding_digest(),
            journal,
            records,
        })
    }

    pub(super) fn record(
        &self,
        event: &CellSplitLifecycleEventV1,
    ) -> Result<&CellSplitLifecycleRecordV1, CellSplitAutomationErrorV1> {
        let index = usize::try_from(event.sequence)
            .map_err(|_| CellSplitAutomationErrorV1::Binding("role ledger sequence"))?;
        let record = self
            .records
            .get(index)
            .ok_or(CellSplitAutomationErrorV1::Binding(
                "role ledger record missing",
            ))?;
        if self.journal.events.get(index) != Some(event)
            || record.split_id != self.journal.split_id
            || record.record_id != lifecycle_record_id(&self.journal.split_id, event.sequence)?
            || record.lifecycle_sequence != event.sequence
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger exact event",
            ));
        }
        Ok(record)
    }

    pub(super) fn resolve(
        &self,
        event: &CellSplitLifecycleEventV1,
        reference: Digest32,
    ) -> Result<Vec<u8>, CellSplitAutomationErrorV1> {
        let record = self.record(event)?;
        if role_ledger_reference(self.binding, record)? != reference {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger reference differs",
            ));
        }
        // Full bytes from the witnessed record, not a digest substitute.
        // No decoder is provided by CellRoleQualificationReplayV1.
        Ok(record.role_qualification_payload.clone())
    }
}

pub(super) fn role_ledger_reference(
    binding: Digest32,
    record: &CellSplitLifecycleRecordV1,
) -> Result<Digest32, CellSplitAutomationErrorV1> {
    let payload = &record.role_qualification_payload;
    if binding.is_zero()
        || payload.is_empty()
        || payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
        || !payload.starts_with(
            crate::cell_role_qualification_replay::CELL_ROLE_QUALIFICATION_REPLAY_SCHEMA_V1
                .as_bytes(),
        )
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "role ledger payload schema or capacity",
        ));
    }
    let mut bytes = b"hepta.cell-split.taskflow-role-ledger-reference.v2".to_vec();
    bytes.extend_from_slice(binding.as_array());
    push_id(&mut bytes, &record.record_id);
    push_id(&mut bytes, &record.split_id);
    bytes.extend_from_slice(&record.lifecycle_sequence.to_be_bytes());
    bytes.push(record.from_state);
    bytes.push(record.to_state);
    bytes.extend_from_slice(record.evidence_digest.as_array());
    bytes.extend_from_slice(record.state_digest.as_array());
    bytes.extend_from_slice(record.taskflow_event_digest.as_array());
    bytes.extend_from_slice(record.support_digest.as_array());
    let payload_len = u32::try_from(payload.len())
        .map_err(|_| CellSplitAutomationErrorV1::Binding("role ledger payload length"))?;
    bytes.extend_from_slice(&payload_len.to_be_bytes());
    bytes.extend_from_slice(payload);
    Ok(Digest32::of_bytes(&bytes))
}

pub(super) fn encode_lifecycle_event_with_role_reference(
    event: &CellSplitLifecycleEventV1,
    reference: Digest32,
) -> Result<String, CellSplitAutomationErrorV1> {
    let token = format!(
        "csl2:{}:{}:{}:{}:{}:{}",
        event.sequence,
        lifecycle_state_tag(event.from),
        lifecycle_state_tag(event.to),
        event.evidence_digest,
        event.state_digest,
        reference,
    );
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow role reference capacity",
        ));
    }
    Ok(token)
}

pub(super) fn decode_lifecycle_event_with_role_ledger(
    token: &str,
    role_view: Option<&CellSplitRoleLedgerViewV1>,
) -> Result<(CellSplitLifecycleEventV1, Vec<u8>), CellSplitAutomationErrorV1> {
    if token.len() > CELL_SPLIT_TASKFLOW_TOKEN_BYTES {
        return Err(CellSplitAutomationErrorV1::Binding(
            "TaskFlow token capacity",
        ));
    }
    if let Some(fields) = token.strip_prefix("csl2:") {
        let view = role_view.ok_or(CellSplitAutomationErrorV1::Binding(
            "csl2 requires the actual witnessed role ledger",
        ))?;
        let (event_fields, reference) = fields
            .rsplit_once(':')
            .ok_or(CellSplitAutomationErrorV1::Binding("csl2 reference fields"))?;
        if event_fields.split(':').count() != 5 {
            return Err(CellSplitAutomationErrorV1::Binding("csl2 event fields"));
        }
        let reference = Digest32::from_str(reference)
            .map_err(|_| CellSplitAutomationErrorV1::Binding("csl2 reference digest"))?;
        let (event, inline) = decode_lifecycle_event_with_payload(&format!("csl1:{event_fields}"))?;
        if !inline.is_empty() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "csl2 unexpected inline payload",
            ));
        }
        let payload = view.resolve(&event, reference)?;
        return Ok((event, payload));
    }
    let (event, payload) = decode_lifecycle_event_with_payload(token)?;
    if let Some(view) = role_view {
        // A joint reader does not silently backfill or reinterpret legacy
        // records: any existing csl1 payload must match its actual ledger row.
        if view.record(&event)?.role_qualification_payload.as_slice() != payload.as_slice() {
            return Err(CellSplitAutomationErrorV1::Binding(
                "csl1 ledger payload differs",
            ));
        }
    }
    Ok((event, payload))
}

pub(super) fn prepare_role_ledger_append(
    owner: &CellSplitLearningLedgerJournalOwnerV1,
    journal: &CellSplitLifecycleJournalV1,
    payload: &[u8],
) -> Result<Vec<CellSplitLifecycleRecordV1>, CellSplitAutomationErrorV1> {
    validate_complete_cell_split_journal(journal)?;
    if journal.events.is_empty()
        || journal.events.len() > owner.max_records
        || payload.is_empty()
        || payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "complete role ledger append capacity",
        ));
    }
    let current = CellSplitRoleLedgerViewV1::read(owner, &journal.split_id)?;
    validate_cell_split_append(&current.journal, journal)?;
    let mut records = Vec::with_capacity(journal.events.len());
    for (index, event) in journal.events.iter().enumerate() {
        let prefix = CellSplitLifecycleJournalV1::replay(
            journal.split_id.clone(),
            journal.events[..=index].to_vec(),
        )?;
        let role_payload = if let Some(existing) = current.records.get(index) {
            if index + 1 == journal.events.len()
                && existing.role_qualification_payload.as_slice() != payload
            {
                return Err(CellSplitAutomationErrorV1::Binding(
                    "exact final ledger payload differs",
                ));
            }
            existing.role_qualification_payload.clone()
        } else if index + 1 == journal.events.len() {
            payload.to_vec()
        } else {
            Vec::new()
        };
        let record = CellSplitLifecycleRecordV1 {
            record_id: lifecycle_record_id(&journal.split_id, event.sequence)?,
            split_id: journal.split_id.clone(),
            lifecycle_sequence: event.sequence,
            from_state: ledger_lifecycle_state_tag(event.from),
            to_state: ledger_lifecycle_state_tag(event.to),
            evidence_digest: event.evidence_digest,
            state_digest: event.state_digest,
            taskflow_event_digest: owner_event_digest(&journal.split_id, event),
            support_digest: lifecycle_support_digest(&prefix),
            role_qualification_payload: role_payload,
        };
        // These original record limits and full journal replay make every
        // planned frame fit the existing 64 KiB frame ceiling before append.
        if record.record_id.as_str().len() > 4_096
            || record.split_id.as_str().len() > 4_096
            || record.evidence_digest.is_zero()
            || record.state_digest.is_zero()
            || record.taskflow_event_digest.is_zero()
            || record.support_digest.is_zero()
            || record.role_qualification_payload.len() > MAX_CELL_ROLE_QUALIFICATION_REPLAY_BYTES
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger record shape",
            ));
        }
        if current
            .records
            .get(index)
            .is_some_and(|existing| existing != &record)
        {
            return Err(CellSplitAutomationErrorV1::Binding(
                "role ledger prefix differs",
            ));
        }
        records.push(record);
    }
    Ok(records)
}

pub(super) fn commit_prepared_role_ledger_append(
    owner: &mut CellSplitLearningLedgerJournalOwnerV1,
    journal: &CellSplitLifecycleJournalV1,
    records: &[CellSplitLifecycleRecordV1],
) -> Result<(), CellSplitAutomationErrorV1> {
    let current = CellSplitRoleLedgerViewV1::read(owner, &journal.split_id)?;
    if current.records.len() > records.len()
        || current.records.as_slice() != &records[..current.records.len()]
    {
        return Err(CellSplitAutomationErrorV1::Binding(
            "role ledger changed before append",
        ));
    }
    for record in &records[current.records.len()..] {
        let predecessor = owner
            .ledger
            .anchor()
            .map_err(learning_ledger_error)?
            .chain_digest;
        owner
            .ledger
            .append(predecessor, record.clone())
            .map_err(learning_ledger_error)?;
    }
    let witnessed = CellSplitRoleLedgerViewV1::read(owner, &journal.split_id)?;
    if witnessed.journal != *journal || witnessed.records.as_slice() != records {
        return Err(CellSplitAutomationErrorV1::Binding(
            "role ledger witnessed append differs",
        ));
    }
    Ok(())
}

impl CellSplitTaskFlowJournalOwnerV1 {
    /// Full journal read with explicit resolution of every csl2 reference.
    /// Legacy load_async remains compatible with csl1 and rejects unresolved csl2.
    pub async fn load_async_with_role_ledger(
        &self,
        split_id: &StableId,
        ledger: &CellSplitLearningLedgerJournalOwnerV1,
    ) -> Result<Option<CellSplitLifecycleJournalV1>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot_with_role_ledger(split_id, Some(ledger))
            .await?
            .and_then(|snapshot| (!snapshot.journal.events.is_empty()).then_some(snapshot.journal)))
    }

    /// Return complete schema-labelled bytes from actual witnessed records.
    /// This is not a decode/validation API for business or host authority.
    pub async fn role_qualification_payloads_async_with_ledger(
        &self,
        split_id: &StableId,
        ledger: &CellSplitLearningLedgerJournalOwnerV1,
    ) -> Result<Vec<Vec<u8>>, CellSplitAutomationErrorV1> {
        Ok(self
            .snapshot_with_role_ledger(split_id, Some(ledger))
            .await?
            .map_or_else(Vec::new, |snapshot| snapshot.role_payloads))
    }

    /// Preflight all records, tokens, capacities and the observed TaskFlow
    /// prefix; persist and re-read the witnessed ledger; then publish references.
    /// The two stores are NOT atomic. Any later error may leave a witnessed
    /// ledger prefix ahead of TaskFlow. Reconcile the same exact bytes; never
    /// redispatch an effect or treat a reference alone as completion evidence.
    pub async fn commit_async_with_role_qualification_in_ledger(
        &self,
        ledger: &mut CellSplitLearningLedgerJournalOwnerV1,
        journal: &CellSplitLifecycleJournalV1,
        evidence: &CellRoleQualificationReplayV1,
        now_ms: u64,
    ) -> Result<(), CellSplitAutomationErrorV1> {
        let payload = evidence
            .encode_bounded()
            .map_err(CellSplitAutomationErrorV1::Binding)?;
        let records = prepare_role_ledger_append(ledger, journal, &payload)?;
        let binding = ledger.ledger.binding_digest();
        let mut tokens = Vec::with_capacity(records.len());
        for (event, record) in journal.events.iter().zip(&records) {
            let token = if record.role_qualification_payload.is_empty() {
                encode_lifecycle_event(event, /* payload */ None)?
            } else {
                encode_lifecycle_event_with_role_reference(
                    event,
                    role_ledger_reference(binding, record)?,
                )?
            };
            let _ = terminal_transition(event, &token)?;
            tokens.push(token);
        }
        let plan = self
            .preflight_taskflow_commit(journal, &payload, now_ms, tokens, Some(&*ledger))
            .await?;
        commit_prepared_role_ledger_append(ledger, journal, &records)?;
        self.publish_taskflow_commit(journal, &payload, now_ms, plan, Some(&*ledger))
            .await
    }
}
