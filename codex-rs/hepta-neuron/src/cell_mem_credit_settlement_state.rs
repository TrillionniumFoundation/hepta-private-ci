use super::*;
use crate::cell_mem_credit_materials::BlobRef;

impl State {
    pub(crate) fn candidate_bytes(
        &self,
        encoder: &impl CellMemCreditCandidateEncoderV1,
    ) -> Result<(i128, Vec<u8>), CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let Record::Credit { outcome, .. } = &p.intent else {
            return Err(CellExecutionError::InvalidInput);
        };
        let used = &self.find_use(&outcome.use_id)?.value;
        let trace = self.checked_credit()?;
        if trace.state_after() != used.origin.advance.state_after() {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let parent = used.origin.parameters();
        let cumulative = self
            .parent_total(parent.identity())
            .checked_add(i128::from(trace.credits_q24()[0]))
            .ok_or(CellExecutionError::CapacityExceeded)?;
        // The actual worker codec preserves the parent and performs its two
        // declared RNE steps. It is also used for pure cold byte verification.
        let bytes = encoder.encode_candidate(parent, cumulative, self.profile.eta)?;
        if bytes.is_empty() || bytes.len() > crate::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok((cumulative, bytes))
    }
    pub(super) fn consume(
        &mut self,
        candidate: BlobRef,
        cumulative: i128,
        observed_at: u64,
        materials: &CellMemCreditMaterialsV1,
        encoder: &impl CellMemCreditCandidateEncoderV1,
    ) -> Result<(), CellExecutionError> {
        let (expected_total, expected_bytes) = self.candidate_bytes(encoder)?;
        if candidate.bytes as usize > crate::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let bytes = materials.get(candidate)?;
        if cumulative != expected_total || bytes != expected_bytes {
            return Err(CellExecutionError::OperationConflict);
        }
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let Record::Credit { outcome, window } = &p.intent else {
            return Err(CellExecutionError::InvalidInput);
        };
        let row = self.find_use(&outcome.use_id)?;
        if row.closed || observed_at < outcome.observed_at || observed_at < window.not_before {
            return Err(CellExecutionError::OperationConflict);
        }
        let completion = CellMemCreditCompletionV1::classify(*window, observed_at)?;
        // Late completion closes the exact key and records its actual numerical
        // result/cost, but keeps Expired status and grants no timely-use claim.
        let used = row.value.clone();
        let parent = used.origin.parameters().identity();
        let mut key = crate::cell_mem_credit_wire::Encoder::new(4096);
        key.put(b"hepta.cell.mem-credit.consumption.v1\0")?;
        key.scope(&self.profile.scope)?;
        key.id(&outcome.use_id)?;
        key.id(&outcome.loss_id)?;
        key.digest(parent)?;
        let consumption_key = Digest32::of_bytes(&key.finish());
        let mut accepted_keys = self
            .credits
            .iter()
            .filter(|c| {
                c.parameters().identity() == parent && c.captured_within_settlement_window()
            })
            .map(|c| c.consumption_key)
            .collect::<Vec<_>>();
        let mut expired_keys = self
            .credits
            .iter()
            .filter(|c| {
                c.parameters().identity() == parent && !c.captured_within_settlement_window()
            })
            .map(|c| c.consumption_key)
            .collect::<Vec<_>>();
        let mut consumed_keys = self
            .credits
            .iter()
            .filter(|c| c.parameters().identity() == parent)
            .map(|c| c.consumption_key)
            .collect::<Vec<_>>();
        if consumed_keys.len() >= MAX_HISTORY || consumed_keys.contains(&consumption_key) {
            return Err(CellExecutionError::OperationConflict);
        }
        consumed_keys.push(consumption_key);
        let accepted = completion == CellMemCreditCompletionV1::CapturedWithinWindow;
        if accepted {
            accepted_keys.push(consumption_key);
        } else {
            expired_keys.push(consumption_key);
        }
        let accepted_cumulative = if accepted {
            cumulative
        } else {
            self.parent_total(parent)
        };
        let abandoned_count = self.consumption_counts(parent).abandoned;
        let result = Arc::new(CellMemCreditCandidateV1 {
            use_material: used,
            outcome: outcome.clone(),
            trace: self.checked_credit()?,
            cumulative,
            accepted_cumulative,
            consumption_key,
            consumed_keys,
            accepted_keys,
            expired_keys,
            abandoned_count,
            candidate: Arc::new(bytes),
            settlement_window: *window,
            observed_at,
            completion,
        });
        self.observe(observed_at)?;
        let row = self
            .uses
            .iter_mut()
            .find(|u| u.value.use_id() == result.outcome.use_id())
            .ok_or(CellExecutionError::OperationConflict)?;
        row.closed = true;
        if accepted {
            match self
                .totals
                .iter_mut()
                .find(|(identity, _)| *identity == parent)
            {
                Some((_, value)) => *value = cumulative,
                None => self.totals.push((parent, cumulative)),
            }
        }
        self.credits.push(result);
        self.pending = None;
        Ok(())
    }
    pub(crate) fn consumption_counts(&self, parent: Digest32) -> CellMemCreditConsumptionCountsV1 {
        CellMemCreditConsumptionCountsV1 {
            accepted: self
                .credits
                .iter()
                .filter(|c| {
                    c.parameters().identity() == parent && c.captured_within_settlement_window()
                })
                .count(),
            expired: self
                .credits
                .iter()
                .filter(|c| {
                    c.parameters().identity() == parent && !c.captured_within_settlement_window()
                })
                .count(),
            abandoned: self
                .uses
                .iter()
                .filter(|u| {
                    u.value.origin.parameters().identity() == parent && u.abandoned.is_some()
                })
                .count(),
            open: self
                .uses
                .iter()
                .filter(|u| u.value.origin.parameters().identity() == parent && !u.closed)
                .count(),
        }
    }
}
