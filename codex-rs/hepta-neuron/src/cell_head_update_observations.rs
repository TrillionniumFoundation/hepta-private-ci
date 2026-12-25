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
    /// Export the actual normalized sources and retained strict partition. No
    /// replacement groups, persisted matrices or caller row labels are accepted.
    pub(crate) fn source_set_training_material(
        &self,
        binding: &CellActionHeadBindingV1,
        maximum_bytes: usize,
    ) -> Result<(&CellHeadArtifactV1, Vec<u8>), CellExecutionError> {
        use crate::cell_head_source_set_observations::StrictMaterial;
        use crate::cell_head_source_set_observations::strict_context;
        let dual::PlanRef::Legacy(plan) = self.plan else {
            return Err(CellExecutionError::InvalidInput);
        };
        let Some(UpdateStatistics::SourceSet(sources)) = self.statistics else {
            return Err(CellExecutionError::InvalidInput);
        };
        let Some(partition) = &self.source_retention else {
            return Err(CellExecutionError::InvalidInput);
        };
        if self.target_channels != TargetChannels::ActionOnlyOneHot
            || partition.source_count != sources.contributions().len()
            || partition.row_sources.len() != self.data.retention.len()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        sources
            .validate_update_inputs(binding, &self.data.scope, self.parent, &self.data.training)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let mut groups: Vec<_> = sources
            .contributions()
            .iter()
            .map(|source| {
                (
                    source.context_digest().into_array(),
                    source.digest().into_array(),
                    Vec::new(),
                )
            })
            .collect();
        for (row, &index) in self.data.retention.iter().zip(partition.row_sources.iter()) {
            let group = groups
                .get_mut(index as usize)
                .ok_or(CellExecutionError::InvalidInput)?;
            group.2.push((
                row.row_id.into_array(),
                source_retention::row_digest(row)?.into_array(),
            ));
        }
        for (_, _, rows) in &mut groups {
            if rows.is_empty() {
                return Err(CellExecutionError::InvalidInput);
            }
            rows.sort_by_key(|row| row.0);
        }
        let context = strict_context(
            sources.context_digest().into_array(),
            sources.digest().into_array(),
            &groups,
        )?;
        if context != self.bundle {
            return Err(CellExecutionError::InvalidInput);
        }
        let dataset = encode_dataset(
            &data::UpdateDatasetBinding {
                target_channels: TargetChannels::ActionOnlyOneHot,
                domain: "hepta.cell.action-only-onehot.source-retention-dataset.v1",
                context_digest: context,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context,
                statistics: Some(UpdateStatistics::SourceSet(sources)),
            },
            self.data,
            plan,
            self.dataset_bytes as usize,
        )?;
        if dataset.len() as u64 != self.dataset_bytes
            || Digest32::of_bytes(&dataset) != self.dataset_digest
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let material = StrictMaterial {
            profile: crate::CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1.to_owned(),
            dataset: std::str::from_utf8(&dataset).map_err(|_| CellExecutionError::InvalidInput)?,
            sources: sources.observations(),
            groups,
        };
        Ok((self.parent, encode_json(&material, maximum_bytes)?))
    }
}

impl CellHeadUpdateLearnerV1<'_> {
    /// Export bounded raw observations from this learner's actual immutable rows.
    /// The explicit context must equal the context retained at construction.
    /// Dual and moments-backed plans keep their separate owner protocols.
    pub(crate) fn budgeted_training_admission_material(
        &self,
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        maximum_bytes: usize,
    ) -> Result<(&CellHeadArtifactV1, Vec<u8>), CellExecutionError> {
        let dual::PlanRef::Legacy(plan) = self.plan else {
            return Err(CellExecutionError::InvalidInput);
        };
        let (_, original, actual_binding, actual_supervision) =
            self.training_admission_material()?;
        if binding != actual_binding
            || supervision != actual_supervision
            || self.source_retention.is_some()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        if !(1..=1_048_576).contains(&maximum_bytes) || self.dataset_bytes > maximum_bytes as u64 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let context = supervision.context_digest(
            binding,
            &self.data.scope,
            self.parent,
            TargetChannels::ActionOnlyOneHot,
        )?;
        if context != self.bundle {
            return Err(CellExecutionError::InvalidInput);
        }
        let observations = encode_dataset(
            &data::UpdateDatasetBinding {
                target_channels: TargetChannels::ActionOnlyOneHot,
                domain: "hepta.cell.action-only-onehot.update-dataset.v1",
                context_digest: context,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context,
                statistics: None,
            },
            self.data,
            plan,
            self.dataset_bytes as usize,
        )?;
        if observations.len() as u64 != self.dataset_bytes
            || Digest32::of_bytes(&observations) != self.dataset_digest
            || observations.as_slice() != original
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok((self.parent, observations))
    }
}
