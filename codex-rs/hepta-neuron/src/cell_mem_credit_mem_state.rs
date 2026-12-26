use super::*;
use crate::CellMemActionV1;
use crate::CellMemPreparedV1;
use crate::CellMemStepInputV1;
use crate::cell_mem_credit_materials::BlobRef;
use crate::cell_mem_credit_wire::Decoder;
use crate::cell_mem_credit_wire::Encoder;

impl State {
    pub(crate) fn mem_input(&self) -> Result<CellMemStepInputV1, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if matches!(p.intent, Record::Write { .. }) {
            return Ok(p
                .origin
                .as_ref()
                .ok_or(CellExecutionError::InferenceNotAdmitted)?
                .input
                .clone());
        }
        let operation = self.operation()?;
        let action = if matches!(p.intent, Record::Read(_)) {
            CellMemActionV1::Hold
        } else {
            CellMemActionV1::Reset
        };
        Ok(CellMemStepInputV1 {
            operation_id: operation.id.clone(),
            snapshot: p.before.clone(),
            macro_sequence: operation.sequence,
            action,
        })
    }
    pub(crate) fn prepared_mem(&self) -> Result<CellMemPreparedV1, CellExecutionError> {
        Ok(CellMemPreparedV1 {
            definition: self.spec.definition.clone(),
            input: self.mem_input()?,
        })
    }
    pub(super) fn plan_mem<W: AnchorWitnessStore>(
        &mut self,
        inner: &CellOwnerJournalV1<W>,
    ) -> Result<(), CellExecutionError> {
        let prepared = self.prepared_mem()?;
        crate::cell_mem_native::plan(&prepared.definition, &prepared.input)?;
        let p = self
            .pending
            .as_mut()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let prior = if matches!(p.intent, Record::Write { .. }) {
            3
        } else {
            0
        };
        if p.mem_planned || p.calls.len() != prior || matches!(p.intent, Record::Credit { .. }) {
            return Err(CellExecutionError::OperationConflict);
        }
        let index = inner.mem_owner.index(&self.profile.scope)?;
        crate::cell_mem_codec::admission(index, &prepared)?;
        p.mem_planned = true;
        Ok(())
    }
    pub(crate) fn admission_anchor<W: AnchorWitnessStore>(
        &self,
        inner: &CellOwnerJournalV1<W>,
    ) -> Result<JournalAnchor, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if !p.mem_planned {
            return Err(CellExecutionError::InferenceNotAdmitted);
        }
        let index = inner.mem_owner.index(&self.profile.scope)?;
        let payload = crate::cell_mem_codec::admission(index, &self.prepared_mem()?)?;
        crate::cell_journal::next_anchor(&inner.header, p.before_anchor, &payload)
    }
    pub(crate) fn commit_anchor<W: AnchorWitnessStore>(
        &self,
        inner: &CellOwnerJournalV1<W>,
    ) -> Result<JournalAnchor, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let material = p
            .material
            .as_ref()
            .ok_or(CellExecutionError::InferencePending)?;
        let proposal = material.proposal(&inner.header, &inner.mem_specs)?;
        let index = inner.mem_owner.index(&self.profile.scope)?;
        let payload = crate::cell_mem_codec::commit(index, &proposal)?;
        crate::cell_journal::next_anchor(
            &inner.header,
            Some(self.admission_anchor(inner)?),
            &payload,
        )
    }
    pub(crate) fn envelope_bytes(
        &self,
        material: &CellMemResultMaterialV1,
    ) -> Result<Vec<u8>, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let mut e = Encoder::new(32 * 1024);
        e.put(b"HPTAMCE1")?;
        e.digest(p.semantic)?;
        e.digest(p.origin.as_ref().map_or(Digest32::ZERO, |o| o.identity))?;
        e.raw(material.as_bytes())?;
        Ok(e.finish())
    }
    pub(super) fn accept_envelope<W: AnchorWitnessStore>(
        &mut self,
        reference: BlobRef,
        materials: &CellMemCreditMaterialsV1,
        inner: &CellOwnerJournalV1<W>,
    ) -> Result<(), CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if !p.mem_planned || p.material.is_some() || reference.bytes > 32 * 1024 {
            return Err(CellExecutionError::OperationConflict);
        }
        let bytes = materials.get(reference)?;
        let mut d = Decoder::new(&bytes);
        if d.take(8)? != b"HPTAMCE1"
            || d.digest()? != p.semantic
            || d.digest()? != p.origin.as_ref().map_or(Digest32::ZERO, |o| o.identity)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let material =
            CellMemResultMaterialV1::decode(d.raw(crate::MAX_CELL_MEM_RESULT_BYTES_V1)?)?;
        d.finish()?;
        let proposal = material.proposal(&inner.header, &inner.mem_specs)?;
        if proposal.prepared.input != self.mem_input()?
            || proposal.prepared.definition != self.spec.definition
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let actual = p
            .calls
            .iter()
            .filter(|c| c.kind == NativeKind::Memory)
            .map(|c| match &c.returned {
                Some(RawReturn::Memory(r)) => Ok(r.clone()),
                _ => Err(CellExecutionError::InferencePending),
            })
            .collect::<Result<Vec<_>, _>>()?;
        if proposal.returns != actual {
            return Err(CellExecutionError::OperationConflict);
        }
        if materials.find_envelope(p.semantic)? != Some(reference) {
            return Err(CellExecutionError::AcknowledgedHistoryMissing);
        }
        self.pending
            .as_mut()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?
            .material = Some(Arc::new(material));
        Ok(())
    }

    pub(super) fn bind_mem<W: AnchorWitnessStore>(
        &mut self,
        observed_at: u64,
        inner: &CellOwnerJournalV1<W>,
    ) -> Result<(), CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let material = p
            .material
            .clone()
            .ok_or(CellExecutionError::InferencePending)?;
        let proposal = material.proposal(&inner.header, &inner.mem_specs)?;
        let receipt = inner
            .mem_owner
            .check_commit(&proposal)?
            .ok_or(CellExecutionError::InferencePending)?;
        if receipt.before != self.snapshot || receipt.before != p.before {
            return Err(CellExecutionError::CommitConflict);
        }
        let next_anchor = self.commit_anchor(inner)?;
        let completion = CellMemCreditCompletionV1::classify(self.window()?, observed_at)?;
        let intent = p.intent.clone();
        let origin = p.origin.clone();
        let mut completed = Completed {
            intent: intent.clone(),
            write: None,
            read: None,
            receipt: receipt.clone(),
        };
        match &intent {
            Record::Write { .. } => {
                let origin = origin.ok_or(CellExecutionError::JournalCorrupt)?;
                if self
                    .origins
                    .iter()
                    .any(|o| o.value.identity == origin.identity)
                {
                    return Err(CellExecutionError::OperationConflict);
                }
                if self.slots[0].is_none() {
                    self.slots[0] = Some(origin.identity);
                }
                self.slots[1] = Some(origin.identity);
                completed.write = Some(Arc::new(CellMemCreditWriteReceiptV1 {
                    origin: origin.clone(),
                    receipt: receipt.clone(),
                    material,
                    observed_at,
                    completion,
                }));
                self.origins.push(OriginRow {
                    value: origin,
                    released: false,
                });
            }
            Record::Read(request) => {
                let origin = origin.ok_or(CellExecutionError::JournalCorrupt)?;
                let actual = receipt.after.checkpoint.registers()?[request.slot];
                if !actual.present || actual.value_q24 != origin.value_q24() {
                    return Err(CellExecutionError::StateTransitionRejected);
                }
                let used = Arc::new(CellMemReadUseV1 {
                    request: request.clone(),
                    origin,
                    receipt: receipt.clone(),
                    material,
                    observed_at,
                    completion,
                });
                self.uses.push(UseRow {
                    value: used.clone(),
                    closed: false,
                    abandoned: None,
                });
                completed.read = Some(used);
            }
            Record::Reset(_) => self.slots = [None, None],
            _ => return Err(CellExecutionError::InvalidInput),
        }
        self.observe(observed_at)?;
        self.snapshot = receipt.after;
        self.anchor = Some(next_anchor);
        self.completed.push(completed);
        self.pending = None;
        self.check_slot_origins()
    }
    fn check_slot_origins(&self) -> Result<(), CellExecutionError> {
        for (index, value) in self.snapshot.checkpoint.registers()?.iter().enumerate() {
            match self.slots[index] {
                None if !value.present => {}
                Some(id) if value.present => {
                    let origin = self
                        .origins
                        .iter()
                        .find(|o| o.value.identity == id && !o.released)
                        .ok_or(CellExecutionError::JournalCorrupt)?;
                    if value.value_q24 != origin.value.value_q24() {
                        return Err(CellExecutionError::JournalCorrupt);
                    }
                }
                _ => return Err(CellExecutionError::JournalCorrupt),
            }
        }
        Ok(())
    }
    /// Complete global anchor plus exact pending/checkpoint, not only two values.
    pub(crate) fn check_inner<W: AnchorWitnessStore>(
        &self,
        inner: &CellOwnerJournalV1<W>,
    ) -> Result<(), CellExecutionError> {
        inner.require_healthy()?;
        if inner
            .witness
            .current()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            != inner.head
        {
            return Err(CellExecutionError::CommitUncertain);
        }
        let actual = inner.mem_snapshot(&self.profile.scope)?;
        let pending = inner.pending_mem(&self.profile.scope)?;
        let reservations = inner.pending_record_reservations();
        if inner.head == self.anchor
            && actual == self.snapshot
            && pending.is_none()
            && reservations == 0
            && self.pending.as_ref().is_none_or(|p| {
                p.material.is_none() && !p.calls.iter().any(|c| c.kind == NativeKind::Memory)
            })
        {
            return Ok(());
        }
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::CommitConflict)?;
        if !p.mem_planned {
            return Err(CellExecutionError::CommitConflict);
        }
        let input = self.mem_input()?;
        if inner.head == Some(self.admission_anchor(inner)?)
            && actual == input.snapshot
            && pending.as_ref() == Some(&input)
            && reservations == 1
        {
            return Ok(());
        }
        if let Some(material) = &p.material {
            let proposal = material.proposal(&inner.header, &inner.mem_specs)?;
            let receipt = inner
                .mem_owner
                .check_commit(&proposal)?
                .ok_or(CellExecutionError::InferencePending)?;
            if inner.head == Some(self.commit_anchor(inner)?)
                && actual == receipt.after
                && pending.is_none()
                && reservations == 0
            {
                return Ok(());
            }
        }
        Err(CellExecutionError::CommitConflict)
    }
}
