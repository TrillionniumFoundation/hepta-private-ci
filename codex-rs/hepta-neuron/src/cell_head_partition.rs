use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;

use super::CELL_HEAD_Q24_SCALE;
use super::CellHeadError;
use super::CellHeadOutputV1;
use super::CellHeadV1;
use super::MAX_CELL_HEAD_Q24_V1;
use super::canonical_cell_head_action_digest_v1;
use crate::SharedFeatureBatchV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadPartitionErrorV1 {
    InvalidPartitionCount(usize),
    IncompleteCoverage,
    Head(CellHeadError),
}

impl From<CellHeadError> for CellHeadPartitionErrorV1 {
    fn from(error: CellHeadError) -> Self {
        Self::Head(error)
    }
}

impl fmt::Display for CellHeadPartitionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for CellHeadPartitionErrorV1 {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::Head(error) => Some(error),
            _ => None,
        }
    }
}

// Constructed and consumed only inside this local evaluation. There is no
// public constructor, serialization, external partial or remote receipt API.
#[derive(Clone)]
struct LocalPartial {
    slot: usize,
    start: usize,
    end: usize,
    sum: i128,
}

impl CellHeadV1 {
    /// Evaluate fixed contiguous column partitions of this same immutable head.
    /// This performs local computation only; it adds no parameters or routing
    /// choices and provides no evidence of remote execution or speed advantage.
    pub fn evaluate_partitioned_local_v1(
        &self,
        batch: &SharedFeatureBatchV1,
        partitions: usize,
    ) -> Result<CellHeadOutputV1, CellHeadPartitionErrorV1> {
        if batch.encoder_digest() != self.encoder_digest {
            return Err(CellHeadError::EncoderBindingMismatch.into());
        }
        if batch.generation() != self.generation {
            return Err(CellHeadError::GenerationMismatch.into());
        }
        let features = batch
            .features_for_cell(&self.cell_id)
            .ok_or(CellHeadError::CellNotInBatch)?;
        if features.len() != self.input_width {
            return Err(CellHeadError::FeatureWidthMismatch.into());
        }
        if !matches!(partitions, 1 | 2 | 4) || partitions > self.input_width {
            return Err(CellHeadPartitionErrorV1::InvalidPartitionCount(partitions));
        }

        let mut scores = Vec::with_capacity(self.action_width + 2);
        for row in 0..self.action_width + 2 {
            let mut partials = Vec::with_capacity(partitions);
            for slot in 0..partitions {
                let start = slot * self.input_width / partitions;
                let end = (slot + 1) * self.input_width / partitions;
                partials.push(accumulate(self, features, row, slot, start, end)?);
            }
            let accumulator = reduce_partials(self.input_width, partitions, &partials)?;
            let raw = accumulator
                .checked_div(CELL_HEAD_Q24_SCALE)
                .ok_or(CellHeadError::ArithmeticOverflow)?;
            let score = i64::try_from(raw).map_err(|_| CellHeadError::ArithmeticOverflow)?;
            if !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(&score) {
                return Err(CellHeadError::OutputRangeViolation.into());
            }
            scores.push(score);
        }

        let value_q24 = scores[self.action_width];
        let uncertainty_q24 = scores[self.action_width + 1];
        if uncertainty_q24 < 0 {
            return Err(CellHeadError::OutputRangeViolation.into());
        }
        let action_logits_q24: Arc<[i64]> =
            Arc::from(scores[..self.action_width].to_vec().into_boxed_slice());
        let abstain = uncertainty_q24 > self.abstain_threshold_q24;
        let action_digest = canonical_cell_head_action_digest_v1(
            &self.header(),
            batch.input_digest(),
            batch.feature_digest(),
            action_logits_q24.as_ref(),
            value_q24,
            uncertainty_q24,
            abstain,
        );
        Ok(CellHeadOutputV1 {
            cell_id: self.cell_id.clone(),
            head_digest: self.head_digest,
            action_digest,
            action_logits_q24,
            value_q24,
            uncertainty_q24,
            abstain,
        })
    }
}

fn accumulate(
    head: &CellHeadV1,
    features: &[i64],
    row: usize,
    slot: usize,
    start: usize,
    end: usize,
) -> Result<LocalPartial, CellHeadError> {
    let mut sum = if slot == 0 {
        i128::from(head.bias_q24[row])
            .checked_mul(CELL_HEAD_Q24_SCALE)
            .ok_or(CellHeadError::ArithmeticOverflow)?
    } else {
        0
    };
    // Validated head/batch bounds give |x|,|w|,|b| <= 2^27 and D <= 4096.
    // Any bias + product prefix is <= 2^51 + D*2^54 < 2^67. Thus grouping
    // cannot hide an original i128 overflow. No partial is rounded or clamped.
    // Different ranges/types require a new proof, not reuse of this contract.
    for (offset, feature) in features[start..end].iter().copied().enumerate() {
        let product = i128::from(feature)
            .checked_mul(i128::from(
                head.weights_q24[row * head.input_width + start + offset],
            ))
            .ok_or(CellHeadError::ArithmeticOverflow)?;
        sum = sum
            .checked_add(product)
            .ok_or(CellHeadError::ArithmeticOverflow)?;
    }
    Ok(LocalPartial {
        slot,
        start,
        end,
        sum,
    })
}

fn reduce_partials(
    width: usize,
    partitions: usize,
    partials: &[LocalPartial],
) -> Result<i128, CellHeadPartitionErrorV1> {
    if partials.len() != partitions || !matches!(partitions, 1 | 2 | 4) || partitions > width {
        return Err(CellHeadPartitionErrorV1::IncompleteCoverage);
    }
    let mut end = 0;
    for (slot, partial) in partials.iter().enumerate() {
        if partial.slot != slot
            || partial.start != end
            || partial.start != slot * width / partitions
            || partial.end != (slot + 1) * width / partitions
            || partial.end <= partial.start
        {
            return Err(CellHeadPartitionErrorV1::IncompleteCoverage);
        }
        end = partial.end;
    }
    if end != width {
        return Err(CellHeadPartitionErrorV1::IncompleteCoverage);
    }
    partials.iter().try_fold(0_i128, |sum, partial| {
        sum.checked_add(partial.sum)
            .ok_or_else(|| CellHeadError::ArithmeticOverflow.into())
    })
}

#[cfg(test)]
#[path = "cell_head_partition_tests.rs"]
mod tests;
