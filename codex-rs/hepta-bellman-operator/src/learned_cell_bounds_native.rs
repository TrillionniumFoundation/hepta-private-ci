//! Numerical cell admission through a borrowed HIA frame.
//! The artifact owner keeps all identity, evidence, grid and authority checks.

use codex_hepta_types::FixedQ32;

use crate::TabularPayloadError;

const INPUT_BYTES: usize = 48;
const REPLY_BYTES: usize = 16;

pub(super) fn feasible(
    count: u32,
    minimum: FixedQ32,
    maximum: FixedQ32,
    mean: FixedQ32,
) -> Result<bool, TabularPayloadError> {
    let mut input = [0_u8; INPUT_BYTES];
    input[0..8].copy_from_slice(&1_u64.to_le_bytes());
    input[8..16].copy_from_slice(&u64::from(count).to_le_bytes());
    input[16..24].copy_from_slice(&minimum.raw().to_le_bytes());
    input[24..32].copy_from_slice(&maximum.raw().to_le_bytes());
    input[32..40].copy_from_slice(&mean.raw().to_le_bytes());
    let mut output = [0xa5_u8; REPLY_BYTES];
    let mut workspace = [0_u8; REPLY_BYTES];
    let written = codex_utils_hia_native::tabular_cell_bounds(&input, &mut output, &mut workspace)
        .map_err(|_| TabularPayloadError::Grid)?;
    if written as usize != REPLY_BYTES {
        return Err(TabularPayloadError::Grid);
    }
    decode(&output)
}

fn decode(output: &[u8]) -> Result<bool, TabularPayloadError> {
    if output.len() != REPLY_BYTES {
        return Err(TabularPayloadError::Grid);
    }
    let mut version = [0_u8; 8];
    version.copy_from_slice(&output[0..8]);
    let mut flag = [0_u8; 8];
    flag.copy_from_slice(&output[8..16]);
    if u64::from_le_bytes(version) != 1 {
        return Err(TabularPayloadError::Grid);
    }
    match u64::from_le_bytes(flag) {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(TabularPayloadError::Grid),
    }
}

#[cfg(test)]
#[path = "learned_cell_bounds_native_tests.rs"]
mod tests;
