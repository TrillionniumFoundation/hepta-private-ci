//! Conservative transform enclosures, separate from the legacy shadow receipt.
//! No dependency, profile-domain, quantizer or authority change is introduced.

use codex_hepta_types::Digest32;

use super::AdmittedZConversionProfileV1;
use super::MAX_EXACT_Q24_Z;
use super::Q24_HALF_ULP;
use super::Q24_SCALE;
use super::ZConversionError;
use super::ZCoordinateConventionV1;
use super::round_ties_even;

const SIGN: u64 = 1_u64 << 63;
const EXPONENT: u64 = 0x7ff0_0000_0000_0000;
const MAX_ENDPOINT_REQUESTS: u32 = 16_896;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ZTransformIntervalV1 {
    lower: f64,
    upper: f64,
}

impl ZTransformIntervalV1 {
    #[must_use]
    pub const fn bounds(self) -> [f64; 2] {
        [self.lower, self.upper]
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ZEnclosureDispositionV1 {
    UniqueQ24,
    UnresolvedRounding,
    UnresolvedDomain,
    ProvenOutOfDomain,
    UnresolvedArithmetic,
}

/// Covers the exact real system specified by the input f64 words. Missing cells
/// were not completed. A partial or ambiguous result never carries a raw matrix.
#[derive(Clone, Debug, PartialEq)]
pub struct ZQ24EnclosureV1 {
    disposition: ZEnclosureDispositionV1,
    intervals: Vec<Vec<Option<ZTransformIntervalV1>>>,
    q24_raw: Option<Vec<Vec<i64>>>,
    maximum_absolute_total_error_upper: Option<f64>,
    profile_digest: Digest32,
    source_digest: Digest32,
    endpoint_requests: u32,
    floating_operations: u32,
    stopped_at: Option<(usize, usize)>,
}

impl ZQ24EnclosureV1 {
    #[must_use]
    pub const fn disposition(&self) -> ZEnclosureDispositionV1 {
        self.disposition
    }

    #[must_use]
    pub fn original_z_enclosures(&self) -> &[Vec<Option<ZTransformIntervalV1>>] {
        &self.intervals
    }

    #[must_use]
    pub fn q24_raw(&self) -> Option<&[Vec<i64>]> {
        self.q24_raw.as_deref()
    }

    /// Includes the transform: present only after the entire true-coordinate
    /// enclosure has been proved to lie in one ties-even cell per coordinate.
    #[must_use]
    pub const fn maximum_absolute_total_error_upper(&self) -> Option<f64> {
        self.maximum_absolute_total_error_upper
    }

    #[must_use]
    pub const fn profile_digest(&self) -> Digest32 {
        self.profile_digest
    }

    #[must_use]
    pub const fn source_digest(&self) -> Digest32 {
        self.source_digest
    }

    /// Includes rejected primitive requests; excludes validation and quantizing.
    #[must_use]
    pub const fn endpoint_requests(&self) -> u32 {
        self.endpoint_requests
    }

    /// Counts actual endpoint +, -, *, / operations, not exact identity exits.
    #[must_use]
    pub const fn floating_operations(&self) -> u32 {
        self.floating_operations
    }

    #[must_use]
    pub const fn stopped_at(&self) -> Option<(usize, usize)> {
        self.stopped_at
    }
}

#[derive(Clone, Copy)]
enum Endpoint {
    Lower,
    Upper,
}

#[derive(Clone, Copy)]
enum Operation {
    Add,
    Subtract,
    Multiply,
    DividePositive,
}

fn magnitude_bits(value: f64) -> u64 {
    value.to_bits() & !SIGN
}

fn ordinary_operand(value: f64) -> bool {
    let bits = magnitude_bits(value);
    bits == 0 || (bits & EXPONENT != 0 && bits & EXPONENT != EXPONENT)
}

fn ordered_bits(value: f64) -> u64 {
    let bits = if magnitude_bits(value) == 0 {
        0
    } else {
        value.to_bits()
    };
    if bits & SIGN == 0 { bits | SIGN } else { !bits }
}

fn outward(
    left: f64,
    right: f64,
    operation: Operation,
    endpoint: Endpoint,
    requests: &mut u32,
    floating: &mut u32,
) -> Option<f64> {
    *requests += 1;
    if *requests > MAX_ENDPOINT_REQUESTS || !ordinary_operand(left) || !ordinary_operand(right) {
        return None;
    }
    let left_zero = magnitude_bits(left) == 0;
    let right_zero = magnitude_bits(right) == 0;
    let exact = match operation {
        Operation::Add if left_zero => Some(right),
        Operation::Add if right_zero => Some(left),
        Operation::Add if (left.to_bits() ^ SIGN) == right.to_bits() => Some(0.0),
        Operation::Subtract if right_zero => Some(left),
        Operation::Subtract if left_zero => Some(f64::from_bits(right.to_bits() ^ SIGN)),
        Operation::Subtract if left.to_bits() == right.to_bits() => Some(0.0),
        Operation::Multiply if left_zero || right_zero => Some(0.0),
        Operation::DividePositive if right_zero || right.to_bits() & SIGN != 0 => {
            return None;
        }
        Operation::DividePositive if left_zero => Some(0.0),
        Operation::Add | Operation::Subtract | Operation::Multiply | Operation::DividePositive => {
            None
        }
    };
    if exact.is_some() {
        return exact;
    }
    *floating += 1;
    let value = match operation {
        Operation::Add => left + right,
        Operation::Subtract => left - right,
        Operation::Multiply => left * right,
        Operation::DividePositive => left / right,
    };
    // Unexplained zero can be an underflow flushed to zero. Subnormal operands,
    // results and neighbors are refused rather than trusting DAZ/FTZ behavior.
    if !ordinary_operand(value) || magnitude_bits(value) == 0 {
        return None;
    }
    let bits = value.to_bits();
    let adjacent_bits = match endpoint {
        Endpoint::Lower if bits & SIGN == 0 => bits - 1,
        Endpoint::Lower => bits + 1,
        Endpoint::Upper if bits & SIGN == 0 => bits + 1,
        Endpoint::Upper => bits - 1,
    };
    let adjacent = f64::from_bits(adjacent_bits);
    ordinary_operand(adjacent).then_some(adjacent)
}

fn solve_interval_row(
    source: &[f64],
    lower: &[Vec<f64>],
    target: &mut [Option<ZTransformIntervalV1>],
    requests: &mut u32,
    floating: &mut u32,
) -> Result<(), usize> {
    for j in (0..source.len()).rev() {
        let computed = (|| {
            let mut tail_lower = 0.0;
            let mut tail_upper = 0.0;
            for i in j + 1..source.len() {
                let child = target[i]?;
                let coefficient = lower[i][j];
                let [left, right] = if coefficient.to_bits() & SIGN == 0 {
                    child.bounds()
                } else {
                    [child.upper, child.lower]
                };
                let lo = outward(
                    left,
                    coefficient,
                    Operation::Multiply,
                    Endpoint::Lower,
                    requests,
                    floating,
                )?;
                let hi = outward(
                    right,
                    coefficient,
                    Operation::Multiply,
                    Endpoint::Upper,
                    requests,
                    floating,
                )?;
                tail_lower = outward(
                    tail_lower,
                    lo,
                    Operation::Add,
                    Endpoint::Lower,
                    requests,
                    floating,
                )?;
                tail_upper = outward(
                    tail_upper,
                    hi,
                    Operation::Add,
                    Endpoint::Upper,
                    requests,
                    floating,
                )?;
            }
            let lo = outward(
                source[j],
                tail_upper,
                Operation::Subtract,
                Endpoint::Lower,
                requests,
                floating,
            )?;
            let hi = outward(
                source[j],
                tail_lower,
                Operation::Subtract,
                Endpoint::Upper,
                requests,
                floating,
            )?;
            let diagonal = lower[j][j];
            Some(ZTransformIntervalV1 {
                lower: outward(
                    lo,
                    diagonal,
                    Operation::DividePositive,
                    Endpoint::Lower,
                    requests,
                    floating,
                )?,
                upper: outward(
                    hi,
                    diagonal,
                    Operation::DividePositive,
                    Endpoint::Upper,
                    requests,
                    floating,
                )?,
            })
        })();
        let Some(interval) = computed else {
            return Err(j);
        };
        target[j] = Some(interval);
    }
    Ok(())
}

/// Conservative binary64-only enclosure, separate from the unchanged V1 receipt.
///
/// The arithmetic premise is standard scalar IEEE binary64 with correctly
/// rounded normal operations, without fast-math reassociation or an unqualified
/// foreign floating environment. This entry does not alter or inspect control
/// registers. Bit gates reject subnormal arithmetic operands/results/neighbors
/// and non-identity zero results; they do not certify arbitrary FFI modes.
///
/// Original-increment inputs use their exact word singletons without a solve.
/// Whitening may be unresolved where a bounded rational reference is decisive.
pub fn enclose_z_to_original_q24(
    source_z: &[Vec<f64>],
    source_digest: Digest32,
    profile: &AdmittedZConversionProfileV1,
) -> Result<ZQ24EnclosureV1, ZConversionError> {
    if source_digest.is_zero() {
        return Err(ZConversionError::MissingDigest);
    }
    let spec = &profile.specification;
    let maximum_bits = magnitude_bits(spec.maximum_absolute_z);
    if !(1..=32).contains(&spec.driver_dimension)
        || !(1..=8).contains(&spec.utility_dimension)
        || spec.units_digest.is_zero()
        || spec.maximum_absolute_z.to_bits() & SIGN != 0
        || maximum_bits == 0
        || maximum_bits > MAX_EXACT_Q24_Z.to_bits()
    {
        return Err(ZConversionError::InvalidProfile);
    }
    match spec.source_coordinates {
        ZCoordinateConventionV1::OriginalIncrement => {
            if !spec.whitening_lower.is_empty() {
                return Err(ZConversionError::InvalidProfile);
            }
        }
        ZCoordinateConventionV1::WhitenedIncrement => {
            if spec.whitening_lower.len() != spec.driver_dimension
                || spec
                    .whitening_lower
                    .iter()
                    .any(|row| row.len() != spec.driver_dimension)
            {
                return Err(ZConversionError::InvalidProfile);
            }
            for (i, row) in spec.whitening_lower.iter().enumerate() {
                for (j, value) in row.iter().enumerate() {
                    let magnitude = magnitude_bits(*value);
                    if magnitude > 1_000_000_000_000.0_f64.to_bits() || (j > i && magnitude != 0) {
                        return Err(ZConversionError::InvalidProfile);
                    }
                    if i == j && (magnitude == 0 || value.to_bits() & SIGN != 0) {
                        return Err(ZConversionError::SingularTransform);
                    }
                }
            }
        }
    }
    if source_z.len() != spec.utility_dimension
        || source_z
            .iter()
            .any(|row| row.len() != spec.driver_dimension)
    {
        return Err(ZConversionError::Dimension);
    }
    for value in source_z.iter().flatten() {
        let magnitude = magnitude_bits(*value);
        if magnitude & EXPONENT == EXPONENT {
            return Err(ZConversionError::NonFinite);
        }
        if magnitude > magnitude_bits(spec.maximum_absolute_z) {
            return Err(ZConversionError::CoefficientBound);
        }
    }
    let mut result = ZQ24EnclosureV1 {
        disposition: ZEnclosureDispositionV1::UniqueQ24,
        intervals: vec![vec![None; spec.driver_dimension]; spec.utility_dimension],
        q24_raw: None,
        maximum_absolute_total_error_upper: None,
        profile_digest: profile.digest(),
        source_digest,
        endpoint_requests: 0,
        floating_operations: 0,
        stopped_at: None,
    };
    for (row_index, source) in source_z.iter().enumerate() {
        let target = &mut result.intervals[row_index];
        match spec.source_coordinates {
            ZCoordinateConventionV1::OriginalIncrement => {
                for (cell, value) in target.iter_mut().zip(source) {
                    *cell = Some(ZTransformIntervalV1 {
                        lower: *value,
                        upper: *value,
                    });
                }
            }
            ZCoordinateConventionV1::WhitenedIncrement => {
                if let Err(column) = solve_interval_row(
                    source,
                    &spec.whitening_lower,
                    target,
                    &mut result.endpoint_requests,
                    &mut result.floating_operations,
                ) {
                    result.disposition = ZEnclosureDispositionV1::UnresolvedArithmetic;
                    result.stopped_at = Some((row_index, column));
                    return Ok(result);
                }
            }
        }
    }
    let max = ordered_bits(spec.maximum_absolute_z);
    let min = ordered_bits(f64::from_bits(spec.maximum_absolute_z.to_bits() ^ SIGN));
    let mut outside = false;
    let mut domain_unresolved = false;
    let mut rounding_unresolved = false;
    let mut candidates = Vec::with_capacity(spec.utility_dimension);
    for row in &result.intervals {
        let mut encoded = Vec::with_capacity(spec.driver_dimension);
        for cell in row {
            let interval = cell.ok_or(ZConversionError::InvalidReceipt)?;
            let lo = ordered_bits(interval.lower);
            let hi = ordered_bits(interval.upper);
            if hi < min || lo > max {
                outside = true;
                encoded.push(/*value*/ None);
            } else if lo < min || hi > max {
                domain_unresolved = true;
                encoded.push(/*value*/ None);
            } else {
                let raw = [interval.lower, interval.upper].map(|value| {
                    if magnitude_bits(value) < magnitude_bits(Q24_HALF_ULP) {
                        0
                    } else {
                        round_ties_even(value * Q24_SCALE) as i64
                    }
                });
                rounding_unresolved |= raw[0] != raw[1];
                encoded.push((raw[0] == raw[1]).then_some(raw[0]));
            }
        }
        candidates.push(encoded);
    }
    result.disposition = if outside {
        ZEnclosureDispositionV1::ProvenOutOfDomain
    } else if domain_unresolved {
        ZEnclosureDispositionV1::UnresolvedDomain
    } else if rounding_unresolved {
        ZEnclosureDispositionV1::UnresolvedRounding
    } else {
        ZEnclosureDispositionV1::UniqueQ24
    };
    if result.disposition == ZEnclosureDispositionV1::UniqueQ24 {
        let raw = candidates
            .into_iter()
            .map(|row| row.into_iter().collect::<Option<Vec<_>>>())
            .collect::<Option<Vec<_>>>()
            .ok_or(ZConversionError::InvalidReceipt)?;
        result.q24_raw = Some(raw);
        result.maximum_absolute_total_error_upper = Some(Q24_HALF_ULP);
    }
    Ok(result)
}

#[cfg(test)]
#[path = "z_conversion_enclosure_tests.rs"]
mod tests;
