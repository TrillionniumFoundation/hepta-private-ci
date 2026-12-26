//! Immutable input and plan binding for the dense Cell update adapter.

use super::*;
use crate::CellDefinitionV1;
use crate::CellHeadFitSampleV1;
use crate::CellHeadRetentionAnchorV1;
use crate::CellHeadRidgePlanV1;
use crate::CellScopeV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::SharedFeatureBatchV1;
use crate::canonical_shared_encoder_space_digest_v1;
use crate::cell_head_ridge::validate_samples_for_targets;

/// Both batches must be produced by their actual shared Encoder owners. They
/// carry equal inputs/features and adjacent generations; no batch is relabeled.
#[derive(Clone, Debug)]
pub struct CellHeadRetentionSampleV1 {
    pub row_id: Digest32,
    pub source_digest: Digest32,
    pub parent_features: SharedFeatureBatchV1,
    pub candidate_features: SharedFeatureBatchV1,
    pub targets_q24: Vec<i64>,
}

#[derive(Clone, Debug)]
pub struct CellHeadUpdateDatasetV1 {
    pub scope: CellScopeV1,
    pub source_frontier: Digest32,
    pub source_receipt_digest: Digest32,
    pub credit_profile_digest: Digest32,
    pub training: Vec<CellHeadFitSampleV1>,
    /// Optimization inputs; never eligible as retention holdout rows.
    pub anchors: Vec<CellHeadRetentionAnchorV1>,
    pub retention: Vec<CellHeadRetentionSampleV1>,
}

/// Selects the bounded objective; neither choice confers adoption authority.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum CellHeadUpdateObjectiveV1 {
    Ridge,
    ParentOutputAnchors { anchor_weight: f64 },
}

#[derive(Clone, Debug, PartialEq)]
pub struct CellHeadUpdatePlanV1 {
    pub objective: CellHeadUpdateObjectiveV1,
    pub ridge: CellHeadRidgePlanV1,
    /// Sum over this declared retention set; does not cover unknown tasks.
    /// Originally correct canonical action choices must also remain correct.
    pub maximum_retention_error_increase_q48: u128,
    pub maximum_retention_output_delta_q24: u64,
}

