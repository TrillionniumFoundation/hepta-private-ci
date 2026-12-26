//! Stable ordering of the complete bounded generator batches and receipts.
//!
//! The existing learned-order owner validates the complete reply before any
//! payload is moved. Equal generator tags retain their original input order.

use super::GeneratorErrorV1;
use super::MAX_RETRIEVAL_GENERATORS;
use super::RetrievalGeneratorOwnerV1;
use crate::RecallErrorV1;

#[cfg(feature = "hia-native")]
pub(super) fn order<T>(
    rows: &mut [T],
    owner: impl Fn(&T) -> RetrievalGeneratorOwnerV1,
) -> Result<(), GeneratorErrorV1> {
    order_bounded(
        rows,
        |row| priority(owner(row)),
        crate::generation_bound::order_admitted_scores,
    )
}

#[cfg(test)]
pub(super) fn order_with<T>(
    rows: &mut [T],
    owner: impl Fn(&T) -> RetrievalGeneratorOwnerV1,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, RecallErrorV1>,
) -> Result<(), GeneratorErrorV1> {
    order_bounded(
        rows,
        |row| priority(owner(row)),
        |rows, score| crate::generation_bound::order_admitted_scores_with(rows, score, invoke),
    )
}

fn order_bounded<T, S>(
    rows: &mut [T],
    score: S,
    order: impl FnOnce(&mut [T], S) -> Result<(), RecallErrorV1>,
) -> Result<(), GeneratorErrorV1>
where
    S: Fn(&T) -> i64,
{
    if rows.len() > MAX_RETRIEVAL_GENERATORS {
        return Err(GeneratorErrorV1::Recall(RecallErrorV1::Arithmetic));
    }
    order(rows, score).map_err(GeneratorErrorV1::Recall)
}

fn priority(owner: RetrievalGeneratorOwnerV1) -> i64 {
    // The original enum's Ord and its complete 0..7 wire code agree. Negation
    // is exact in i64; the existing descending kernel therefore produces the
    // original ascending generator order, including stable equal-tag ties.
    -i64::from(super::generator_code(owner))
}
