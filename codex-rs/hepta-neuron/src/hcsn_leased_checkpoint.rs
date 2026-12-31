//! Bounded bit-exact F64 checkpoint codec, without owner-adoption authority.

use codex_hepta_types::Digest32;

use crate::CellCheckpointV1;
use crate::CellExecutionError;
use crate::cell_kernel::sealed;

use super::HcsnLeasedConfigV1;
use super::HcsnLeasedStateV1;
use super::model::MEMORY_VALUES;

const MAGIC: &[u8; 8] = b"HLSC0001";
const FIXED_BYTES: usize = 8 + 7 * 32 + 8 * 8 + MEMORY_VALUES * 8 + 32;

/// Full leased state, both clocks, immutable profile and replay lineage.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HcsnLeasedCheckpointV1 {
    pub(super) config: Digest32,
    pub(super) scope: Digest32,
    pub(super) objective: Digest32,
    pub(super) body: Digest32,
    pub(super) predecessor: Digest32,
    pub(super) input: Digest32,
    pub(super) sequence: u64,
    pub(super) monotonic_micros: u64,
    pub(super) origin_micros: u64,
    pub(super) state: HcsnLeasedStateV1,
    pub(super) digest: Digest32,
}

impl HcsnLeasedCheckpointV1 {
    pub fn state(&self) -> &HcsnLeasedStateV1 {
        &self.state
    }
    pub fn monotonic_micros(&self) -> u64 {
        self.monotonic_micros
    }
    pub fn origin_micros(&self) -> u64 {
        self.origin_micros
    }

    fn payload(&self) -> Vec<u8> {
        let mut bytes = Vec::with_capacity(self.bounded_encoded_bytes());
        bytes.extend_from_slice(MAGIC);
        for digest in [
            self.config,
            self.scope,
            self.objective,
            self.body,
            self.predecessor,
            self.input,
            self.state.core,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        for value in [
            self.sequence,
            self.monotonic_micros,
            self.origin_micros,
            self.state.cursor,
            self.state.physical_time,
            (i64::from(self.state.receipt) + 1) as u64,
            self.state.receipt_cursor.unwrap_or(u64::MAX),
            self.state.boundary.len() as u64,
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        for value in self
            .state
            .boundary
            .iter()
            .chain(&self.state.ready)
            .chain(&self.state.memory)
        {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes
    }

    pub(super) fn calculate_digest(&self) -> Digest32 {
        Digest32::of_bytes(&self.payload())
    }

    /// Integrity is a checksum, not authorization. Admission requires the
    /// existing Cell owner lineage and witnessed journal lifecycle.
    pub fn encode(&self) -> Vec<u8> {
        let mut bytes = self.payload();
        bytes.extend_from_slice(self.digest.as_array());
        bytes
    }

    pub fn decode(bytes: &[u8], config: &HcsnLeasedConfigV1) -> Result<Self, CellExecutionError> {
        let count = config.model.width() * config.model.layers();
        // The expected model is already bounded; reject lengths before any
        // data-dependent allocation or slicing of untrusted state fields.
        if bytes.len() != FIXED_BYTES + count * 16 || !bytes.starts_with(MAGIC) {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let payload_len = bytes.len() - 32;
        if Digest32::of_bytes(&bytes[..payload_len]).as_array() != &bytes[payload_len..] {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let mut offset = 8;
        let mut digest = || {
            let mut result = [0; 32];
            result.copy_from_slice(&bytes[offset..offset + 32]);
            offset += 32;
            Digest32::from_array(result)
        };
        let [identity, scope, objective, body, predecessor, input, core] =
            std::array::from_fn(|_| digest());
        if identity != config.digest() || core != config.model.core_digest() {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let mut word = || {
            let mut result = [0; 8];
            result.copy_from_slice(&bytes[offset..offset + 8]);
            offset += 8;
            u64::from_be_bytes(result)
        };
        let [
            sequence,
            monotonic_micros,
            origin_micros,
            cursor,
            physical_time,
            receipt,
            receipt_cursor,
            declared_count,
        ] = std::array::from_fn(|_| word());
        if declared_count != count as u64 || receipt > 2 {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        let boundary = (0..count).map(|_| word()).collect();
        let ready = (0..count).map(|_| word()).collect();
        let memory = std::array::from_fn(|_| word());
        let checkpoint = Self {
            config: identity,
            scope,
            objective,
            body,
            predecessor,
            input,
            sequence,
            monotonic_micros,
            origin_micros,
            state: HcsnLeasedStateV1 {
                core,
                cursor,
                physical_time,
                boundary,
                ready,
                memory,
                receipt: receipt as i8 - 1,
                receipt_cursor: if receipt_cursor == u64::MAX {
                    None
                } else {
                    Some(receipt_cursor)
                },
            },
            digest: Digest32::of_bytes(&bytes[..payload_len]),
        };
        checkpoint.validate(config)?;
        Ok(checkpoint)
    }

    pub(super) fn validate(&self, config: &HcsnLeasedConfigV1) -> Result<(), CellExecutionError> {
        self.state.validate(&config.model)?;
        if self.config != config.digest()
            || self.scope.is_zero()
            || self.objective.is_zero()
            || self.body.is_zero()
            || self.input.is_zero()
            || self.sequence == 0
            || self.state.cursor != self.sequence
            || self.origin_micros == 0
            || self.monotonic_micros < self.origin_micros
            || (self.sequence == 1
                && (self.monotonic_micros != self.origin_micros || !self.predecessor.is_zero()))
            || (self.sequence > 1 && self.predecessor.is_zero())
            || self.calculate_digest() != self.digest
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }
}

impl sealed::Checkpoint for HcsnLeasedCheckpointV1 {}

impl CellCheckpointV1 for HcsnLeasedCheckpointV1 {
    fn digest(&self) -> Digest32 {
        self.digest
    }
    fn sequence(&self) -> u64 {
        self.sequence
    }
    fn bounded_encoded_bytes(&self) -> usize {
        FIXED_BYTES + self.state.boundary.len() * 16
    }
}