pub(super) struct UpdateDatasetBinding<'a> {
    pub target_channels: TargetChannels,
    pub domain: &'static str,
    pub context_digest: Digest32,
    pub parent_artifact_digest: Digest32,
    pub proposal_base_digest: Digest32,
    pub statistics: Option<UpdateStatistics<'a>>,
}

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Construction validates/hashes borrowed input before proposal timing. The
    /// host must budget this work and its immutable input storage separately.
    pub fn new(
        definition: &CellDefinitionV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
    ) -> Result<Self, CellExecutionError> {
        let definition_digest = definition.semantic_digest()?;
        let head = parent.head();
        head.generation()
            .next()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let runtime = &definition.runtime;
        let parent_bytes = parent
            .to_bytes()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        if definition.cell_id != *head.cell_id()
            || runtime.head_digest != head.head_digest()
            || runtime.weights_digest != Digest32::of_bytes(&parent_bytes)
            || canonical_shared_encoder_space_digest_v1(runtime)
                .map_err(|_| CellExecutionError::IncompatibleBundle)?
                != head.encoder_digest()
            || runtime.generation != head.generation()
            || runtime.input_feature_dimension != head.input_width()
        {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        Self::build_bound(
            UpdateDatasetBinding {
                target_channels: TargetChannels::ActionAndValue,
                domain: "hepta.cell.dense-head.update-dataset.v1",
                context_digest: definition_digest,
                parent_artifact_digest: Digest32::of_bytes(&parent_bytes),
                proposal_base_digest: definition.bundle_digest,
                statistics: None,
            },
            parent,
            data,
            plan,
        )
    }

    pub(super) fn build_bound(
        binding: UpdateDatasetBinding<'a>,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
    ) -> Result<Self, CellExecutionError> {
        let head = parent.head();
        let channels = binding.target_channels;
        head.generation()
            .next()
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let ridge = &plan.ridge;
        if head.input_width() > 64
            || !ridge.ridge.is_finite()
            || ridge.ridge <= 0.0
            || ridge.ridge > 1e6
            || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&ridge.maximum_parameter_delta_q24)
            || ridge.maximum_solver_payload_bytes == 0
            || ridge.maximum_solver_multiply_adds == 0
            || plan.maximum_retention_output_delta_q24 > 2 * MAX_CELL_HEAD_Q24_V1 as u64
            || data.scope.cell_id != *head.cell_id()
            || data.scope.principal_digest.is_zero()
            || [
                data.source_frontier,
                data.source_receipt_digest,
                data.credit_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
            || data.retention.is_empty()
            || data.retention.len() > 256
        {
            return Err(CellExecutionError::InvalidInput);
        }
        validate_samples_for_targets(head, &data.training, channels)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        match plan.objective {
            CellHeadUpdateObjectiveV1::Ridge => {
                if !data.anchors.is_empty() {
                    return Err(CellExecutionError::InvalidInput);
                }
            }
            CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight } => {
                if channels != TargetChannels::ActionAndValue
                    || binding.statistics.is_some()
                    || !anchor_weight.is_finite()
                    || !(1e-6..=1e6).contains(&anchor_weight)
                    || data.anchors.is_empty()
                    || data.anchors.len() > 256 - data.training.len()
                {
                    return Err(CellExecutionError::InvalidInput);
                }
            }
        }
        for (index, anchor) in data.anchors.iter().enumerate() {
            let features = &anchor.features;
            if anchor.row_id.is_zero()
                || anchor.source_digest.is_zero()
                || features.encoder_digest() != head.encoder_digest()
                || features.generation() != head.generation()
                || features
                    .features_for_cell(head.cell_id())
                    .is_none_or(|values| values.len() != head.input_width())
                || data.training.iter().any(|row| {
                    row.row_id == anchor.row_id
                        || row.features.input_digest() == features.input_digest()
                })
                || data.anchors[..index].iter().any(|row| {
                    row.row_id == anchor.row_id
                        || row.features.input_digest() == features.input_digest()
                })
                || data.retention.iter().any(|row| {
                    row.row_id == anchor.row_id
                        || row.parent_features.input_digest() == features.input_digest()
                })
            {
                return Err(CellExecutionError::InvalidInput);
            }
        }
        validate_retention(parent, data, channels)?;
        let d = head.input_width() as u64;
        let p = d + 1;
        let k = channels.count(head.action_width()) as u64;
        // Keep the existing CellUpdatePort scalar-parameter limit intact.
        if p * k > 1024 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let mut parameters = Vec::new();
        for row in 0..k {
            for column in 0..d {
                parameters.push(
                    StableId::new(format!("head:row:{row}:weight:{column}"))
                        .map_err(|_| CellExecutionError::InvalidInput)?,
                );
            }
            parameters.push(
                StableId::new(format!("head:row:{row}:bias"))
                    .map_err(|_| CellExecutionError::InvalidInput)?,
            );
        }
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
        let anchors: Vec<_> = data
            .anchors
            .iter()
            .map(|row| {
                (
                    row.row_id.into_array(),
                    row.source_digest.into_array(),
                    row.features.encoder_digest().into_array(),
                    row.features.generation().get(),
                    row.features.input_digest().into_array(),
                    row.features.feature_digest().into_array(),
                    row.features.feature_vector_q24(),
                )
            })
            .collect();
        let dataset_binding = (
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
        );
        let bytes = match plan.objective {
            // Preserve the existing identity when there are no optimization anchors.
            CellHeadUpdateObjectiveV1::Ridge => serde_json::to_vec(&dataset_binding),
            CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight } => {
                serde_json::to_vec(&(
                    "hepta.cell.dense-head.update-parent-anchors.v1",
                    dataset_binding,
                    crate::cell_head_retention::CELL_HEAD_RETENTION_PROFILE_V1,
                    anchor_weight.to_bits(),
                    anchors,
                ))
            }
        }
        .map_err(|_| CellExecutionError::InvalidInput)?;
        if bytes.len() > 1_048_576 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let solver_payload = 8 * (2 * p * p + 2 * k * p + 4 * p);
        // Moments accumulation/merge preceded construction and is outside this
        // proposal's cost. Row validation/hashing still occurs at construction.
        let anchor_rows = data.anchors.len() as u64;
        let accumulation_terms = if binding.statistics.is_some() {
            0
        } else {
            (data.training.len() as u64 + 2 * anchor_rows) * p * (p + k)
        };
        let solver_terms =
            accumulation_terms + k * p + (p * p * p - p) / 6 + (p + k) * p * (2 * p - 1);
        if solver_payload > ridge.maximum_solver_payload_bytes
            || solver_terms > ridge.maximum_solver_multiply_adds
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let combined_rows = data.training.len() as u64 + anchor_rows;
        // Retained fitting owns a combined row vector and copied targets. Vec
        // growth can reserve up to twice the combined row/target count. Shared
        // feature words remain borrowed through Arc. Row layout is local to
        // this platform; allocator/RSS and caller-owned inputs are excluded.
        let anchor_payload = if anchor_rows == 0 {
            0
        } else {
            2 * combined_rows * (std::mem::size_of::<CellHeadFitSampleV1>() as u64 + 8 * k)
                + 4 * (k + 1) * 8
        };
        Ok(Self {
            parent,
            data,
            plan: super::dual::PlanRef::Legacy(plan),
            target_channels: channels,
            statistics: binding.statistics,
            source_retention: None,
            bundle: binding.proposal_base_digest,
            dataset_digest: Digest32::of_bytes(&bytes),
            dataset_bytes: bytes.len() as u64,
            admission_material: bytes,
            action_context: None,
            parameters,
            // Full inference still computes both frozen readouts in ActionOnly.
            steps: solver_terms
                + (anchor_rows + 2 * data.retention.len() as u64)
                    * (head.action_width() as u64 + 2)
                    * d,
            working_bytes: 524_288 + solver_payload + anchor_payload,
            attempt: None,
            artifact: None,
            dual_fit: None,
        })
    }
}

