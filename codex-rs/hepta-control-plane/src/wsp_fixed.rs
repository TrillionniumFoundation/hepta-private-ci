//! Directed boundaries between source f64 enclosures and registered Q32 utility.
//! No floating-point multiplication or saturating cast defines this boundary.

use std::error::Error;
use std::fmt;

use codex_hepta_types::FixedQ32;

pub const WEIGHT_Q32_CONVERSION_PROFILE: &str = "hepta.weight.f64-binary-rational-directed-q32.v1";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum WeightNumericError {
    Nonfinite,
    InvertedInterval,
    Overflow,
}

impl fmt::Display for WeightNumericError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for WeightNumericError {}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct WeightF64Interval {
    lower: f64,
    upper: f64,
}

impl WeightF64Interval {
    pub fn new(lower: f64, upper: f64) -> Result<Self, WeightNumericError> {
        if !lower.is_finite() || !upper.is_finite() {
            return Err(WeightNumericError::Nonfinite);
        }
        if lower > upper {
            return Err(WeightNumericError::InvertedInterval);
        }
        Ok(Self { lower, upper })
    }

    pub fn from_words(words: [u64; 2]) -> Result<Self, WeightNumericError> {
        Self::new(f64::from_bits(words[0]), f64::from_bits(words[1]))
    }

    pub fn words(self) -> [u64; 2] {
        [self.lower.to_bits(), self.upper.to_bits()]
    }

    pub fn lower(self) -> f64 {
        self.lower
    }

    pub fn upper(self) -> f64 {
        self.upper
    }

    pub fn directed_q32(self) -> Result<WeightQ32Interval, WeightNumericError> {
        Ok(WeightQ32Interval {
            lower: FixedQ32::from_raw(directed_raw(self.lower, Rounding::Floor)?),
            upper: FixedQ32::from_raw(directed_raw(self.upper, Rounding::Ceiling)?),
        })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct WeightQ32Interval {
    lower: FixedQ32,
    upper: FixedQ32,
}

impl WeightQ32Interval {
    pub fn new(lower: FixedQ32, upper: FixedQ32) -> Result<Self, WeightNumericError> {
        if lower > upper {
            return Err(WeightNumericError::InvertedInterval);
        }
        Ok(Self { lower, upper })
    }

    pub fn point(value: FixedQ32) -> Self {
        Self {
            lower: value,
            upper: value,
        }
    }

    pub fn lower(self) -> FixedQ32 {
        self.lower
    }

    pub fn upper(self) -> FixedQ32 {
        self.upper
    }

    /// Outward affine transformation over the exact signed Q32 rationals.
    /// This is not NDU's separate ties-to-even scalarization operation.
    pub fn affine(self, scale: FixedQ32, offset: FixedQ32) -> Result<Self, WeightNumericError> {
        let (lower, upper) = if scale.raw() < 0 {
            (self.upper.raw(), self.lower.raw())
        } else {
            (self.lower.raw(), self.upper.raw())
        };
        let lower_product = i128::from(lower) * i128::from(scale.raw());
        let upper_product = i128::from(upper) * i128::from(scale.raw());
        let denominator = 1_i128 << 32;
        let lo = lower_product.div_euclid(denominator) + i128::from(offset.raw());
        let hi = -(-upper_product).div_euclid(denominator) + i128::from(offset.raw());
        Self::new(
            FixedQ32::from_raw(i64::try_from(lo).map_err(|_| WeightNumericError::Overflow)?),
            FixedQ32::from_raw(i64::try_from(hi).map_err(|_| WeightNumericError::Overflow)?),
        )
    }

    /// Monotone clipping of absolute values, not clipping an improvement delta.
    pub fn clamp(self, lower: FixedQ32, upper: FixedQ32) -> Result<Self, WeightNumericError> {
        if lower > upper {
            return Err(WeightNumericError::InvertedInterval);
        }
        Self::new(
            self.lower
                .clamp(lower, upper)
                .map_err(|_| WeightNumericError::InvertedInterval)?,
            self.upper
                .clamp(lower, upper)
                .map_err(|_| WeightNumericError::InvertedInterval)?,
        )
    }

    pub fn divide_positive_integer(self, divisor: u32) -> Result<Self, WeightNumericError> {
        if divisor == 0 {
            return Err(WeightNumericError::Overflow);
        }
        let divisor = i128::from(divisor);
        let lower = i128::from(self.lower.raw()).div_euclid(divisor);
        let upper = -(-i128::from(self.upper.raw())).div_euclid(divisor);
        Self::new(
            FixedQ32::from_raw(i64::try_from(lower).map_err(|_| WeightNumericError::Overflow)?),
            FixedQ32::from_raw(i64::try_from(upper).map_err(|_| WeightNumericError::Overflow)?),
        )
    }

    pub fn checked_add(self, other: Self) -> Result<Self, WeightNumericError> {
        Self::new(
            self.lower
                .checked_add(other.lower)
                .map_err(|_| WeightNumericError::Overflow)?,
            self.upper
                .checked_add(other.upper)
                .map_err(|_| WeightNumericError::Overflow)?,
        )
    }

    pub fn checked_sub(self, other: Self) -> Result<Self, WeightNumericError> {
        Self::new(
            self.lower
                .checked_sub(other.upper)
                .map_err(|_| WeightNumericError::Overflow)?,
            self.upper
                .checked_sub(other.lower)
                .map_err(|_| WeightNumericError::Overflow)?,
        )
    }
}

#[derive(Clone, Copy)]
enum Rounding {
    Floor,
    Ceiling,
}

fn directed_raw(value: f64, rounding: Rounding) -> Result<i64, WeightNumericError> {
    if !value.is_finite() {
        return Err(WeightNumericError::Nonfinite);
    }
    let ceiling = matches!(rounding, Rounding::Ceiling);
    let bits = value.to_bits();
    let negative = bits >> 63 != 0;
    let exponent = ((bits >> 52) & 0x7ff) as i32;
    let fraction = bits & ((1_u64 << 52) - 1);
    let (mantissa, shift) = if exponent == 0 {
        (fraction, -1074 + 32)
    } else {
        ((1_u64 << 52) | fraction, exponent - 1023 - 52 + 32)
    };
    if mantissa == 0 {
        return Ok(0);
    }
    let (quotient, remainder) = if shift >= 0 {
        // A 53-bit mantissa shifted beyond this cannot fit even the i128
        // intermediate. The final signed i64 check is stricter.
        if shift > 74 {
            return Err(WeightNumericError::Overflow);
        }
        (u128::from(mantissa) << shift, false)
    } else {
        let right = (-shift) as u32;
        if right >= 64 {
            (0, true)
        } else {
            (
                u128::from(mantissa >> right),
                mantissa & ((1_u64 << right) - 1) != 0,
            )
        }
    };
    let away = remainder && (negative != ceiling);
    let magnitude = quotient
        .checked_add(u128::from(away))
        .ok_or(WeightNumericError::Overflow)?;
    let magnitude = i128::try_from(magnitude).map_err(|_| WeightNumericError::Overflow)?;
    let signed = if negative { -magnitude } else { magnitude };
    i64::try_from(signed).map_err(|_| WeightNumericError::Overflow)
}

#[cfg(test)]
#[path = "wsp_fixed_tests.rs"]
mod tests;
