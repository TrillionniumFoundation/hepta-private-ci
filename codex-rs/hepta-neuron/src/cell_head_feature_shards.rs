//! Trusted local feature exports. A retained whole-feature digest is identity,
//! not proof of arbitrary remotely supplied slice bytes; no decoder is exposed.

use std::ops::Range;
use std::sync::Arc;

use super::CellHeadColumnShardV1;
use super::CellHeadError;
use super::CellHeadHeaderV1;
use super::CellHeadMergePlanV1;
use super::CellHeadOutputV1;
use super::CellHeadPartialErrorV1;
use super::CellHeadPartialV1;
use super::PartialBinding;
use super::accumulate_rows;
use super::binding;
use super::merge;
use super::validate_columns;
use crate::SharedFeatureBatchV1;

/// Metadata from one verified batch, without a feature vector or cell roster.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadMergeContextV1 {
    binding: PartialBinding,
    input_width: usize,
}

impl CellHeadMergeContextV1 {
    fn matches(&self, header: &CellHeadHeaderV1<'_>) -> bool {
        self.input_width == header.input_width
            && &self.binding.cell_id == header.cell_id
            && self.binding.head == header.head_digest
            && self.binding.encoder == header.encoder_digest
            && self.binding.generation == header.generation
    }
}

/// Only one validated Cell's selected feature columns, in independent storage.
/// It retains neither the complete feature allocation nor the original batch.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadFeatureSliceV1 {
    context: CellHeadMergeContextV1,
    columns: Range<usize>,
    features_q24: Arc<[i64]>,
}

impl CellHeadFeatureSliceV1 {
    pub fn columns(&self) -> Range<usize> {
        self.columns.clone()
    }
    pub fn features_q24(&self) -> &[i64] {
        &self.features_q24
    }
}

impl CellHeadColumnShardV1 {
    /// Validate original batch membership and identity before copying exactly
    /// this shard's columns. This export does not create fresh use authority.
    pub fn feature_slice(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellHeadFeatureSliceV1, CellHeadPartialErrorV1> {
        let header = self.header.view();
        let features = header.features_for_batch(batch)?;
        validate_columns(&header, &self.columns)?;
        Ok(CellHeadFeatureSliceV1 {
            context: CellHeadMergeContextV1 {
                binding: binding(&header, batch),
                input_width: header.input_width,
            },
            columns: self.columns.clone(),
            features_q24: Arc::from(features[self.columns.clone()].to_vec().into_boxed_slice()),
        })
    }

    /// Compute with local weights and local features after both full objects
    /// have been dropped. The merge context must still match the emitted part.
    pub fn evaluate_feature_slice(
        &self,
        slice: &CellHeadFeatureSliceV1,
    ) -> Result<CellHeadPartialV1, CellHeadPartialErrorV1> {
        let header = self.header.view();
        if !slice.context.matches(&header) {
            return Err(CellHeadPartialErrorV1::BindingMismatch);
        }
        if slice.columns != self.columns {
            return Err(CellHeadPartialErrorV1::InvalidRange);
        }
        validate_columns(&header, &self.columns)?;
        let width = self.columns.end - self.columns.start;
        if slice.features_q24.len() != width {
            return Err(CellHeadError::FeatureWidthMismatch.into());
        }
        if self.weights_q24.len() != width * (header.action_width + 2) {
            return Err(CellHeadPartialErrorV1::AccumulatorShape);
        }
        Ok(CellHeadPartialV1 {
            binding: slice.context.binding.clone(),
            columns: self.columns.clone(),
            accumulator_q48: accumulate_rows(
                self.weights_q24.chunks_exact(width),
                &slice.features_q24,
            )?,
        })
    }
}

impl CellHeadMergePlanV1 {
    /// Freeze only metadata from the same original checked batch used for the
    /// feature slices. Current authorization remains an upstream owner concern.
    pub fn merge_context(
        &self,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellHeadMergeContextV1, CellHeadPartialErrorV1> {
        let header = self.header.view();
        header.features_for_batch(batch)?;
        Ok(CellHeadMergeContextV1 {
            binding: binding(&header, batch),
            input_width: header.input_width,
        })
    }

    pub fn merge_with_context(
        &self,
        context: &CellHeadMergeContextV1,
        partials: &[CellHeadPartialV1],
    ) -> Result<CellHeadOutputV1, CellHeadPartialErrorV1> {
        let header = self.header.view();
        if !context.matches(&header) {
            return Err(CellHeadPartialErrorV1::BindingMismatch);
        }
        merge(&header, &self.bias_q24, &context.binding, partials)
    }
}

#[cfg(test)]
#[path = "cell_head_feature_shards_tests.rs"]
mod tests;
