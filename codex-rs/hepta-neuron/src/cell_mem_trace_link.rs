//! Optional CJ06 numerical projection. The ordinary request digest includes the
//! complete observation. No charge or credit is inferred merely from a read.

use super::CellOwnerJournalV1;
use super::CellTemporalMemObservationV1;
use crate::AnchorWitnessStore;
use crate::CellEncodedInputV1;
use crate::CellEncodingRequestV1;
use crate::CellExecutionError;
use crate::CellInputEncoderV1;
use crate::CellStepInputV1;
use crate::InferredCellStepV1;
use crate::NeuronInferenceControlPort;
use crate::TemporalTraceConfigV1;
use codex_hepta_types::Digest32;

const MAGIC: &[u8; 8] = b"HPTATU01";
const LEN: usize = 8 + 1 + 4 + 32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellTemporalMemSlotV1 {
    First,
    Latest,
}

/// The initial input is one signed little-endian Q24 i32. Later inputs contain
/// the selected Q24 register and its joint source binding. A missing register
/// cannot be represented by a numeric zero. The second feature is the old trace.
/// Encoding alone checks structure only. Dispatch fresh memory reads through
/// the owner's infer_temporal_mem_with_clock method for currentness.
pub struct CellTemporalMemEncoderV1;

impl CellTemporalMemEncoderV1 {
    pub fn identity() -> Digest32 {
        Digest32::of_bytes(b"hepta.cell.temporal-memory.value-and-prior.q24.v1")
    }
}

impl CellInputEncoderV1<TemporalTraceConfigV1> for CellTemporalMemEncoderV1 {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, TemporalTraceConfigV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if request.encoder_digest != Self::identity() {
            return Err(CellExecutionError::EncodingMismatch);
        }
        let bytes = request.observation;
        let (raw, previous) = match request.checkpoint {
            None if bytes.len() == 4 => (bytes, 0),
            Some(trace) if bytes.len() == LEN && bytes.starts_with(MAGIC) && bytes[8] <= 1 => {
                let previous = trace
                    .trace_q24()
                    .first()
                    .ok_or(CellExecutionError::InvalidInput)?;
                (&bytes[9..13], *previous)
            }
            _ => return Err(CellExecutionError::InvalidInput),
        };
        let value = i32::from_le_bytes(
            raw.try_into()
                .map_err(|_| CellExecutionError::InvalidInput)?,
        );
        if !(-(8 << 24)..=(8 << 24)).contains(&value) {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![i64::from(value), previous],
            consumed_bytes: bytes.len(),
            truncated_bytes: 0,
        })
    }
}

impl<W: AnchorWitnessStore> CellOwnerJournalV1<W, TemporalTraceConfigV1> {
    /// Build the complete observation from a witnessed pair, binding identical
    /// values from different slots or generations to distinct request bytes.
    /// The caller must retain the original input durably before dispatch.
    pub fn temporal_mem_observation(
        &self,
        current: &CellTemporalMemObservationV1,
        slot: CellTemporalMemSlotV1,
    ) -> Result<Vec<u8>, CellExecutionError> {
        self.require_temporal_mem_current(current)?;
        Self::encode_temporal_mem_source(&self.specs[0].definition, current, slot)
    }

    // Pure encoding. Both call sites separately establish the source, either
    // at the current head or inside a fully verified historical replay.
    pub(super) fn encode_temporal_mem_source(
        definition: &crate::CellDefinitionV1<TemporalTraceConfigV1>,
        current: &CellTemporalMemObservationV1,
        slot: CellTemporalMemSlotV1,
    ) -> Result<Vec<u8>, CellExecutionError> {
        if definition.runtime.encoder_digest != CellTemporalMemEncoderV1::identity()
            || definition.runtime.input_feature_dimension != 2
            || definition.max_input_bytes < LEN
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let index = match slot {
            CellTemporalMemSlotV1::First => 0u8,
            CellTemporalMemSlotV1::Latest => 1u8,
        };
        let mem = &current.memory;
        let source = &mem.partition_snapshot;
        let register = source.checkpoint.registers()?[usize::from(index)];
        if !register.present {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut identity = b"hepta.cell.temporal-memory.use.v1".to_vec();
        for digest in [
            mem.journal_header_digest,
            mem.shared_frame_anchor.checkpoint_digest,
            current.trace.receipt.operation_digest,
            current.trace.receipt.checkpoint_after,
            mem.receipt.operation_digest,
            source.checkpoint.digest(),
        ] {
            identity.extend_from_slice(digest.as_array());
        }
        for number in [
            mem.shared_frame_anchor.sequence,
            source.writer_epoch,
            source.revision,
            register.generation,
            register.memory_epoch,
            register.revision,
        ] {
            identity.extend_from_slice(&number.to_be_bytes());
        }
        identity.push(index);
        let mut observation = Vec::with_capacity(LEN);
        observation.extend_from_slice(MAGIC);
        observation.push(index);
        observation.extend_from_slice(&register.value_q24.to_le_bytes());
        observation.extend_from_slice(Digest32::of_bytes(&identity).as_array());
        Ok(observation)
    }

    /// Verify the selected version again under the exclusive borrow that
    /// persists the pending inference. A later MEM advance does not change the
    /// original request. Recover pending work with recover_cell_inference,
    /// the original input, this encoder, and the original readback port.
    pub fn infer_temporal_mem_with_clock(
        &mut self,
        current: &CellTemporalMemObservationV1,
        slot: CellTemporalMemSlotV1,
        input: CellStepInputV1,
        control: &mut impl NeuronInferenceControlPort,
        mut clock_micros: impl FnMut() -> u64,
    ) -> Result<InferredCellStepV1<TemporalTraceConfigV1>, CellExecutionError> {
        if input.observation != self.temporal_mem_observation(current, slot)? {
            return Err(CellExecutionError::OperationConflict);
        }
        let now = clock_micros();
        let prepared = crate::prepare_cell_step(
            &self.specs[0].definition,
            self,
            &CellTemporalMemEncoderV1,
            input,
            now,
        )?;
        let admission = clock_micros();
        if admission < now {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let mut start = Some(admission);
        crate::infer_cell_with_clock(prepared, self, control, || {
            start.take().unwrap_or_else(&mut clock_micros)
        })
    }
}
