//! Private full-state codec and exact-model identity rebinding for witnessed
//! shadow cloning. These methods do not import caller-held state into an owner.
use super::*;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_u64;

impl ProgramCellConfigV1 {
    pub(crate) fn validate_exact_clone_target(
        &self,
        target: &Self,
    ) -> Result<(), CellExecutionError> {
        if self.model_digest != target.model_digest
            || self.normalization_digest != target.normalization_digest
            || self.numeric != target.numeric
            || self.generation.get().checked_add(1) != Some(target.generation.get())
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Ok(())
    }
}

impl ProgramCellCheckpointV1 {
    fn exact_clone_frontier(&self) -> Result<CellKernelFrontierV1, CellExecutionError> {
        if self.sequence == 0 || self.monotonic_micros == 0 {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(CellKernelFrontierV1 {
            scope: self.scope,
            objective: self.objective,
            body: self.body,
            sequence: self
                .sequence
                .checked_add(1)
                .ok_or(CellExecutionError::CapacityExceeded)?,
            monotonic_micros: self
                .monotonic_micros
                .checked_add(1)
                .ok_or(CellExecutionError::CapacityExceeded)?,
        })
    }

    pub(crate) fn encode_clone_source(&self, bytes: &mut Vec<u8>) {
        for digest in [
            self.config,
            self.scope,
            self.objective,
            self.body,
            self.predecessor,
            self.input,
        ] {
            put_digest(bytes, digest);
        }
        for value in [
            self.sequence,
            self.monotonic_micros,
            self.state.len() as u64,
        ] {
            put_u64(bytes, value);
        }
        bytes.extend_from_slice(&self.state);
        put_digest(bytes, self.digest);
    }

    pub(crate) fn decode_clone_source(
        read: &mut Reader<'_>,
        config: &ProgramCellConfigV1,
    ) -> Result<Self, CellExecutionError> {
        let config_digest = read.digest()?;
        let scope = read.digest()?;
        let objective = read.digest()?;
        let body = read.digest()?;
        let predecessor = read.digest()?;
        let input = read.digest()?;
        let sequence = read.u64()?;
        let monotonic_micros = read.u64()?;
        let count = read.count(/*bound*/ 32)?;
        if count != config.numeric.state_width {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let state = (0..count)
            .map(|_| read.byte())
            .collect::<Result<Vec<_>, _>>()?;
        let checkpoint = Self {
            config: config_digest,
            scope,
            objective,
            body,
            predecessor,
            input,
            sequence,
            monotonic_micros,
            state,
            digest: read.digest()?,
        };
        config.validate_frontier(&checkpoint.exact_clone_frontier()?, Some(&checkpoint))?;
        Ok(checkpoint)
    }

    pub(crate) fn rebind_exact_clone(
        &self,
        source: &ProgramCellConfigV1,
        target: &ProgramCellConfigV1,
        next: &CellKernelFrontierV1,
        genesis: Digest32,
    ) -> Result<Self, CellExecutionError> {
        source.validate_exact_clone_target(target)?;
        let source_next = self.exact_clone_frontier()?;
        source.validate_frontier(&source_next, Some(self))?;
        if genesis.is_zero()
            || next.scope == self.scope
            || next.body == self.body
            || next.objective != self.objective
            || next.sequence != source_next.sequence
            || next.monotonic_micros != source_next.monotonic_micros
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        // State, sequence and physical time are inherited, not executed again.
        let mut child = self.clone();
        child.config = target.digest();
        child.scope = next.scope;
        child.body = next.body;
        child.predecessor = self.digest;
        child.input = genesis;
        child.digest = child.calculate_digest();
        target.validate_frontier(next, Some(&child))?;
        Ok(child)
    }
}

#[cfg(test)]
#[path = "program_cell_clone_tests.rs"]
mod tests;
