//! Partition-invariant Q48 evaluation, including owners with only local columns.
//! Exported values confer no authority and have no network decoding constructor.
//! A transport adapter must independently authenticate the owner and shard bytes.

use std::error::Error as StdError;
use std::fmt;
use std::ops::Range;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::CELL_HEAD_Q24_SCALE;
use super::CellHeadError;
use super::CellHeadHeaderV1;
use super::CellHeadOutputV1;
use super::CellHeadV1;
use super::MAX_CELL_HEAD_Q24_V1;
use crate::SharedFeatureBatchV1;

#[path = "cell_head_feature_shards.rs"]
mod features;
pub use features::CellHeadFeatureSliceV1;
pub use features::CellHeadMergeContextV1;

#[derive(Clone, Debug, Eq, PartialEq)]
struct OwnedHeader {
    cell_id: StableId,
    head: Digest32,
    encoder: Digest32,
    generation: Generation,
    input_width: usize,
    action_width: usize,
    threshold: i64,
}

impl From<CellHeadHeaderV1<'_>> for OwnedHeader {
    fn from(header: CellHeadHeaderV1<'_>) -> Self {
        Self {
            cell_id: header.cell_id.clone(),
            head: header.head_digest,
            encoder: header.encoder_digest,
            generation: header.generation,
            input_width: header.input_width,
            action_width: header.action_width,
            threshold: header.abstain_threshold_q24,
        }
    }
}

impl OwnedHeader {
    fn view(&self) -> CellHeadHeaderV1<'_> {
        CellHeadHeaderV1 {
            cell_id: &self.cell_id,
            head_digest: self.head,
            encoder_digest: self.encoder,
            generation: self.generation,
            input_width: self.input_width,
            action_width: self.action_width,
            abstain_threshold_q24: self.threshold,
        }
    }
}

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

fn binding(header: &CellHeadHeaderV1<'_>, batch: &SharedFeatureBatchV1) -> PartialBinding {
    PartialBinding {
        cell_id: header.cell_id.clone(),
        head: header.head_digest,
        encoder: header.encoder_digest,
        generation: header.generation,
        request_id: batch.request_id().clone(),
        input: batch.input_digest(),
        feature: batch.feature_digest(),
    }
}

/// One immutable, unrounded column contribution, excluding the shared bias.
/// Constructed only by a verified head or a shard exported from that head.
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

/// Owns only the selected row-major columns and immutable metadata. It retains
/// neither a full-head reference nor a bias vector; the full head may be dropped.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadColumnShardV1 {
    header: OwnedHeader,
    columns: Range<usize>,
    weights_q24: Arc<[i64]>,
}

impl CellHeadColumnShardV1 {
    pub fn columns(&self) -> Range<usize> {
        self.columns.clone()
    }
    pub fn weights_q24(&self) -> &[i64] {
        &self.weights_q24
    }

    pub fn evaluate_partial(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellHeadPartialV1, CellHeadPartialErrorV1> {
        let header = self.header.view();
        let features = header.features_for_batch(batch)?;
        validate_columns(&header, &self.columns)?;
        let width = self.columns.end - self.columns.start;
        if self.weights_q24.len() != width * (header.action_width + 2) {
            return Err(CellHeadPartialErrorV1::AccumulatorShape);
        }
        Ok(CellHeadPartialV1 {
            binding: binding(&header, batch),
            columns: self.columns.clone(),
            accumulator_q48: accumulate_rows(
                self.weights_q24.chunks_exact(width),
                &features[self.columns.clone()],
            )?,
        })
    }
}

/// Immutable merge metadata and bias, with no weight matrix. Exporting a plan
/// does not attest to current authorization, remote computation or availability.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadMergePlanV1 {
    header: OwnedHeader,
    bias_q24: Arc<[i64]>,
}

