//! Canonical scalar observations, encoded on demand without storing a learner copy.

use std::io;
use std::io::Write;

use super::*;
use crate::CellActionHeadBindingV1;

/// Check logical/requested growth first and actual retained capacity afterward.
/// Allocator over-allocation and decoder temporaries require separate host bounds.
struct BoundedBytes {
    bytes: Vec<u8>,
    maximum: usize,
    exceeded: bool,
}
impl Write for BoundedBytes {
    fn write(&mut self, input: &[u8]) -> io::Result<usize> {
        let Some(end) = self.bytes.len().checked_add(input.len()) else {
            self.exceeded = true;
            return Err(io::Error::other("bounded observation size"));
        };
        if end > self.maximum {
            self.exceeded = true;
            return Err(io::Error::other("bounded observation size"));
        }
        if end > self.bytes.capacity() {
            let capacity = end
                .max(self.bytes.capacity().saturating_mul(2))
                .min(self.maximum);
            self.bytes.reserve_exact(capacity - self.bytes.len());
            if self.bytes.capacity() > self.maximum {
                self.exceeded = true;
                return Err(io::Error::other("bounded observation capacity"));
            }
        }
        self.bytes.extend_from_slice(input);
        Ok(input.len())
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

pub(crate) fn encode_json<T: serde::Serialize>(
    value: &T,
    maximum: usize,
) -> Result<Vec<u8>, CellExecutionError> {
    let mut writer = BoundedBytes {
        bytes: Vec::new(),
        maximum,
        exceeded: false,
    };
    let result = serde_json::to_writer(&mut writer, value);
    if writer.exceeded {
        return Err(CellExecutionError::CapacityExceeded);
    }
    result.map_err(|_| CellExecutionError::InvalidInput)?;
    Ok(writer.bytes)
}

pub(super) fn encode_dataset(
    binding: &data::UpdateDatasetBinding<'_>,
    data: &CellHeadUpdateDatasetV1,
    plan: &CellHeadUpdatePlanV1,
    maximum_bytes: usize,
) -> Result<Vec<u8>, CellExecutionError> {
    let ridge = &plan.ridge;
    let training: Vec<_> = data
        .training
        .iter()
        .map(|s| {
            (
                s.row_id.into_array(),
                s.source_digest.into_array(),
                s.features.encoder_digest().into_array(),
                s.features.generation().get(),
                s.features.input_digest().into_array(),
                s.features.feature_digest().into_array(),
                s.features.feature_vector_q24(),
                &s.targets_q24,
            )
        })
        .collect();
    let retention: Vec<_> = data
        .retention
        .iter()
        .map(|s| {
            (
                s.row_id.into_array(),
                s.source_digest.into_array(),
                s.parent_features.encoder_digest().into_array(),
                [
                    s.parent_features.generation().get(),
                    s.candidate_features.generation().get(),
                ],
                s.parent_features.input_digest().into_array(),
                s.parent_features.feature_digest().into_array(),
                s.parent_features.feature_vector_q24(),
                &s.targets_q24,
            )
        })
        .collect();
    encode_json(
        &(
            binding.domain,
            binding.context_digest.into_array(),
            binding.parent_artifact_digest.into_array(),
            data.scope.digest().into_array(),
            data.source_frontier.into_array(),
            data.source_receipt_digest.into_array(),
            data.credit_profile_digest.into_array(),
            (
                ridge.ridge.to_bits(),
                ridge.maximum_parameter_delta_q24,
                ridge.maximum_solver_payload_bytes,
                ridge.maximum_solver_multiply_adds,
                plan.maximum_retention_error_increase_q48,
                plan.maximum_retention_output_delta_q24,
            ),
            training,
            retention,
        ),
        maximum_bytes,
    )
}

impl CellHeadUpdateLearnerV1<'_> {
    /// Export actual immutable raw observations under a separate owner budget.
    /// No material or action context is retained in the numerical learner.
    /// Stored bytes cannot recreate private batches, a learner or a live permit.
    pub(crate) fn training_admission_material(
        &self,
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        maximum_bytes: usize,
    ) -> Result<(&CellHeadArtifactV1, Vec<u8>), CellExecutionError> {
        if self.target_channels != TargetChannels::ActionOnlyOneHot
            || self.statistics.is_some()
            || self.source_retention.is_some()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if self.dataset_bytes > maximum_bytes as u64 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let context_digest = supervision.context_digest(
            binding,
            &self.data.scope,
            self.parent,
            TargetChannels::ActionOnlyOneHot,
        )?;
        if context_digest != self.bundle {
            return Err(CellExecutionError::InvalidInput);
        }
        let bytes = encode_dataset(
            &data::UpdateDatasetBinding {
                target_channels: TargetChannels::ActionOnlyOneHot,
                domain: "hepta.cell.action-only-onehot.update-dataset.v1",
                context_digest,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context_digest,
                statistics: None,
            },
            self.data,
            self.plan,
            self.dataset_bytes as usize,
        )?;
        if bytes.len() as u64 != self.dataset_bytes
            || Digest32::of_bytes(&bytes) != self.dataset_digest
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok((self.parent, bytes))
    }
}
