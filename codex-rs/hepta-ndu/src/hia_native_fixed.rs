use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;

use crate::NduError;

/// Multiplies two signed Q32 values with round-to-nearest, ties-to-even.
pub fn mul_q32_ties_even(left: FixedQ32, right: FixedQ32) -> Result<FixedQ32, NduError> {
    multiply_with(left, right, codex_utils_hia_native::ndu_fixed)
}

fn multiply_with(
    left: FixedQ32,
    right: FixedQ32,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<FixedQ32, NduError> {
    let mut source = [0_u8; 32];
    source[..8].copy_from_slice(&1_u64.to_le_bytes());
    source[16..24].copy_from_slice(&left.raw().to_le_bytes());
    source[24..].copy_from_slice(&right.raw().to_le_bytes());
    let mut output = [0_u8; 24];
    let written = invoke(&source, &mut output, &mut []).map_err(|_| NduError::Arithmetic)?;
    decode(written, &output)
}

fn word(output: &[u8; 24], index: usize) -> Result<u64, NduError> {
    let bytes = output
        .get(index * 8..(index + 1) * 8)
        .and_then(|bytes| bytes.try_into().ok())
        .ok_or(NduError::Arithmetic)?;
    Ok(u64::from_le_bytes(bytes))
}

fn decode(written: u32, output: &[u8; 24]) -> Result<FixedQ32, NduError> {
    // Keep the existing arithmetic error for overflow and unusable native
    // replies. A caller receives a value only from a complete success frame.
    if written != 24 || word(output, 0)? != 1 || word(output, 1)? != 0 {
        return Err(NduError::Arithmetic);
    }
    let raw = i64::from_le_bytes(word(output, 2)?.to_le_bytes());
    Ok(FixedQ32::from_raw(raw))
}

#[cfg(test)]
#[path = "hia_native_fixed_tests.rs"]
mod tests;
