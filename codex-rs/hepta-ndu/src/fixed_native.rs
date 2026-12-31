use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;

use crate::NduError;

pub(super) fn multiply(left: FixedQ32, right: FixedQ32) -> Result<FixedQ32, NduError> {
    multiply_with(left, right, codex_utils_hia_native::types_fixed)
}

fn multiply_with(
    left: FixedQ32,
    right: FixedQ32,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<FixedQ32, NduError> {
    let mut source = [0_u8; 48];
    for (chunk, value) in
        source
            .chunks_exact_mut(8)
            .zip([1_u64, 6, left.raw() as u64, right.raw() as u64, 0, 0])
    {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0_u8; 24];
    let written = invoke(&source, &mut output, &mut [])
        .map_err(|error| NduError::NativeBoundary(error.to_string()))?;
    if written != 24 || word(&output, 0) != 1 {
        return Err(NduError::NativeBoundary(
            "Q32 ties-even reply length or protocol".to_string(),
        ));
    }
    match (word(&output, 1), word(&output, 2)) {
        (0, value) => Ok(FixedQ32::from_raw(value as i64)),
        (1, 0) => Err(NduError::Arithmetic),
        _ => Err(NduError::NativeBoundary(
            "Q32 ties-even reply status or error payload".to_string(),
        )),
    }
}

fn word(output: &[u8; 24], index: usize) -> u64 {
    let mut bytes = [0_u8; 8];
    bytes.copy_from_slice(&output[index * 8..(index + 1) * 8]);
    u64::from_le_bytes(bytes)
}

#[cfg(test)]
#[path = "fixed_native_tests.rs"]
mod tests;
