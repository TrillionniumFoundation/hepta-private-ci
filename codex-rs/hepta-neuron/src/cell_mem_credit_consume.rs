use super::*;
use crate::CellVersionTracePortV1;

impl<W, CW, C, E> CellMemCreditOwnerV1<W, CW, C, E>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
{
    /// Exact duplicates retain their original window/status. Complete late
    /// results close the use, but this success path rejects ExpiredCapture.
    pub fn settle(
        &mut self,
        source: &mut impl CellMemCreditOutcomeSourceV1,
        window: CellMemCreditWindowV1,
        trace: &mut impl CellVersionTracePortV1,
    ) -> Result<Arc<CellMemCreditCandidateV1>, CellExecutionError> {
        self.require_current()?;
        if let Some(old) = self
            .state
            .credits
            .iter()
            .find(|c| c.outcome.use_id == source.outcome().use_id)
        {
            if &old.outcome != source.outcome() || old.settlement_window != window {
                return Err(CellExecutionError::OperationConflict);
            }
            return if old.captured_within_settlement_window() {
                Ok(old.clone())
            } else {
                Err(CellExecutionError::DeadlineExceeded)
            };
        }
        if self.state.pending.is_some() {
            return Err(CellExecutionError::InferencePending);
        }
        self.check_window(window)?;
        if trace.library_digest() != self.state.profile.libraries.trace {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.log.check_capacity(2048, 3)?;
        self.materials
            .reserve(crate::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1 as u64, 1)?;
        let outcome = source.outcome().clone();
        source.require_current()?;
        if source.outcome() != &outcome {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        let now = self.check_window(window)?;
        if now < outcome.observed_at {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        self.start(
            Record::Credit {
                outcome: outcome.clone(),
                window,
            },
            crate::CELL_MEM_CREDIT_HEAD_MAX_BYTES_V1 as u64,
            1,
        )?;
        source.require_current()?;
        if source.outcome() != &outcome {
            return Err(CellExecutionError::ModelBindingMismatch);
        }
        self.trace_call(trace)?;
        self.finish_credit_readback()?;
        self.check_window(window)?;
        let result = self
            .state
            .credits
            .iter()
            .find(|c| c.outcome.use_id == outcome.use_id)
            .ok_or(CellExecutionError::JournalCorrupt)?;
        if !result.captured_within_settlement_window() {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        Ok(result.clone())
    }
    pub(super) fn finish_credit_readback(&mut self) -> Result<(), CellExecutionError> {
        self.require_current()?;
        // Pure original-parent bytes from an already retained actual READ.
        let (cumulative, bytes) = self.state.candidate_bytes(&self.encoder)?;
        let candidate = self.materials.put(&bytes)?;
        let observed_at = self.sample_clock()?;
        self.record(Record::Consumed {
            candidate,
            cumulative,
            observed_at,
        })
    }
    /// Diagnostic access includes late completion with its original status.
    /// It grants no fresh use, adoption, CURRENT or external effect.
    pub fn historical_credit(
        &self,
        use_id: &codex_hepta_types::StableId,
    ) -> Result<Option<Arc<CellMemCreditCandidateV1>>, CellExecutionError> {
        self.require_current()?;
        Ok(self
            .state
            .credits
            .iter()
            .find(|c| c.outcome.use_id() == use_id)
            .cloned())
    }
    /// Original target and actual trace/credit for every consumed key, including
    /// expired entries excluded from the accepted cumulative value.
    pub fn consumed_credits(
        &self,
        parent: Digest32,
    ) -> Result<impl Iterator<Item = &CellMemCreditCandidateV1>, CellExecutionError> {
        self.require_current()?;
        Ok(self
            .state
            .credits
            .iter()
            .filter(move |c| c.parameters().identity() == parent)
            .map(Arc::as_ref))
    }
    pub fn consumption_counts(
        &self,
        parent: Digest32,
    ) -> Result<CellMemCreditConsumptionCountsV1, CellExecutionError> {
        self.require_current()?;
        Ok(self.state.consumption_counts(parent))
    }
}
