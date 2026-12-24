//! Owner-selected prefix construction: no new journal tags or native calls.
use super::*;
use crate::CellMemCreditAcceptedPrefixV1;
use crate::cell_mem_credit_parameters::CREDIT_Q24;
use codex_hepta_types::StableId;

impl<W, CW, C, E> CellMemCreditOwnerV1<W, CW, C, E>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
{
    /// Current witness observation of one historical accepted prefix.
    /// Open/abandoned/expired/later rows do not silently become members.
    pub fn capture_accepted_prefix(
        &self,
        candidate_use_id: &StableId,
    ) -> Result<CellMemCreditAcceptedPrefixV1, CellExecutionError> {
        self.require_current()?;
        if self.state.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        let credit_anchor = self.log.current_anchor()?;
        let mem_anchor = self.state.anchor;
        let index = self
            .state
            .credits
            .iter()
            .position(|row| row.outcome().use_id() == candidate_use_id)
            .ok_or(CellExecutionError::OperationConflict)?;
        let candidate = self.state.credits[index].clone();
        if !candidate.captured_within_settlement_window() {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let parent = candidate.parameters();
        let keys = candidate.accepted_keys();
        // 256 is a conservative representation limit. The unchanged completed
        // history guard permits at most 254 accepted uses after one actual Write.
        if keys.is_empty() || keys.len() > state::MAX_HISTORY {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let rows = self.state.credits[..=index]
            .iter()
            .filter(|row| {
                row.parameters().identity() == parent.identity()
                    && row.captured_within_settlement_window()
            })
            .cloned()
            .collect::<Vec<_>>();
        if rows.len() != keys.len()
            || keys.last() != Some(&candidate.consumption_key())
            || rows
                .iter()
                .zip(keys)
                .any(|(row, key)| row.consumption_key() != *key)
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let mut sum = 0_i128;
        let mut squares = 0_i128;
        let mut credit = 0_i128;
        let mut descriptor = Encoder::new(36 * 1024);
        descriptor.put(b"hepta.cell.mem-credit.accepted-consumption-prefix.v1\0")?;
        descriptor.digest(self.state.identity)?;
        descriptor.scope(&self.state.profile.scope)?;
        descriptor.u64(u64::from(self.state.profile.eta))?;
        descriptor.digest(parent.identity())?;
        descriptor.digest(parent.head_content_digest())?;
        descriptor.digest(Digest32::of_bytes(candidate.candidate_head_bytes()))?;
        descriptor.digest(candidate.consumption_key())?;
        descriptor.u64(rows.len() as u64)?;
        for (i, row) in rows.iter().enumerate() {
            let used = row.use_material();
            let outcome = row.outcome();
            let y = i128::from(outcome.target_q24());
            let c = i128::from(row.credit_q24());
            let bound = i128::from(CREDIT_Q24 / 4);
            if row.parameters() != parent
                || !used.captured_within_original_window()
                || outcome.use_id() != used.use_id()
                || outcome.loss_id() != used.request().loss_id()
                || outcome.source_digest() != used.request().outcome_source()
                || outcome.observed_at_micros() < used.observed_at_micros()
                || used.value_q24() != parent.bias_q24() / 4
                || !(-bound..=bound).contains(&y)
                || !(-bound..=bound).contains(&c)
                || row.trace_receipt().credits_q24()[1..]
                    .iter()
                    .any(|value| *value != 0)
                || keys[..i].contains(&keys[i])
                || rows[..i]
                    .iter()
                    .any(|prior| prior.outcome().use_id() == outcome.use_id())
            {
                return Err(CellExecutionError::ModelBindingMismatch);
            }
            sum = sum
                .checked_add(y)
                .ok_or(CellExecutionError::CapacityExceeded)?;
            squares = y
                .checked_mul(y)
                .and_then(|value| squares.checked_add(value))
                .ok_or(CellExecutionError::CapacityExceeded)?;
            credit = credit
                .checked_add(c)
                .ok_or(CellExecutionError::CapacityExceeded)?;
            descriptor.digest(keys[i])?;
            descriptor.digest(row_identity(row)?)?;
        }
        if credit != candidate.cumulative_credit_q24()
            || credit != candidate.accepted_cumulative_credit_q24()
        {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        descriptor.i128(sum)?;
        descriptor.i128(squares)?;
        descriptor.i128(credit)?;
        let canonical = descriptor.finish();
        let result = CellMemCreditAcceptedPrefixV1 {
            owner_identity: self.state.identity,
            scope: self.state.profile.scope.clone(),
            identity: Digest32::of_bytes(&canonical),
            canonical,
            candidate: candidate.clone(),
            rows,
            eta_q24: self.state.profile.eta,
            target_sum_q24: sum,
            target_square_sum_q48: squares,
            cumulative_credit_q24: credit,
            observed_credit_anchor: credit_anchor,
            observed_mem_anchor: mem_anchor,
            counts_at_observation: self.state.consumption_counts(parent.identity()),
        };
        self.require_accepted_prefix_current(&result)?;
        Ok(result)
    }

    /// Point-in-time validation, not a durable permission for later effects.
    /// Historical parameter bytes are not reloaded from a newer CURRENT here.
    pub fn require_accepted_prefix_current(
        &self,
        prefix: &CellMemCreditAcceptedPrefixV1,
    ) -> Result<(), CellExecutionError> {
        self.require_current()?;
        if self.state.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        if prefix.owner_identity != self.state.identity
            || prefix.scope != self.state.profile.scope
            || prefix.observed_mem_anchor != self.state.anchor
            || prefix.observed_credit_anchor != self.log.current_anchor()?
            || !self
                .state
                .credits
                .iter()
                .any(|row| row.as_ref() == prefix.candidate())
        {
            return Err(CellExecutionError::CommitConflict);
        }
        Ok(())
    }
}

fn row_identity(row: &CellMemCreditCandidateV1) -> Result<Digest32, CellExecutionError> {
    let used = row.use_material();
    let trace = row.trace_receipt();
    let returned = trace.native_return();
    let mut wire = Encoder::new(4096);
    wire.put(b"hepta.cell.mem-credit.accepted-loss-row.v1\0")?;
    wire.digest(used.origin().identity())?;
    wire.raw(&Record::Read(used.request().clone()).encode()?)?;
    wire.raw(
        &Record::Credit {
            outcome: row.outcome().clone(),
            window: row.settlement_window(),
        }
        .encode()?,
    )?;
    wire.u64(used.observed_at_micros())?;
    wire.u64(row.observed_at_micros())?;
    wire.put(&used.value_q24().to_be_bytes())?;
    wire.digest(Digest32::of_bytes(used.material().as_bytes()))?;
    wire.digest(trace.request().library_digest())?;
    wire.digest(Digest32::of_bytes(trace.request().input()))?;
    wire.u64(u64::from(returned.status))?;
    for bytes in [
        &returned.input_before,
        &returned.input_after,
        &returned.output_before,
        &returned.output_after,
        &returned.workspace_before,
        &returned.workspace_after,
    ] {
        wire.digest(Digest32::of_bytes(bytes))?;
    }
    Ok(Digest32::of_bytes(&wire.finish()))
}
