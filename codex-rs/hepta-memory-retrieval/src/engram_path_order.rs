//! Final activation-path order after the original partition and truncation.
//!
//! Array positions are no longer canonical after partitioning. Preserve the
//! complete edge ordinal below every magnitude bit, and retain the signed
//! contribution and ordinal until the shared reply validator has succeeded.

use codex_hepta_types::FixedQ32;

use super::EngramErrorV1;
use super::MAX_ACTIVATION_PATHS;
use super::MAX_ENGRAM_SYNAPSES;
use crate::RecallErrorV1;

#[cfg(feature = "hia-native")]
pub(super) fn order_paths(paths: &mut [(usize, FixedQ32)]) -> Result<(), EngramErrorV1> {
    order_paths_with(paths, |rows| {
        crate::generation_bound::order_admitted_scores(rows, |row| row.0)
    })
}

pub(super) fn order_paths_with(
    paths: &mut [(usize, FixedQ32)],
    order: impl FnOnce(&mut [(i64, usize, FixedQ32)]) -> Result<(), RecallErrorV1>,
) -> Result<(), EngramErrorV1> {
    if paths.len() > MAX_ACTIVATION_PATHS {
        return Err(EngramErrorV1::Arithmetic);
    }
    let radix = i64::try_from(MAX_ENGRAM_SYNAPSES).map_err(|_| EngramErrorV1::Arithmetic)?;
    let last_ordinal = radix.checked_sub(1).ok_or(EngramErrorV1::Arithmetic)?;
    let mut rows = Vec::with_capacity(paths.len());
    for &(ordinal, contribution) in paths.iter() {
        let magnitude = contribution.raw().unsigned_abs();
        if magnitude > FixedQ32::ONE.raw() as u64 || ordinal >= MAX_ENGRAM_SYNAPSES {
            return Err(EngramErrorV1::Arithmetic);
        }
        let tie = last_ordinal
            .checked_sub(i64::try_from(ordinal).map_err(|_| EngramErrorV1::Arithmetic)?)
            .ok_or(EngramErrorV1::Arithmetic)?;
        // Magnitude is at most 2^32, edge ordinal at most 32767. The largest
        // key is 2^47+32767; a one-bit magnitude gain wins even at opposite ends.
        let key = i64::try_from(magnitude)
            .map_err(|_| EngramErrorV1::Arithmetic)?
            .checked_mul(radix)
            .and_then(|scaled| scaled.checked_add(tie))
            .ok_or(EngramErrorV1::Arithmetic)?;
        rows.push((key, ordinal, contribution));
    }
    order(&mut rows).map_err(|failure| match failure {
        RecallErrorV1::NativeBoundary => EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
        _ => EngramErrorV1::Arithmetic,
    })?;
    for (destination, (_, ordinal, contribution)) in paths.iter_mut().zip(rows) {
        *destination = (ordinal, contribution);
    }
    Ok(())
}
