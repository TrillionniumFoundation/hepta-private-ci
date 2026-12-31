//! Preserve the wide scalar contract outside the product population rank bound.

use codex_hepta_types::FixedQ32;

use super::EngramErrorV1;
use super::MAX_ACTIVE_PER_POPULATION;

pub(super) fn for_rank(value: FixedQ32, rank: usize) -> Result<FixedQ32, EngramErrorV1> {
    if rank >= MAX_ACTIVE_PER_POPULATION {
        return super::scalar_mul(value, rank);
    }
    // Valid policies retain at most 64 nodes per population, so rank <= 63.
    // The complete signed product divided by 2^32 is exactly raw * rank;
    // no fractional rounding occurs, including for negative raw values.
    let rank_raw = i64::try_from(rank)
        .map_err(|_| EngramErrorV1::Arithmetic)?
        .checked_mul(FixedQ32::ONE.raw())
        .ok_or(EngramErrorV1::Arithmetic)?;
    value
        .checked_mul_toward_zero(FixedQ32::from_raw(rank_raw))
        .map_err(|_| EngramErrorV1::Arithmetic)
}
