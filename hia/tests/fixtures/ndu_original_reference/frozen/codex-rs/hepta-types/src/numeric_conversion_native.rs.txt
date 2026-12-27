//! Pure vector rescaling after the caller's original schema and source checks.
//! Native failures close the boundary; no Rust arithmetic fallback is used.

use codex_utils_hia_native::NativeAbiError;

use crate::NumericConversionError;
use crate::NumericProfileV1;
use crate::NumericSignalSchemaV1;

use super::NumericSignalV1;

const MAX_ELEMENTS: usize = 4096;
const SOURCE_HEADER: usize = 48;
const OUTPUT_HEADER: usize = 40;
const WORKSPACE_HEADER: usize = 16;

fn profile_code(profile: NumericProfileV1) -> u64 {
    match profile {
        NumericProfileV1::HnmfPpmTowardZero => 0,
        NumericProfileV1::SignedQ24NearestTiesEven => 1,
        NumericProfileV1::SignedQ32NearestTiesEven => 2,
    }
}

fn word(bytes: &[u8], offset: usize) -> Result<u64, NumericConversionError> {
    bytes
        .get(offset..offset + 8)
        .and_then(|value| value.try_into().ok())
        .map(u64::from_le_bytes)
        .ok_or(NumericConversionError::NativeBoundary)
}

pub(super) fn rescale(
    source: &NumericSignalV1,
    target: &NumericSignalSchemaV1,
) -> Result<(Vec<i64>, u128), NumericConversionError> {
    rescale_with(source, target, codex_utils_hia_native::numeric_rescale)
}

fn rescale_with(
    source: &NumericSignalV1,
    target: &NumericSignalSchemaV1,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<(Vec<i64>, u128), NumericConversionError> {
    let count = source.values.len();
    if count == 0 || count > MAX_ELEMENTS {
        return Err(NumericConversionError::NativeBoundary);
    }
    let mut frame = Vec::with_capacity(SOURCE_HEADER + count * 8);
    for value in [
        1,
        count as u64,
        profile_code(source.schema.profile),
        profile_code(target.profile),
        target.minimum_raw as u64,
        target.maximum_raw as u64,
    ] {
        frame.extend_from_slice(&value.to_le_bytes());
    }
    for value in &source.values {
        frame.extend_from_slice(&value.to_le_bytes());
    }
    let mut output = vec![0xa5; OUTPUT_HEADER + count * 8];
    let mut workspace = vec![0x5a; WORKSPACE_HEADER + count * 8];
    let written = invoke(&frame, &mut output, &mut workspace)
        .map_err(|_| NumericConversionError::NativeBoundary)? as usize;
    if written < OUTPUT_HEADER || written > output.len() || !written.is_multiple_of(8) {
        return Err(NumericConversionError::NativeBoundary);
    }
    let reply = &output[..written];
    let version = word(reply, /*offset*/ 0)?;
    let status = word(reply, /*offset*/ 8)?;
    let processed = word(reply, /*offset*/ 16)?;
    let returned = word(reply, /*offset*/ 24)?;
    let maximum_error = word(reply, /*offset*/ 32)?;
    if version != 1 {
        return Err(NumericConversionError::NativeBoundary);
    }
    if status == 1 || status == 2 {
        if written != OUTPUT_HEADER
            || processed >= count as u64
            || returned != 0
            || maximum_error != 0
        {
            return Err(NumericConversionError::NativeBoundary);
        }
        return Err(if status == 1 {
            NumericConversionError::Overflow
        } else {
            NumericConversionError::OutOfRange
        });
    }
    if status != 0
        || written != output.len()
        || processed != count as u64
        || returned != count as u64
        || maximum_error >= source.schema.profile.scale()
    {
        return Err(NumericConversionError::NativeBoundary);
    }
    let mut values = Vec::with_capacity(count);
    for bytes in reply[OUTPUT_HEADER..].chunks_exact(8) {
        let bytes = bytes
            .try_into()
            .map_err(|_| NumericConversionError::NativeBoundary)?;
        let value = i64::from_le_bytes(bytes);
        if value < target.minimum_raw || value > target.maximum_raw {
            return Err(NumericConversionError::NativeBoundary);
        }
        values.push(value);
    }
    Ok((values, u128::from(maximum_error)))
}

#[cfg(test)]
#[path = "numeric_conversion_native_tests.rs"]
mod tests;
