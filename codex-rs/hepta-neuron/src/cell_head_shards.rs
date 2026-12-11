//! Partition-invariant raw Q48 evaluation under the existing CellHead identity.
//! These values confer no authority and have no network decoding constructor.
//! A transport adapter must independently authenticate the owner and shard bytes.

use std::error::Error as StdError;
use std::fmt;
use std::ops::Range;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::CELL_HEAD_Q24_SCALE;
use super::CellHeadError;
use super::CellHeadOutputV1;
use super::CellHeadV1;
use super::MAX_CELL_HEAD_Q24_V1;
use crate::SharedFeatureBatchV1;

#[derive(Clone, Debug, Eq, PartialEq)]
struct PartialBinding {
    cell_id: StableId,
    head: Digest32,
    encoder: Digest32,
    generation: Generation,
    request_id: StableId,
    input: Digest32,
    feature: Digest32,
}

/// One immutable, unrounded column contribution, excluding the shared bias.
/// Only `CellHeadV1::evaluate_partial` constructs this local value.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadPartialV1 {
    binding: PartialBinding,
    columns: Range<usize>,
    accumulator_q48: Vec<i128>,
}

impl CellHeadPartialV1 {
    pub fn columns(&self) -> Range<usize> {
        self.columns.clone()
    }

    pub fn accumulators_q48(&self) -> &[i128] {
        &self.accumulator_q48
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadPartialErrorV1 {
    Head(CellHeadError),
    InvalidRange,
    BindingMismatch,
    MissingCoverage,
    Overlap,
    AccumulatorShape,
    AccumulatorRange,
}

impl fmt::Display for CellHeadPartialErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellHeadPartialErrorV1 {}

impl From<CellHeadError> for CellHeadPartialErrorV1 {
    fn from(error: CellHeadError) -> Self {
        Self::Head(error)
    }
}

impl CellHeadV1 {
    fn partial_binding(&self, batch: &SharedFeatureBatchV1) -> PartialBinding {
        PartialBinding {
            cell_id: self.cell_id.clone(),
            head: self.head_digest,
            encoder: self.encoder_digest,
            generation: self.generation,
            request_id: batch.request_id().clone(),
            input: batch.input_digest(),
            feature: batch.feature_digest(),
        }
    }

    /// Compute raw dot products for one nonempty range after the usual batch
    /// checks. No bias or division is applied, so cancellation remains exact.
    pub fn evaluate_partial(
        &self,
        batch: &SharedFeatureBatchV1,
        columns: Range<usize>,
    ) -> Result<CellHeadPartialV1, CellHeadPartialErrorV1> {
        let features = self.features_for_batch(batch)?;
        if columns.start >= columns.end || columns.end > self.input_width {
            return Err(CellHeadPartialErrorV1::InvalidRange);
        }
        let mut accumulator_q48 = Vec::with_capacity(self.action_width + 2);
        for row in self.weights_q24.chunks_exact(self.input_width) {
            let mut sum = 0_i128;
            for (&weight, &feature) in row[columns.clone()].iter().zip(&features[columns.clone()]) {
                let product = i128::from(weight)
                    .checked_mul(i128::from(feature))
                    .ok_or(CellHeadError::ArithmeticOverflow)?;
                sum = sum
                    .checked_add(product)
                    .ok_or(CellHeadError::ArithmeticOverflow)?;
            }
            accumulator_q48.push(sum);
        }
        Ok(CellHeadPartialV1 {
            binding: self.partial_binding(batch),
            columns,
            accumulator_q48,
        })
    }

    /// Require one complete, disjoint column cover. Arrival order is irrelevant;
    /// retries must be deduplicated before this method. Add the bias and truncate
    /// exactly once, retaining the existing output bounds and action digest.
    pub fn merge_partials(
        &self,
        batch: &SharedFeatureBatchV1,
        partials: &[CellHeadPartialV1],
    ) -> Result<CellHeadOutputV1, CellHeadPartialErrorV1> {
        self.features_for_batch(batch)?;
        if partials.is_empty() || partials.len() > self.input_width {
            return Err(CellHeadPartialErrorV1::MissingCoverage);
        }
        let binding = self.partial_binding(batch);
        let mut ordered: Vec<_> = partials.iter().collect();
        ordered.sort_by_key(|partial| partial.columns.start);
        let mut next = 0;
        let mut sums = vec![0_i128; self.action_width + 2];
        for partial in ordered {
            if partial.binding != binding {
                return Err(CellHeadPartialErrorV1::BindingMismatch);
            }
            let columns = &partial.columns;
            if columns.start >= columns.end || columns.end > self.input_width {
                return Err(CellHeadPartialErrorV1::InvalidRange);
            }
            if partial.accumulator_q48.len() != sums.len() {
                return Err(CellHeadPartialErrorV1::AccumulatorShape);
            }
            if columns.start < next {
                return Err(CellHeadPartialErrorV1::Overlap);
            }
            if columns.start > next {
                return Err(CellHeadPartialErrorV1::MissingCoverage);
            }
            let bound =
                (columns.end - columns.start) as i128 * i128::from(MAX_CELL_HEAD_Q24_V1).pow(2);
            for (sum, &increment) in sums.iter_mut().zip(&partial.accumulator_q48) {
                if !(-bound..=bound).contains(&increment) {
                    return Err(CellHeadPartialErrorV1::AccumulatorRange);
                }
                *sum = sum
                    .checked_add(increment)
                    .ok_or(CellHeadError::ArithmeticOverflow)?;
            }
            next = columns.end;
        }
        if next != self.input_width {
            return Err(CellHeadPartialErrorV1::MissingCoverage);
        }
        let mut scores = Vec::with_capacity(sums.len());
        for (sum, &bias) in sums.into_iter().zip(self.bias_q24.iter()) {
            let raw = sum
                .checked_add(i128::from(bias) * CELL_HEAD_Q24_SCALE)
                .ok_or(CellHeadError::ArithmeticOverflow)?
                / CELL_HEAD_Q24_SCALE;
            let score = i64::try_from(raw).map_err(|_| CellHeadError::ArithmeticOverflow)?;
            if !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&score) {
                return Err(CellHeadError::OutputRangeViolation.into());
            }
            scores.push(score);
        }
        self.finish_output(batch, scores).map_err(Into::into)
    }
}

#[cfg(test)]
#[path = "cell_head_shards_tests.rs"]
mod tests;
