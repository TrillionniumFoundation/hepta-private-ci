//! Complete native lookup over the original once-admitted rectangular grid.
//!
//! Rust serializes row heads and the first action row once. It does not sort,
//! search or calculate a query's cell index. Original cells remain authoritative
//! for every returned value, evidence digest and prediction metadata.

use std::sync::Arc;

use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use crate::TabularOperatorCellV1;

use super::MAX_CELLS;
use super::TabularPayloadError;

const INDEX_HEADER: usize = 32;
const KEY_SLOT: usize = 144;
const ID_BYTES: usize = 128;
const MAX_SENSORS: usize = 4096;
const MAX_ACTIONS: usize = 128;
const MAX_INDEX_BYTES: usize = INDEX_HEADER + (MAX_SENSORS + MAX_ACTIONS) * KEY_SLOT;
const REQUEST_HEADER: usize = 160;
const REPLY_HEADER: usize = 16;
const REPLY_SLOT: usize = 24;
const WINDOW: usize = 512;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct KeyIndex {
    bytes: Arc<[u8]>,
    cells: usize,
}

fn word(bytes: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&bytes[offset..offset + 8]);
    u64::from_le_bytes(value)
}

fn put_word(bytes: &mut [u8], offset: usize, value: u64) {
    bytes[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

fn put_id(slot: &mut [u8], id: &StableId) -> Result<(), TabularPayloadError> {
    let bytes = id.as_str().as_bytes();
    if bytes.is_empty() || bytes.len() > ID_BYTES {
        return Err(TabularPayloadError::NativeBoundary);
    }
    put_word(slot, 0, bytes.len() as u64);
    slot[16..16 + bytes.len()].copy_from_slice(bytes);
    Ok(())
}

impl KeyIndex {
    /// Called only after the original full validator has proved strict pair
    /// order and equal complete action sets for every sensor. These extra
    /// checks bound serialization; they do not replace that admission.
    pub(super) fn from_admitted_cells(
        cells: &[TabularOperatorCellV1],
    ) -> Result<Self, TabularPayloadError> {
        if cells.is_empty() || cells.len() > MAX_CELLS {
            return Err(TabularPayloadError::Bounds);
        }
        let actions = cells
            .iter()
            .take_while(|cell| cell.sensor_id == cells[0].sensor_id)
            .count();
        if actions == 0 || actions > MAX_ACTIONS || !cells.len().is_multiple_of(actions) {
            return Err(TabularPayloadError::Grid);
        }
        let sensors = cells.len() / actions;
        if sensors == 0 || sensors > MAX_SENSORS {
            return Err(TabularPayloadError::Bounds);
        }
        let mut bytes = vec![0_u8; INDEX_HEADER + (sensors + actions) * KEY_SLOT];
        put_word(&mut bytes, 0, 1);
        put_word(&mut bytes, 8, sensors as u64);
        put_word(&mut bytes, 16, actions as u64);
        put_word(&mut bytes, 24, cells.len() as u64);
        for (ordinal, cell) in cells.iter().step_by(actions).enumerate() {
            let start = INDEX_HEADER + ordinal * KEY_SLOT;
            put_id(&mut bytes[start..start + KEY_SLOT], &cell.sensor_id)?;
        }
        for (ordinal, cell) in cells[..actions].iter().enumerate() {
            let start = INDEX_HEADER + (sensors + ordinal) * KEY_SLOT;
            put_id(&mut bytes[start..start + KEY_SLOT], &cell.action_id)?;
        }
        Ok(Self {
            bytes: Arc::from(bytes),
            cells: cells.len(),
        })
    }

    pub(super) fn find_indices(
        &self,
        cells: &[TabularOperatorCellV1],
        sensor: &StableId,
        actions: &[StableId],
        stop_on_error: bool,
    ) -> Result<Vec<Result<usize, TabularPayloadError>>, TabularPayloadError> {
        self.find_indices_with(
            cells,
            sensor,
            actions,
            stop_on_error,
            codex_utils_hia_native::tabular_grid_lookup,
        )
    }

    fn find_indices_with(
        &self,
        cells: &[TabularOperatorCellV1],
        sensor: &StableId,
        actions: &[StableId],
        stop_on_error: bool,
        mut invoke: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
    ) -> Result<Vec<Result<usize, TabularPayloadError>>, TabularPayloadError> {
        if cells.len() > MAX_CELLS || actions.len() > WINDOW {
            return Err(TabularPayloadError::Bounds);
        }
        if actions.is_empty() {
            return Ok(Vec::new());
        }
        if self.cells != cells.len() || self.bytes.len() > MAX_INDEX_BYTES {
            return Err(TabularPayloadError::NativeBoundary);
        }
        let sensor_bytes = sensor.as_str().as_bytes();
        if sensor_bytes.is_empty() || sensor_bytes.len() > ID_BYTES {
            return Err(TabularPayloadError::NativeBoundary);
        }
        let reply_base = REQUEST_HEADER + actions.len() * KEY_SLOT;
        let mut buffer = vec![0_u8; reply_base + REPLY_HEADER + actions.len() * REPLY_SLOT];
        put_word(&mut buffer, 0, 1);
        put_word(&mut buffer, 8, actions.len() as u64);
        put_word(&mut buffer, 16, sensor_bytes.len() as u64);
        put_word(&mut buffer, 24, u64::from(stop_on_error));
        buffer[32..32 + sensor_bytes.len()].copy_from_slice(sensor_bytes);
        for (ordinal, action) in actions.iter().enumerate() {
            let start = REQUEST_HEADER + ordinal * KEY_SLOT;
            put_id(&mut buffer[start..start + KEY_SLOT], action)?;
        }
        // Only the bounded request is copied. The once-built key index is lent
        // immutably and is never copied per call or cast to a mutable slice.
        let original_request = buffer[..reply_base].to_vec();
        let returned = invoke(&self.bytes, &mut buffer, &mut [])
            .map_err(|_| TabularPayloadError::NativeBoundary)? as usize;
        let completed = usize::try_from(word(&buffer, reply_base + 8))
            .map_err(|_| TabularPayloadError::NativeBoundary)?;
        if buffer[..REQUEST_HEADER] != original_request[..REQUEST_HEADER]
            || word(&buffer, reply_base) != 1
            || completed == 0
            || completed > actions.len()
            || returned != reply_base + REPLY_HEADER + completed * REPLY_SLOT
        {
            return Err(TabularPayloadError::NativeBoundary);
        }
        let mut outcomes = Vec::with_capacity(actions.len());
        for (ordinal, action) in actions[..completed].iter().enumerate() {
            let request_start = REQUEST_HEADER + ordinal * KEY_SLOT;
            let reply = reply_base + REPLY_HEADER + ordinal * REPLY_SLOT;
            // Record-local corruption is evaluated at its own ordinal. Later
            // records cannot preempt an earlier original UnsupportedCell.
            let outcome = if buffer[request_start..request_start + KEY_SLOT]
                != original_request[request_start..request_start + KEY_SLOT]
                || word(&buffer, reply) != ordinal as u64
            {
                Err(TabularPayloadError::NativeBoundary)
            } else {
                match (
                    word(&buffer, reply + 8),
                    usize::try_from(word(&buffer, reply + 16)),
                ) {
                    (0, Ok(index)) => match cells.get(index) {
                        Some(cell) if &cell.sensor_id == sensor && &cell.action_id == action => {
                            Ok(index)
                        }
                        _ => Err(TabularPayloadError::NativeBoundary),
                    },
                    (1, Ok(0)) => Err(TabularPayloadError::UnsupportedCell),
                    _ => Err(TabularPayloadError::NativeBoundary),
                }
            };
            let failed = outcome.is_err();
            outcomes.push(outcome);
            if stop_on_error && failed {
                return Ok(outcomes);
            }
        }
        if completed < actions.len() {
            // A shortened reply without the preceding promised error is a
            // transport failure at the first omitted ordinal, never a miss.
            outcomes.push(Err(TabularPayloadError::NativeBoundary));
            if !stop_on_error {
                outcomes.resize(actions.len(), Err(TabularPayloadError::NativeBoundary));
            }
        }
        Ok(outcomes)
    }
}

#[cfg(test)]
#[path = "loaded_grid_lookup_native_tests.rs"]
mod tests;