impl CellHeadMergePlanV1 {
    pub fn merge_partials(
        &self,
        batch: &SharedFeatureBatchV1,
        partials: &[CellHeadPartialV1],
    ) -> Result<CellHeadOutputV1, CellHeadPartialErrorV1> {
        let header = self.header.view();
        header.features_for_batch(batch)?;
        merge(&header, &self.bias_q24, &binding(&header, batch), partials)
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

fn validate_columns(
    header: &CellHeadHeaderV1<'_>,
    columns: &Range<usize>,
) -> Result<(), CellHeadPartialErrorV1> {
    if columns.start >= columns.end || columns.end > header.input_width {
        return Err(CellHeadPartialErrorV1::InvalidRange);
    }
    Ok(())
}

fn accumulate_rows<'a>(
    rows: impl Iterator<Item = &'a [i64]>,
    features: &[i64],
) -> Result<Vec<i128>, CellHeadError> {
    rows.map(|row| {
        if row.len() != features.len() {
            return Err(CellHeadError::FeatureWidthMismatch);
        }
        let mut sum = 0_i128;
        for (&weight, &feature) in row.iter().zip(features) {
            let product = i128::from(weight)
                .checked_mul(i128::from(feature))
                .ok_or(CellHeadError::ArithmeticOverflow)?;
            sum = sum
                .checked_add(product)
                .ok_or(CellHeadError::ArithmeticOverflow)?;
        }
        Ok(sum)
    })
    .collect()
}

impl CellHeadV1 {
    /// Copy the selected columns into independent storage. This trusted export
    /// never retains the complete weight allocation inside the returned shard.
    pub fn column_shard(
        &self,
        columns: Range<usize>,
    ) -> Result<CellHeadColumnShardV1, CellHeadPartialErrorV1> {
        let header = self.header();
        validate_columns(&header, &columns)?;
        let weights: Vec<_> = self
            .weights_q24
            .chunks_exact(self.input_width)
            .flat_map(|row| row[columns.clone()].iter().copied())
            .collect();
        Ok(CellHeadColumnShardV1 {
            header: header.into(),
            columns,
            weights_q24: Arc::from(weights.into_boxed_slice()),
        })
    }

    pub fn merge_plan(&self) -> CellHeadMergePlanV1 {
        CellHeadMergePlanV1 {
            header: self.header().into(),
            bias_q24: Arc::clone(&self.bias_q24),
        }
    }

    /// Compute raw dot products after the usual batch checks, without copying
    /// the columns. Use `column_shard` when a worker must outlive the full head.
    pub fn evaluate_partial(
        &self,
        batch: &SharedFeatureBatchV1,
        columns: Range<usize>,
    ) -> Result<CellHeadPartialV1, CellHeadPartialErrorV1> {
        let header = self.header();
        let features = header.features_for_batch(batch)?;
        validate_columns(&header, &columns)?;
        let sums = accumulate_rows(
            self.weights_q24
                .chunks_exact(self.input_width)
                .map(|row| &row[columns.clone()]),
            &features[columns.clone()],
        )?;
        Ok(CellHeadPartialV1 {
            binding: binding(&header, batch),
            columns,
            accumulator_q48: sums,
        })
    }

    /// Merge against this complete head, retaining the original API. The same
    /// arithmetic and canonical output builder also serve `CellHeadMergePlanV1`.
    pub fn merge_partials(
        &self,
        batch: &SharedFeatureBatchV1,
        partials: &[CellHeadPartialV1],
    ) -> Result<CellHeadOutputV1, CellHeadPartialErrorV1> {
        let header = self.header();
        header.features_for_batch(batch)?;
        merge(&header, &self.bias_q24, &binding(&header, batch), partials)
    }
}

fn merge(
    header: &CellHeadHeaderV1<'_>,
    bias: &[i64],
    expected: &PartialBinding,
    partials: &[CellHeadPartialV1],
) -> Result<CellHeadOutputV1, CellHeadPartialErrorV1> {
    if partials.is_empty() || partials.len() > header.input_width {
        return Err(CellHeadPartialErrorV1::MissingCoverage);
    }
    let mut ordered: Vec<_> = partials.iter().collect();
    ordered.sort_by_key(|partial| partial.columns.start);
    let mut next = 0;
    let mut sums = vec![0_i128; header.action_width + 2];
    for partial in ordered {
        if &partial.binding != expected {
            return Err(CellHeadPartialErrorV1::BindingMismatch);
        }
        validate_columns(header, &partial.columns)?;
        if partial.accumulator_q48.len() != sums.len() {
            return Err(CellHeadPartialErrorV1::AccumulatorShape);
        }
        if partial.columns.start < next {
            return Err(CellHeadPartialErrorV1::Overlap);
        }
        if partial.columns.start > next {
            return Err(CellHeadPartialErrorV1::MissingCoverage);
        }
        let bound = (partial.columns.end - partial.columns.start) as i128
            * i128::from(MAX_CELL_HEAD_Q24_V1).pow(2);
        for (sum, &increment) in sums.iter_mut().zip(&partial.accumulator_q48) {
            if !(-bound..=bound).contains(&increment) {
                return Err(CellHeadPartialErrorV1::AccumulatorRange);
            }
            *sum = sum
                .checked_add(increment)
                .ok_or(CellHeadError::ArithmeticOverflow)?;
        }
        next = partial.columns.end;
    }
    if next != header.input_width {
        return Err(CellHeadPartialErrorV1::MissingCoverage);
    }
    let mut scores = Vec::with_capacity(sums.len());
    for (sum, &bias) in sums.into_iter().zip(bias) {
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
    header
        .finish_output(expected.input, expected.feature, scores)
        .map_err(Into::into)
}

#[cfg(test)]
#[path = "cell_head_shards_tests.rs"]
mod tests;
