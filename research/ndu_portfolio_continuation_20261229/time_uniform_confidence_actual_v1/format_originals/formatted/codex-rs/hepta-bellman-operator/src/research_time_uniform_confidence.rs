//! Time-uniform finite-law TV radii for predictably selected fixed rows.
//! Sampling assumptions and count provenance are external obligations.
//! This module does not add a generation clock or call the fixed-n radius.
//! Its production arithmetic is u64; its result preserves actual n and base k.

use crate::research_count_confidence::ResearchCountConfidenceErrorV1;
use crate::research_count_confidence::ResearchCountConfidenceKindV1;
use crate::research_count_confidence::ResearchCountConfidenceV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchTimeUniformEpochV1 {
    pub index: u8,
    pub first_count: u64,
    pub union_factor: u64,
    pub factor_ceil_log2: u8,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchTimeUniformConfidenceV1 {
    /// samples is actual n, and failure_bits is base k, never k + epoch bits.
    pub bound: ResearchCountConfidenceV1,
    /// No epoch is needed for a singleton or a zero-sample row.
    pub epoch: Option<ResearchTimeUniformEpochV1>,
}

/// Bound TV(true row law, empirical row law) simultaneously over sampling times.
///
/// Requires a fixed exhaustive outcome set, a fixed conditional row law given
/// the entire past, and row selection measurable before the next outcome.
/// Counts must be actual observations. The per-row budget 2^-failure_bits must
/// be allocated in advance; it already includes every epoch of this row.
/// At n=0, a predeclared legal fallback law is covered; no data are invented.
/// This does not authenticate these statistical or physical assumptions.
pub fn research_time_uniform_confidence_v1(
    counts: &[u32],
    failure_bits: u8,
    radius_bits: u8,
) -> Result<ResearchTimeUniformConfidenceV1, ResearchCountConfidenceErrorV1> {
    use ResearchCountConfidenceErrorV1 as Error;
    use ResearchCountConfidenceKindV1 as Kind;
    if counts.is_empty() || counts.len() > 16 {
        return Err(Error::OutcomeWidth);
    }
    if !(1..=63).contains(&failure_bits) {
        return Err(Error::FailureBits);
    }
    if radius_bits > 20 {
        return Err(Error::RadiusBits);
    }
    // At most 16 u32 words: the sum is strictly below 2^36.
    let samples: u64 = counts.iter().map(|count| u64::from(*count)).sum();
    if samples > 1_000_000_000 {
        return Err(Error::SampleCount);
    }
    let outcomes = counts.len() as u64;
    let denominator = 1_u64 << radius_bits;
    let mut result = ResearchTimeUniformConfidenceV1 {
        bound: ResearchCountConfidenceV1 {
            numerator: denominator,
            denominator,
            samples,
            outcomes,
            failure_bits,
            radius_bits,
            search_steps: 0,
            kind: Kind::Saturated,
        },
        epoch: None,
    };
    if outcomes == 1 {
        result.bound.numerator = 0;
        result.bound.kind = Kind::Singleton;
        return Ok(result);
    }
    if samples == 0 {
        result.bound.kind = Kind::NoSamples;
        return Ok(result);
    }
    // 1 <= n <= 10^9 gives 0 <= e <= 29 and 2 <= factor <= 930.
    let index = (63 - samples.leading_zeros()) as u8;
    let first_count = 1_u64 << index;
    let e = u64::from(index);
    let union_factor = (e + 1) * (e + 2);
    let factor_ceil_log2 = (64 - (union_factor - 1).leading_zeros()) as u8;
    result.epoch = Some(ResearchTimeUniformEpochV1 {
        index,
        first_count,
        union_factor,
        factor_ceil_log2,
    });
    // dividend <= 25 * 89 * 2^40 < 2^52; divisor < 2^36.
    let dividend = 25
        * (outcomes + u64::from(failure_bits) + u64::from(factor_ceil_log2))
        * denominator
        * denominator;
    let divisor = 72 * first_count;
    let quotient = dividend / divisor + u64::from(dividend % divisor != 0);
    if quotient >= denominator * denominator {
        return Ok(result);
    }
    // Maintain lo^2 < quotient <= hi^2. Positive quotient is guaranteed.
    let mut lo = 0_u64;
    let mut hi = denominator;
    while hi - lo > 1 {
        let mid = lo + (hi - lo) / 2;
        if mid * mid >= quotient {
            hi = mid;
        } else {
            lo = mid;
        }
        result.bound.search_steps += 1;
    }
    result.bound.numerator = hi;
    result.bound.kind = Kind::Statistical;
    Ok(result)
}

#[cfg(test)]
#[path = "research_time_uniform_confidence_tests.rs"]
mod tests;
