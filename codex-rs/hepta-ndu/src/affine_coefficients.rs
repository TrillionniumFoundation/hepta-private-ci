//! Bounded integer coefficients for a constant scalar affine utility segment.
//!
//! For exact Q32 parameters and model time `elapsed_ns / 1_000_000_000`,
//! enclose D = exp(-rate * time), H = integral exp(-rate * s) ds, and B = c H.
//! Q56 interval endpoints use i128; Q32 outputs round interval midpoints to
//! nearest, ties to even. This does not authenticate a clock, units or sources.
//! It neither projects utility nor changes the existing recursive evaluator.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;

const Q32: i128 = 1_i128 << 32;
const Q56: i128 = 1_i128 << 56;
const Q56_PER_Q32: i128 = 1_i128 << 24;
const NS_PER_SECOND: i128 = 1_000_000_000;
const MAX_ELAPSED_NS: u64 = 600_000_000_000;
const MAX_PARAMETER_RAW: i64 = 8_i64 << 32;

/// Every interval and absolute error below is measured in units of 2^-56.
/// The error bounds already include rounding the interval midpoint to Q32.
/// B may reach +/-4800; it is not implicitly clipped to a utility label range.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ConstantAffineCoefficientsV1 {
    pub elapsed_ns: u64,
    pub rate_q32: FixedQ32,
    pub intercept_q32: FixedQ32,
    pub subdivisions_log2: u8,
    pub discount_bounds_q56: [i128; 2],
    pub integral_bounds_q56: [i128; 2],
    pub instant_bounds_q56: [i128; 2],
    pub discount_q32: FixedQ32,
    pub instant_q32: FixedQ32,
    pub discount_error_q56: i128,
    pub instant_error_q56: i128,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AffineCoefficientErrorV1 {
    ElapsedOutOfRange,
    RateOutOfRange,
    InterceptOutOfRange,
    Arithmetic,
}

impl fmt::Display for AffineCoefficientErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for AffineCoefficientErrorV1 {}

