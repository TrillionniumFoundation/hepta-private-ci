//! Coverage for the two already-validated, bounded Engram candidate-count callers.

#[cfg(any(feature = "hia-native", test))]
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;

use super::EngramErrorV1;
use crate::MAX_GENERATION_BOUND_CANDIDATES;

pub(super) fn probability(
    numerator: usize,
    denominator: usize,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    #[cfg(feature = "hia-native")]
    {
        probability_with(numerator, denominator, typed_probability)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        probability_with(numerator, denominator, super::ratio_probability)
    }
}

// The zero branch precedes every count conversion and backend call, as in the
// original wide ratio. Both production callers have already proved n <= d <= 512.
pub(super) fn probability_with(
    numerator: usize,
    denominator: usize,
    calculate: impl FnOnce(usize, usize) -> Result<ProbabilityQ32, EngramErrorV1>,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    if denominator == 0 {
        return Ok(ProbabilityQ32::ZERO);
    }
    if numerator > MAX_GENERATION_BOUND_CANDIDATES || denominator > MAX_GENERATION_BOUND_CANDIDATES
    {
        return Err(EngramErrorV1::Arithmetic);
    }
    calculate(numerator, denominator)
}

#[cfg(any(feature = "hia-native", test))]
pub(super) fn typed_probability(
    numerator: usize,
    denominator: usize,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    let numerator = i64::try_from(numerator).map_err(|_| EngramErrorV1::Arithmetic)?;
    let denominator = i64::try_from(denominator).map_err(|_| EngramErrorV1::Arithmetic)?;
    // Raw count words give exactly floor(n * 2^32 / d). Do not pre-scale them.
    let raw = FixedQ32::from_raw(numerator)
        .checked_div_toward_zero(FixedQ32::from_raw(denominator))
        .map_err(|_| EngramErrorV1::Arithmetic)?
        .raw();
    ProbabilityQ32::from_raw(u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?)
        .map_err(|_| EngramErrorV1::Arithmetic)
}
