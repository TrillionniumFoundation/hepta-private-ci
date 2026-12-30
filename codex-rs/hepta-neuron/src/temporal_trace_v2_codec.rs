//! Private full-precision source codec and exact split constructor.

use super::*;
use crate::CellJournalPartitionV1;
use crate::CellTemporalSplitKernelV1;
use crate::cell_journal_codec::Reader;
use crate::cell_journal_codec::put_digest;
use crate::cell_journal_codec::put_u64;

impl TemporalTraceCheckpointV2 {
    pub(crate) fn encode_split_source(&self, bytes: &mut Vec<u8>) {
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
        for number in [
            self.sequence,
            self.monotonic_micros,
            self.trace_q61.len() as u64,
        ] {
            put_u64(bytes, number);
        }
        for value in &self.trace_q61 {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        put_digest(bytes, self.digest);
    }

    pub(crate) fn decode_split_source<K: CellTemporalSplitKernelV1>(
        read: &mut Reader<'_>,
        source: &CellJournalPartitionV1<K>,
    ) -> Result<Self, CellExecutionError> {
        let mut checkpoint = Self {
            config: read.digest()?,
            scope: read.digest()?,
            objective: read.digest()?,
            body: read.digest()?,
            predecessor: read.digest()?,
            input: read.digest()?,
            sequence: read.u64()?,
            monotonic_micros: read.u64()?,
            trace_q61: Vec::new(),
            digest: Digest32::ZERO,
        };
        let width = read.count(/*bound*/ 256)?;
        if width != source.definition.native.temporal_split_config().width {
            return Err(CellExecutionError::JournalCorrupt);
        }
        checkpoint.trace_q61 = (0..width)
            .map(|_| Ok(i128::from_be_bytes(read.take()?)))
            .collect::<Result<_, CellExecutionError>>()?;
        checkpoint.digest = read.digest()?;
        checkpoint.check_split_source(source)?;
        Ok(checkpoint)
    }

    pub(crate) fn check_split_source<K: CellTemporalSplitKernelV1>(
        &self,
        source: &CellJournalPartitionV1<K>,
    ) -> Result<(), CellExecutionError> {
        if self.sequence == 0
            || self.monotonic_micros == 0
            || self.input.is_zero()
            || (self.sequence > 1 && self.predecessor.is_zero())
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        // A future tick also needs a representable, strictly later deadline.
        self.monotonic_micros
            .checked_add(2)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        let sequence = self
            .sequence
            .checked_add(1)
            .ok_or(CellExecutionError::CapacityExceeded)?;
        source.definition.native.validate_frontier(
            &CellKernelFrontierV1 {
                scope: source.scope.digest(),
                objective: self.objective,
                body: source.definition.bundle_digest,
                sequence,
                monotonic_micros: self.monotonic_micros + 1,
            },
            Some(self),
        )
    }

    pub(crate) fn split_exact<K: CellTemporalSplitKernelV1>(
        &self,
        child: &CellJournalPartitionV1<K>,
        indices: &[usize],
        migration_binding: Digest32,
    ) -> Result<Self, CellExecutionError> {
        let native = child.definition.native.temporal_split_config();
        if indices.len() != native.width || migration_binding.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        let config = native.digest()?;
        let bytes = (7 * 32 + 3 * 8 + indices.len() * 16) as u64;
        if bytes > child.definition.runtime.resource_envelope.checkpoint_bytes
            || bytes > child.definition.max_resident_bytes
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut trace_q61 = Vec::with_capacity(indices.len());
        for &index in indices {
            trace_q61.push(
                *self
                    .trace_q61
                    .get(index)
                    .ok_or(CellExecutionError::InvalidInput)?,
            );
        }
        let mut checkpoint = Self {
            config,
            scope: child.scope.digest(),
            objective: self.objective,
            body: child.definition.bundle_digest,
            predecessor: self.digest,
            input: migration_binding,
            sequence: self.sequence,
            monotonic_micros: self.monotonic_micros,
            trace_q61,
            digest: Digest32::ZERO,
        };
        checkpoint.digest = checkpoint.calculate_digest();
        checkpoint.check_split_source(child)?;
        Ok(checkpoint)
    }
}