/// Domain: 0 <= time <= 600 seconds, 0 <= rate <= 8, and -8 <= c <= 8.
/// Zero time is a valid mathematical input, never a substitute for unknown time.
/// Invalid inputs reject. Intersections with proved ranges only tighten numeric
/// enclosures; they do not clip an input or a utility output.
///
/// Range reduction gives an argument in [0, 1/2]. Outward integer Taylor sums
/// use degree 17 below and degree 16 above, followed by at most 14 doublings.
/// All admitted intermediates have magnitude below 2^123; operations are still
/// checked. No floating-point exponential, FBSDE solve or source mutation occurs.
pub fn bound_constant_affine_coefficients_v1(
    elapsed_ns: u64,
    rate_q32: FixedQ32,
    intercept_q32: FixedQ32,
) -> Result<ConstantAffineCoefficientsV1, AffineCoefficientErrorV1> {
    use AffineCoefficientErrorV1 as Error;
    if elapsed_ns > MAX_ELAPSED_NS {
        return Err(Error::ElapsedOutOfRange);
    }
    if !(0..=MAX_PARAMETER_RAW).contains(&rate_q32.raw()) {
        return Err(Error::RateOutOfRange);
    }
    if !(-MAX_PARAMETER_RAW..=MAX_PARAMETER_RAW).contains(&intercept_q32.raw()) {
        return Err(Error::InterceptOutOfRange);
    }
    let numerator = product(i128::from(rate_q32.raw()), i128::from(elapsed_ns))?;
    let twice_numerator = product(numerator, /*right*/ 2)?;
    let mut subdivisions_log2 = 0_u8;
    let mut denominator = NS_PER_SECOND;
    while twice_numerator > product(Q32, denominator)? {
        if subdivisions_log2 == 14 {
            return Err(Error::Arithmetic);
        }
        subdivisions_log2 += 1;
        denominator = product(denominator, /*right*/ 2)?;
    }
    let reduced_numerator = product(numerator, Q56_PER_Q32)?;
    let rlo = floor_div(reduced_numerator, denominator)?;
    let rhi = ceil_div(reduced_numerator, denominator)?;
    if !(0 <= rlo && rlo <= rhi && rhi <= Q56 / 2) {
        return Err(Error::Arithmetic);
    }
    let time_numerator = product(i128::from(elapsed_ns), Q56)?;
    let slo = floor_div(time_numerator, denominator)?;
    let shi = ceil_div(time_numerator, denominator)?;
    let (mut tlo, mut thi, mut plo, mut phi, mut hlo, mut hhi) =
        (Q56, Q56, Q56, Q56, Q56, Q56);
    let (mut p16hi, mut h16hi) = (Q56, Q56);
    for j in 1_i128..=17 {
        let divisor = product(Q56, j)?;
        tlo = floor_div(product(tlo, rlo)?, divisor)?;
        thi = ceil_div(product(thi, rhi)?, divisor)?;
        let ulo = floor_div(tlo, j + 1)?;
        let uhi = ceil_div(thi, j + 1)?;
        if j % 2 == 1 {
            plo = difference(plo, thi)?;
            phi = difference(phi, tlo)?;
            hlo = difference(hlo, uhi)?;
            hhi = difference(hhi, ulo)?;
        } else {
            plo = sum(plo, tlo)?;
            phi = sum(phi, thi)?;
            hlo = sum(hlo, ulo)?;
            hhi = sum(hhi, uhi)?;
        }
        if j == 16 {
            (p16hi, h16hi) = (phi, hhi);
        }
    }
    let (mut dlo, mut dhi) = (plo.max(0), p16hi.min(Q56));
    (hlo, hhi) = (hlo.max(0), h16hi.min(Q56));
    if !(0 <= dlo && dlo <= dhi && dhi <= Q56 && 0 <= hlo && hlo <= hhi && hhi <= Q56)
    {
        return Err(Error::Arithmetic);
    }
    hlo = floor_div(product(slo, hlo)?, Q56)?;
    hhi = ceil_div(product(shi, hhi)?, Q56)?.min(shi);
    let mut time_factor = 1_i128;
    for _ in 0..subdivisions_log2 {
        // Both updates consume the previous D and H, before either is replaced.
        let ndlo = floor_div(product(dlo, dlo)?, Q56)?;
        let ndhi = ceil_div(product(dhi, dhi)?, Q56)?;
        let nhlo = floor_div(product(hlo, sum(Q56, dlo)?)?, Q56)?;
        let nhhi = ceil_div(product(hhi, sum(Q56, dhi)?)?, Q56)?;
        time_factor = product(time_factor, /*right*/ 2)?;
        let time_hi = ceil_div(product(time_numerator, time_factor)?, denominator)?;
        (dlo, dhi, hlo, hhi) = (ndlo, ndhi.min(Q56), nhlo, nhhi.min(time_hi));
        if !(0 <= dlo && dlo <= dhi && dhi <= Q56 && 0 <= hlo && hlo <= hhi) {
            return Err(Error::Arithmetic);
        }
    }
    let first = product(i128::from(intercept_q32.raw()), hlo)?;
    let second = product(i128::from(intercept_q32.raw()), hhi)?;
    let blo = floor_div(first.min(second), Q32)?;
    let bhi = ceil_div(first.max(second), Q32)?;
    let midpoint_divisor = product(Q56_PER_Q32, /*right*/ 2)?;
    let discount = nearest_even(sum(dlo, dhi)?, midpoint_divisor)?;
    let instant = nearest_even(sum(blo, bhi)?, midpoint_divisor)?;
    if !(0..=Q32).contains(&discount) {
        return Err(Error::Arithmetic);
    }
    let discount_raw = i64::try_from(discount).map_err(|_| Error::Arithmetic)?;
    let instant_raw = i64::try_from(instant).map_err(|_| Error::Arithmetic)?;
    Ok(ConstantAffineCoefficientsV1 {
        elapsed_ns,
        rate_q32,
        intercept_q32,
        subdivisions_log2,
        discount_bounds_q56: [dlo, dhi],
        integral_bounds_q56: [hlo, hhi],
        instant_bounds_q56: [blo, bhi],
        discount_q32: FixedQ32::from_raw(discount_raw),
        instant_q32: FixedQ32::from_raw(instant_raw),
        discount_error_q56: endpoint_error(discount, [dlo, dhi])?,
        instant_error_q56: endpoint_error(instant, [blo, bhi])?,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn product(left: i128, right: i128) -> Result<i128, AffineCoefficientErrorV1> {
    left.checked_mul(right)
        .ok_or(AffineCoefficientErrorV1::Arithmetic)
}

fn sum(left: i128, right: i128) -> Result<i128, AffineCoefficientErrorV1> {
    left.checked_add(right)
        .ok_or(AffineCoefficientErrorV1::Arithmetic)
}

fn difference(left: i128, right: i128) -> Result<i128, AffineCoefficientErrorV1> {
    left.checked_sub(right)
        .ok_or(AffineCoefficientErrorV1::Arithmetic)
}

fn floor_div(numerator: i128, denominator: i128) -> Result<i128, AffineCoefficientErrorV1> {
    if denominator <= 0 {
        return Err(AffineCoefficientErrorV1::Arithmetic);
    }
    numerator
        .checked_div_euclid(denominator)
        .ok_or(AffineCoefficientErrorV1::Arithmetic)
}

fn ceil_div(numerator: i128, denominator: i128) -> Result<i128, AffineCoefficientErrorV1> {
    let quotient = floor_div(numerator, denominator)?;
    if numerator.rem_euclid(denominator) == 0 {
        Ok(quotient)
    } else {
        sum(quotient, /*right*/ 1)
    }
}

fn nearest_even(numerator: i128, denominator: i128) -> Result<i128, AffineCoefficientErrorV1> {
    let magnitude = numerator
        .checked_abs()
        .ok_or(AffineCoefficientErrorV1::Arithmetic)?;
    let mut quotient = floor_div(magnitude, denominator)?;
    let remainder = magnitude.rem_euclid(denominator);
    let twice = product(remainder, /*right*/ 2)?;
    if twice > denominator || (twice == denominator && quotient % 2 == 1) {
        quotient = sum(quotient, /*right*/ 1)?;
    }
    if numerator < 0 {
        quotient
            .checked_neg()
            .ok_or(AffineCoefficientErrorV1::Arithmetic)
    } else {
        Ok(quotient)
    }
}

fn endpoint_error(rounded_q32: i128, bounds_q56: [i128; 2]) -> Result<i128, AffineCoefficientErrorV1> {
    let scaled = product(rounded_q32, Q56_PER_Q32)?;
    let lower = difference(scaled, bounds_q56[0])?
        .checked_abs()
        .ok_or(AffineCoefficientErrorV1::Arithmetic)?;
    let upper = difference(scaled, bounds_q56[1])?
        .checked_abs()
        .ok_or(AffineCoefficientErrorV1::Arithmetic)?;
    Ok(lower.max(upper))
}

#[cfg(test)]
#[path = "affine_coefficients_tests.rs"]
mod tests;
