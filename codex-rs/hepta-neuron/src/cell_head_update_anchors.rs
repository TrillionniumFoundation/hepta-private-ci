//! Parent-output optimization anchors for the existing native update owner.
//! Anchors remain separate from the held-out, two-generation retention set.

use super::CellHeadUpdateDatasetV1;
use super::CellHeadUpdateLearnerV1;
use super::CellHeadUpdatePlanV1;
use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellHeadArtifactV1;
use crate::CellHeadFitSampleV1;
use crate::CellHeadRetentionAnchorV1;
use codex_hepta_types::Digest32;

/// Selects the bounded objective; neither choice confers adoption authority.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum CellHeadUpdateObjectiveV1 {
    Ridge,
    ParentOutputAnchors { anchor_weight: f64 },
}

#[derive(Clone, Copy)]
pub(super) struct ParentAnchors<'a> {
    pub(super) anchor_weight: f64,
    pub(super) rows: &'a [CellHeadRetentionAnchorV1],
}

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Adds the original parent-output objective without changing the existing
    /// dataset/plan literals or ordinary, action-only, and dual constructors.
    /// Borrowed anchor batches must come from their actual parent encoder owner.
    pub fn new_with_objective(
        definition: &CellDefinitionV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        objective: CellHeadUpdateObjectiveV1,
        anchors: &'a [CellHeadRetentionAnchorV1],
    ) -> Result<Self, CellExecutionError> {
        let anchor_weight = match objective {
            CellHeadUpdateObjectiveV1::Ridge => {
                if !anchors.is_empty() {
                    return Err(CellExecutionError::InvalidInput);
                }
                return Self::new(definition, parent, data, plan);
            }
            CellHeadUpdateObjectiveV1::ParentOutputAnchors { anchor_weight } => anchor_weight,
        };
        // This constructor starts only the original ActionAndValue row path.
        // Statistics, action-only and dual paths keep their existing admission.
        let mut learner = Self::new(definition, parent, data, plan)?;
        let head = parent.head();
        if !anchor_weight.is_finite()
            || !(1e-6..=1e6).contains(&anchor_weight)
            || anchors.is_empty()
            || anchors.len() > 256 - data.training.len()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        for (index, anchor) in anchors.iter().enumerate() {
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
                || anchors[..index].iter().any(|row| {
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
        let anchor_binding: Vec<_> = anchors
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
        // Preserve the existing canonical tuple verbatim, including its u128
        // retention limit. A JSON Value round trip could reinterpret a large
        // integer as f64. These fragments are produced only by our serializer;
        // no cold feature batch or caller-supplied JSON is reconstructed.
        let suffix = serde_json::to_vec(&(
            crate::cell_head_retention::CELL_HEAD_RETENTION_PROFILE_V1,
            anchor_weight.to_bits(),
            anchor_binding,
        ))
        .map_err(|_| CellExecutionError::InvalidInput)?;
        let mut bytes = b"[\"hepta.cell.dense-head.update-parent-anchors.v1\",".to_vec();
        bytes.extend_from_slice(&learner.admission_material);
        bytes.push(b',');
        // The serialized three-item suffix starts with '['; its closing ']'
        // closes the original five-item anchored dataset tuple.
        bytes.extend_from_slice(&suffix[1..]);
        if bytes.len() > 1_048_576 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let d = head.input_width() as u64;
        let p = d + 1;
        let k = head.action_width() as u64 + 1;
        let anchor_rows = anchors.len() as u64;
        let solver_payload = 8 * (2 * p * p + 2 * k * p + 4 * p);
        let accumulation_terms = (data.training.len() as u64 + 2 * anchor_rows) * p * (p + k);
        let solver_terms =
            accumulation_terms + k * p + (p * p * p - p) / 6 + (p + k) * p * (2 * p - 1);
        if solver_payload > plan.ridge.maximum_solver_payload_bytes
            || solver_terms > plan.ridge.maximum_solver_multiply_adds
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let combined_rows = data.training.len() as u64 + anchor_rows;
        // Original owned combined-row/target payload bound. Shared features
        // remain borrowed through Arc; this is not an allocator or RSS meter.
        let anchor_payload =
            2 * combined_rows * (std::mem::size_of::<CellHeadFitSampleV1>() as u64 + 8 * k)
                + 4 * (k + 1) * 8;
        learner.parent_anchors = Some(ParentAnchors {
            anchor_weight,
            rows: anchors,
        });
        learner.dataset_digest = Digest32::of_bytes(&bytes);
        learner.dataset_bytes = bytes.len() as u64;
        learner.admission_material = bytes;
        learner.steps = solver_terms
            + (anchor_rows + 2 * data.retention.len() as u64)
                * (head.action_width() as u64 + 2)
                * d;
        learner.working_bytes = 524_288 + solver_payload + anchor_payload;
        Ok(learner)
    }
}

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Compatibility entry for an explicitly supplied action-only objective.
    /// Parent-output anchors remain unsupported on this path. The separate
    /// ordinary objective constructor does not authorize action-only fitting.
    pub fn new_for_action_only_with_objective(
        binding: &crate::CellActionHeadBindingV1,
        supervision: &crate::CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        objective: CellHeadUpdateObjectiveV1,
        anchors: &[CellHeadRetentionAnchorV1],
    ) -> Result<Self, CellExecutionError> {
        // Preserve the original parent/context refusal before considering the
        // objective. The remaining original pre-objective checks also refuse
        // with InvalidInput; no fit, retained state, or owner is created here.
        supervision.context_digest(
            binding,
            &data.scope,
            parent,
            crate::cell_head_ridge::TargetChannels::ActionOnlyOneHot,
        )?;
        if !matches!(objective, CellHeadUpdateObjectiveV1::Ridge) || !anchors.is_empty() {
            return Err(CellExecutionError::InvalidInput);
        }
        Self::new_for_action_only(binding, supervision, parent, data, plan)
    }

    /// The same original refusal for a complete, independently validated
    /// action-only statistics input. A refused objective cannot enter the fit.
    #[allow(clippy::too_many_arguments)]
    pub fn new_for_action_only_statistics_with_objective(
        binding: &crate::CellActionHeadBindingV1,
        supervision: &crate::CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        statistics: &'a crate::CellHeadActionOnlyStatisticsV1,
        objective: CellHeadUpdateObjectiveV1,
        anchors: &[CellHeadRetentionAnchorV1],
    ) -> Result<Self, CellExecutionError> {
        statistics
            .validate_update_inputs(binding, supervision, &data.scope, parent, &data.training)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        if !matches!(objective, CellHeadUpdateObjectiveV1::Ridge) || !anchors.is_empty() {
            return Err(CellExecutionError::InvalidInput);
        }
        Self::new_for_action_only_statistics(binding, supervision, parent, data, plan, statistics)
    }
}
