//! Separate owner material/frame limits; never reuse the numerical memory meter.

use super::CellHeadTrainingErrorV1 as E;
use super::CellHeadTrainingOwnerBudgetV1;
use crate::CellExecutionError;

pub(super) const MAX_OBSERVATION_BYTES: usize = 1_048_576;
pub(super) const MAX_FRAME_BYTES: usize = 8 * 1_048_576;

impl CellHeadTrainingOwnerBudgetV1 {
    pub(super) fn validate(&self) -> Result<(), E> {
        if !(1..=MAX_OBSERVATION_BYTES as u64).contains(&self.maximum_observation_bytes)
            || !(1..=MAX_FRAME_BYTES as u64).contains(&self.maximum_frame_payload_bytes)
        {
            return Err(E::CapacityExceeded);
        }
        Ok(())
    }
}

pub(super) fn encode<T: serde::Serialize>(value: &T, maximum: u64) -> Result<Vec<u8>, E> {
    if maximum == 0 || maximum > MAX_FRAME_BYTES as u64 {
        return Err(E::CapacityExceeded);
    }
    crate::cell_head_update::observations::encode_json(value, maximum as usize).map_err(|e| match e
    {
        CellExecutionError::CapacityExceeded => E::CapacityExceeded,
        _ => E::InvalidInput,
    })
}
