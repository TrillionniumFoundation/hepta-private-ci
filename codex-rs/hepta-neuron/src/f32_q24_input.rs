//! Exact binary32-word input conversion to signed Q24.
//!
//! The input word denotes a binary32 value, independent of host byte order.
//! Byte callers must first apply their declared wire endianness. This module
//! does not choose a model, modality layout, projection, or normalization.

use std::error::Error as StdError;
use std::fmt;

/// A rejected input word; no Q24 value is returned for either category.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum F32Q24InputError {
    /// Any signed infinity or NaN payload.
    NonFinite,
    /// A finite value whose magnitude exceeds eight, checked before rounding.
    OutOfRange,
}

impl fmt::Display for F32Q24InputError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for F32Q24InputError {}

#[cfg(feature = "hia-native")]
#[path = "f32_q24_input_native.rs"]
mod native;
#[cfg(feature = "hia-native")]
pub use native::f32_word_to_q24_v1;

/// Convert one binary32 word to Q24 with nearest, ties-to-even rounding.
///
/// Accepted finite values are in [-8, 8]; Q24 has scale 2^24. Both signed
/// zeros become integer zero. No floating-point arithmetic, clipping,
/// rescaling, allocation, or normalization occurs.
/// The output scale and rounding match
/// [`codex_hepta_types::NumericProfileV1::SignedQ24NearestTiesEven`].
/// This word primitive does not register a production numeric profile.
///
/// # Errors
///
/// Returns NonFinite for every infinity or NaN, before the finite range test.
/// Returns OutOfRange when a finite input is outside [-8, 8].
#[cfg(not(feature = "hia-native"))]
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

#[cfg(test)]
#[path = "f32_q24_input_tests.rs"]
mod tests;
