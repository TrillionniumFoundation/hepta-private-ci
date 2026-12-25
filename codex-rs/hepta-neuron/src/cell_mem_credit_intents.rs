use super::*;

impl State {
    pub(super) fn begin_intent(
        &mut self,
        record: &Record,
        materials: &CellMemCreditMaterialsV1,
    ) -> Result<(), CellExecutionError> {
        if self.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if self.completed.len() >= MAX_HISTORY || self.credits.len() >= MAX_HISTORY {
            return Err(CellExecutionError::CapacityExceeded);
        }
        if let Some(id) = operation_id(record)
            && self
                .completed
                .iter()
                .any(|c| operation_id(&c.intent) == Some(id))
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let mut parameters = None;
        let mut origin = None;
        let (window, records, calls) = match record {
            Record::Write {
                operation,
                parameters: reference,
            } => {
                if self.origins.iter().filter(|r| !r.released).count() >= MAX_LIVE_ORIGINS {
                    return Err(CellExecutionError::CapacityExceeded);
                }
                let p =
                    crate::cell_mem_credit_wire::decode_parameters(&materials.get(*reference)?)?;
                let a = p.parameter_scope();
                let b = &self.profile.scope;
                if a.agent_id != b.agent_id
                    || a.run_id != b.run_id
                    || a.principal_digest != b.principal_digest
                {
                    return Err(CellExecutionError::ScopeMismatch);
                }
                self.check_mem_plan(operation, crate::CellMemActionV1::Write(p.bias_q24() / 4))?;
                parameters = Some(Arc::new(p));
                (operation.window, 21, 8)
            }
            Record::Read(request) => {
                if self.uses.len() >= MAX_HISTORY
                    || self
                        .uses
                        .iter()
                        .any(|u| u.value.use_id() == &request.use_id)
                {
                    return Err(CellExecutionError::OperationConflict);
                }
                let id = self.slots[request.slot].ok_or(CellExecutionError::InvalidInput)?;
                let row = self
                    .origins
                    .iter()
                    .find(|r| r.value.identity == id && !r.released)
                    .ok_or(CellExecutionError::JournalCorrupt)?;
                if self
                    .uses
                    .iter()
                    .filter(|u| !u.closed && u.value.origin.identity == id)
                    .count()
                    >= MAX_OPEN_USES
                {
                    return Err(CellExecutionError::CapacityExceeded);
                }
                let actual = self.snapshot.checkpoint.registers()?[request.slot];
                if !actual.present || actual.value_q24 != row.value.value_q24() {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                self.check_mem_plan(&request.operation, crate::CellMemActionV1::Hold)?;
                origin = Some(row.value.clone());
                (request.operation.window, 8, 2)
            }
            Record::Reset(operation) => {
                self.check_mem_plan(operation, crate::CellMemActionV1::Reset)?;
                (operation.window, 12, 4)
            }
            Record::Credit { outcome, window } => {
                let row = self.find_use(&outcome.use_id)?;
                let used = &row.value;
                if row.closed
                    || outcome.loss_id != used.request.loss_id
                    || outcome.source != used.request.outcome_source
                    || outcome.observed_at < used.observed_at
                {
                    return Err(CellExecutionError::OperationConflict);
                }
                if !used.captured_within_original_window() {
                    return Err(CellExecutionError::DeadlineExceeded);
                }
                parameters = Some(used.origin.parameters.clone());
                origin = Some(used.origin.clone());
                (*window, 4, 1)
            }
            _ => return Err(CellExecutionError::InvalidInput),
        };
        if window.epoch != self.profile.clock_epoch || window.deadline <= self.last_time {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let mut wire = b"hepta.cell.mem-credit.intent.v1\0".to_vec();
        wire.extend_from_slice(self.identity.as_array());
        wire.extend_from_slice(&record.encode()?);
        let mut predecessor = Encoder::new(128);
        predecessor.anchor(self.anchor)?;
        predecessor.u64(self.snapshot.revision)?;
        predecessor.u64(self.snapshot.writer_epoch)?;
        predecessor.digest(self.snapshot.checkpoint.digest())?;
        wire.extend_from_slice(&predecessor.finish());
        self.pending = Some(Pending {
            intent: record.clone(),
            semantic: Digest32::of_bytes(&wire),
            parameters,
            before: self.snapshot.clone(),
            before_anchor: self.anchor,
            calls: Vec::new(),
            origin,
            mem_planned: false,
            material: None,
            remaining_records: records - 1,
            remaining_calls: calls,
        });
        Ok(())
    }
    fn check_mem_plan(
        &self,
        operation: &CellMemCreditOperationV1,
        action: crate::CellMemActionV1,
    ) -> Result<(), CellExecutionError> {
        let input = crate::CellMemStepInputV1 {
            operation_id: operation.id.clone(),
            snapshot: self.snapshot.clone(),
            macro_sequence: operation.sequence,
            action,
        };
        crate::cell_mem_native::plan(&self.spec.definition, &input)?;
        Ok(())
    }
}
pub(crate) fn operation_id(record: &Record) -> Option<&StableId> {
    match record {
        Record::Write { operation, .. } | Record::Reset(operation) => Some(&operation.id),
        Record::Read(r) => Some(&r.operation.id),
        _ => None,
    }
}
