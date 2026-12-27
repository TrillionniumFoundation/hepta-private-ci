//! Reference for the proposed binary32-word to signed-Q24 input profile.
//!
//! Source-only: this file is not wired into a crate or qualified by execution.
//! Input bits denote one IEEE binary32 value. Byte callers must first use
//! u32::from_le_bytes for the separately declared little-endian wire profile.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum F32Q24InputError {
    NonFinite,
    OutOfRange,
}

/// Convert a finite value in [-8, 8] with nearest, ties-to-even rounding.
///
/// This function canonicalizes both signed zeros to integer zero. It performs
/// no floating-point arithmetic, clipping, rescaling, or normalization.
pub fn f32_word_to_q24_v1(bits: u32) -> Result<i64, F32Q24InputError> {
    let magnitude = bits & 0x7fff_ffff;
    let exponent = magnitude >> 23;
    if exponent == 255 {
        return Err(F32Q24InputError::NonFinite);
    }
    if magnitude > 0x4100_0000 {
        return Err(F32Q24InputError::OutOfRange);
    }
    if exponent == 0 {
        return Ok(0);
    }

    let mantissa = (1_u32 << 23) | (magnitude & 0x007f_ffff);
    let magnitude_q24 = if exponent >= 126 {
        mantissa << (exponent - 126)
    } else {
        let shift = 126 - exponent;
        if shift >= 25 {
            return Ok(0);
        }
        let floor = mantissa >> shift;
        let remainder = mantissa & ((1_u32 << shift) - 1);
        let half = 1_u32 << (shift - 1);
        let round_up = remainder > half || (remainder == half && (floor & 1) == 1);
        floor + u32::from(round_up)
    };
    let value = i64::from(magnitude_q24);
    Ok(if bits >> 31 == 0 { value } else { -value })
}