pub(super) fn validate_retention(
    parent: &CellHeadArtifactV1,
    data: &CellHeadUpdateDatasetV1,
    channels: TargetChannels,
) -> Result<(), CellExecutionError> {
    let head = parent.head();
    let next = head
        .generation()
        .next()
        .map_err(|_| CellExecutionError::InvalidInput)?;
    for (index, row) in data.retention.iter().enumerate() {
        let before = &row.parent_features;
        let after = &row.candidate_features;
        if row.row_id.is_zero()
            || row.source_digest.is_zero()
            || before.encoder_digest() != head.encoder_digest()
            || after.encoder_digest() != head.encoder_digest()
            || before.generation() != head.generation()
            || after.generation() != next
            || before.features_for_cell(head.cell_id()).is_none()
            || after.features_for_cell(head.cell_id()).is_none()
            || before.feature_vector_q24().len() != head.input_width()
            || before.input_digest() != after.input_digest()
            || before.feature_digest() != after.feature_digest()
            || before.feature_vector_q24() != after.feature_vector_q24()
            || !channels.accepts(head.action_width(), &row.targets_q24)
            || data.training.iter().any(|s| {
                s.row_id == row.row_id || s.features.input_digest() == before.input_digest()
            })
            || data.retention[..index].iter().any(|s| {
                s.row_id == row.row_id || s.parent_features.input_digest() == before.input_digest()
            })
        {
            return Err(CellExecutionError::InvalidInput);
        }
    }
    Ok(())
}
