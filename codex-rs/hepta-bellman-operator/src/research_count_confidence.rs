//! Conservative finite-law TV radii from actual independent sample counts.
//! Mathematical sampling/semantic assumptions are external obligations.
//! The algorithm uses only u64 arithmetic; it never evaluates a logarithm
//! or floating square root. See FINITE_INPUT_CALIBRATION_AND_POLICY_V1_ZH.md.

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchCountConfidenceErrorV1 {
    OutcomeWidth,
    SampleCount,
    FailureBits,
    RadiusBits,
    AllocationWidth,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchCountConfidenceKindV1 {
    Singleton,
    NoSamples,
    Saturated,
    /// The statistical branch ran. Outward grid rounding can still return
    /// numerator == denominator; consumers must inspect the actual fraction
    /// rather than treating this variant as evidence of a radius below one.
    Statistical,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchCountConfidenceV1 {
    pub numerator: u64,
    pub denominator: u64,
    pub samples: u64,
    pub outcomes: u64,
    pub failure_bits: u8,
    pub radius_bits: u8,
    pub search_steps: u8,
    pub kind: ResearchCountConfidenceKindV1,
}

/// Bound TV(true law, empirical law) with failure probability <= 2^-failure_bits.
/// Requires a fixed exhaustive outcome set and independent identically
/// distributed observations, with sample size fixed in advance.
/// An input count is an actual observation count, not a smoothing pseudo-count.
pub fn research_count_confidence_v1(
    counts: &[u32],
    failure_bits: u8,
    radius_bits: u8,
) -> Result<ResearchCountConfidenceV1, ResearchCountConfidenceErrorV1> {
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
    let mut result = ResearchCountConfidenceV1 {
        numerator: denominator,
        denominator,
        samples,
        outcomes,
        failure_bits,
        radius_bits,
        search_steps: 0,
        kind: Kind::Saturated,
    };
    if outcomes == 1 {
        result.numerator = 0;
        result.kind = Kind::Singleton;
        return Ok(result);
    }
    if samples == 0 {
        result.kind = Kind::NoSamples;
        return Ok(result);
    }
    // dividend < 2^51; divisor < 2^37; no intermediate needs u128.
    let dividend = 25 * (outcomes + u64::from(failure_bits)) * denominator * denominator;
    let divisor = 72 * samples;
    let quotient = dividend / divisor + u64::from(dividend % divisor != 0);
    if quotient >= denominator * denominator {
        return Ok(result);
    }
    // 0^2 < quotient < denominator^2. Maintain lo infeasible, hi feasible.
    let mut lo = 0_u64;
    let mut hi = denominator;
    while hi - lo > 1 {
        let mid = lo + (hi - lo) / 2;
        if mid * mid >= quotient {
            hi = mid;
        } else {
            lo = mid;
        }
        result.search_steps += 1;
    }
    result.numerator = hi;
    result.kind = Kind::Statistical;
    Ok(result)
}

/// Whether sum_j 2^-allocated_bits[j] <= 2^-target_bits.
/// All input exponents are validated before any early budget rejection.
/// Common-denominator subtraction avoids an overflowing unrestricted sum.
pub fn research_failure_allocation_v1(
    allocated_bits: &[u8],
    target_bits: u8,
) -> Result<bool, ResearchCountConfidenceErrorV1> {
    use ResearchCountConfidenceErrorV1 as Error;
    if allocated_bits.is_empty() || allocated_bits.len() > 4096 {
        return Err(Error::AllocationWidth);
    }
    if !(1..=63).contains(&target_bits)
        || allocated_bits.iter().any(|bits| !(1..=63).contains(bits))
    {
        return Err(Error::FailureBits);
    }
    let mut remaining = 1_u64 << (63 - target_bits);
    for bits in allocated_bits {
        let units = 1_u64 << (63 - *bits);
        match remaining.checked_sub(units) {
            Some(rest) => remaining = rest,
            None => return Ok(false),
        }
    }
    Ok(true)
}

#[cfg(test)]
#[path = "research_count_confidence_tests.rs"]
mod tests;
