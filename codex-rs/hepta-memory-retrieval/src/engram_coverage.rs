//! Coverage after the existing candidate-union or receipt-resource validation.
//!
//! Both callers have already bounded these counts to 512. Using them as raw
//! FixedQ32 values makes checked division compute floor(numerator * 2^32 /
//! denominator), exactly as the original u128 ratio. Even an invalid ratio
//! within this count domain is at most 512 * 2^32, below i64::MAX.
//! The existing types hia-native feature selects the native division; this
//! module owns no state and leaves weighted-confidence aggregation unchanged.

use super::EngramErrorV1;
use super::MAX_GENERATION_BOUND_CANDIDATES;
use super::ProbabilityQ32;
#[cfg(feature = "hia-native")]
use super::FixedQ32;

pub(super) fn probability(
    numerator: usize,
    denominator: usize,
) -> Result<ProbabilityQ32, EngramErrorV1> {
    // Keep the caller's established domain explicit instead of truncating
    // arbitrary usize values to signed operands or changing the general ratio.
    if numerator > MAX_GENERATION_BOUND_CANDIDATES
        || denominator > MAX_GENERATION_BOUND_CANDIDATES
    {
        return Err(EngramErrorV1::Arithmetic);
    }

    #[cfg(not(feature = "hia-native"))]
    {
        super::ratio_probability(numerator, denominator)
    }
    #[cfg(feature = "hia-native")]
    {
        if denominator == 0 {
            return Ok(ProbabilityQ32::ZERO);
        }
        let numerator = FixedQ32::from_raw(
            i64::try_from(numerator).map_err(|_| EngramErrorV1::Arithmetic)?,
        );
        let denominator = FixedQ32::from_raw(
            i64::try_from(denominator).map_err(|_| EngramErrorV1::Arithmetic)?,
        );
        let raw = numerator
            .checked_div_toward_zero(denominator)
            .map_err(|_| EngramErrorV1::Arithmetic)?
            .raw();
        ProbabilityQ32::from_raw(u64::try_from(raw).map_err(|_| EngramErrorV1::Arithmetic)?)
            .map_err(|_| EngramErrorV1::Arithmetic)
    }
}
