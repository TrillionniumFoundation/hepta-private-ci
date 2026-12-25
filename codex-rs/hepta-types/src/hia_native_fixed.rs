use crate::FixedQ32Error;
use codex_utils_hia_native::NativeAbiError;

pub(super) fn evaluate(operation: u64, a: u64, b: u64, c: u64) -> Result<u64, FixedQ32Error> {
    evaluate_with(operation, a, b, c, codex_utils_hia_native::types_fixed)
}

fn evaluate_with(
    operation: u64,
    a: u64,
    b: u64,
    c: u64,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<u64, FixedQ32Error> {
    let mut source = [0_u8; 48];
    for (index, value) in [1, operation, a, b, c, 0].into_iter().enumerate() {
        source[index * 8..(index + 1) * 8].copy_from_slice(&value.to_le_bytes());
    }
    let mut output = [0_u8; 24];
    let written =
        invoke(&source, &mut output, &mut []).map_err(|_| FixedQ32Error::NativeBoundary)?;
    decode(operation, a, b, c, written, &output)
}

fn word(output: &[u8; 24], index: usize) -> Result<u64, FixedQ32Error> {
    let bytes: [u8; 8] = output
        .get(index * 8..(index + 1) * 8)
        .and_then(|bytes| bytes.try_into().ok())
        .ok_or(FixedQ32Error::NativeBoundary)?;
    Ok(u64::from_le_bytes(bytes))
}

fn decode(
    operation: u64,
    a: u64,
    b: u64,
    c: u64,
    written: u32,
    output: &[u8; 24],
) -> Result<u64, FixedQ32Error> {
    if written != 24 || word(output, 0)? != 1 {
        return Err(FixedQ32Error::NativeBoundary);
    }
    let tag = word(output, 1)?;
    let value = word(output, 2)?;
    match (operation, tag) {
        (0..=3, 0) => Ok(value),
        (4, 0)
            if (b as i64) <= (c as i64)
                && (b as i64) <= (value as i64)
                && (value as i64) <= (c as i64) =>
        {
            Ok(value)
        }
        (5, 0) if value == a && value <= (1_u64 << 32) => Ok(value),
        (0..=3, 1) if value == 0 => Err(FixedQ32Error::Overflow),
        (3, 2) if b == 0 && value == 0 => Err(FixedQ32Error::DivisionByZero),
        (4, 3) if (b as i64) > (c as i64) && value == 0 => Err(FixedQ32Error::InvalidRange),
        (5, 4) if value == a && a > (1_u64 << 32) => Err(FixedQ32Error::ProbabilityOutOfRange(a)),
        _ => Err(FixedQ32Error::NativeBoundary),
    }
}

#[cfg(test)]
#[path = "hia_native_fixed_tests.rs"]
mod tests;
