//! Exact sparse ordering after each population cutoff and after inhibition.
//!
//! Partitioning and population concatenation can change identity order. Encode the
//! complete canonical node ordinal below every Q32 raw bit, retain the original
//! value/ordinal payload, and commit it only after the typed ordering succeeds.

use std::cmp::Reverse;

use codex_hepta_types::FixedQ32;

use super::EngramErrorV1;
use super::MAX_ACTIVE_NODES;
use super::MAX_ENGRAM_NODES;
use crate::RecallErrorV1;

#[cfg(feature = "hia-native")]
pub(super) fn order_ranked(ranked: &mut [(Reverse<FixedQ32>, usize)]) -> Result<(), EngramErrorV1> {
    order_ranked_with(ranked, |rows| {
        crate::generation_bound::order_admitted_scores(rows, |row| row.0)
    })
}

pub(super) fn order_ranked_with(
    ranked: &mut [(Reverse<FixedQ32>, usize)],
    order: impl FnOnce(&mut [(i64, FixedQ32, usize)]) -> Result<(), RecallErrorV1>,
) -> Result<(), EngramErrorV1> {
    if ranked.len() > MAX_ACTIVE_NODES {
        return Err(EngramErrorV1::Arithmetic);
    }
    let radix = i64::try_from(MAX_ENGRAM_NODES).map_err(|_| EngramErrorV1::Arithmetic)?;
    let last_ordinal = radix.checked_sub(1).ok_or(EngramErrorV1::Arithmetic)?;
    let mut rows = Vec::with_capacity(ranked.len());
    for &(Reverse(value), ordinal) in ranked.iter() {
        if value < FixedQ32::ZERO || value > FixedQ32::ONE || ordinal >= MAX_ENGRAM_NODES {
            return Err(EngramErrorV1::Arithmetic);
        }
        let tie = last_ordinal
            .checked_sub(i64::try_from(ordinal).map_err(|_| EngramErrorV1::Arithmetic)?)
            .ok_or(EngramErrorV1::Arithmetic)?;
        // score in [0, 2^32], ordinal in [0, 4095]: the maximum is 2^44+4095.
        // A one-bit score increment exceeds every possible ordinal difference.
        let key = value
            .raw()
            .checked_mul(radix)
            .and_then(|scaled| scaled.checked_add(tie))
            .ok_or(EngramErrorV1::Arithmetic)?;
        rows.push((key, value, ordinal));
    }
    order(&mut rows).map_err(|failure| match failure {
        RecallErrorV1::NativeBoundary => EngramErrorV1::Recall(RecallErrorV1::NativeBoundary),
        _ => EngramErrorV1::Arithmetic,
    })?;
    for (destination, (_, value, ordinal)) in ranked.iter_mut().zip(rows) {
        *destination = (Reverse(value), ordinal);
    }
    Ok(())
}
