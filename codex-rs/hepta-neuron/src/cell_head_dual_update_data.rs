//! Real borrowed feature inputs and explicit complete source partitions.
use super::CellHeadDualActionMaskV1;
use super::CellHeadDualUpdateLearnerV1;
use super::material;
use crate::CellActionHeadTrainingSpecV1;
use crate::CellExecutionError as E;
use crate::CellHeadArtifactV1;
use crate::CellHeadDualFeatureBindingV1;
use crate::CellHeadUpdateDatasetV1;
use crate::CellHeadUpdatePlanV1;
use crate::cell_head_ridge::TargetChannels;
use crate::cell_head_ridge::validate_samples_for_targets;
use codex_hepta_types::Digest32;

/// Asserted numerical/source interpretation. It confers no source permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualSourceGroupV1 {
    pub supervision: CellActionHeadTrainingSpecV1,
    pub training_rows: Vec<Digest32>,
    pub retention_rows: Vec<Digest32>,
}
impl<'a> CellHeadDualUpdateLearnerV1<'a> {
    /// Construction validates/hashes full rows before proposal timing. The host
    /// must already hold actual source/parent rights and account for this work.
    pub fn new(
        binding: &'a CellHeadDualFeatureBindingV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        groups: &[CellHeadDualSourceGroupV1],
    ) -> Result<Self, E> {
        Self::new_internal(binding, parent, data, plan, groups, None)
    }

    /// Exact constrained editing. Ridge lambda is unused; common parameter,
    /// payload and work bounds still apply. Protected rows guard action margins.
    pub fn new_gated_margin(
        binding: &'a CellHeadDualFeatureBindingV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        groups: &[CellHeadDualSourceGroupV1],
        program: &crate::CellHeadGatedMarginProgramV1,
    ) -> Result<Self, E> {
        Self::new_internal(binding, parent, data, plan, groups, Some(program))
    }

    fn new_internal(
        binding: &'a CellHeadDualFeatureBindingV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        groups: &[CellHeadDualSourceGroupV1],
        program: Option<&crate::CellHeadGatedMarginProgramV1>,
    ) -> Result<Self, E> {
        let head = parent.head();
        let mask = CellHeadDualActionMaskV1::for_head(head)?;
        binding
            .validate_parent(parent)
            .map_err(|_| E::IncompatibleBundle)?;
        if groups.is_empty()
            || groups.len() > 16
            || data.retention.is_empty()
            || data.retention.len() > 256
            || groups.iter().any(|g| {
                g.training_rows.is_empty()
                    || g.training_rows.len() > 256
                    || g.retention_rows.is_empty()
                    || g.retention_rows.len() > 256
            })
        {
            return Err(E::InvalidInput);
        }
        validate_samples_for_targets(head, &data.training, TargetChannels::ActionOnlyOneHot)
            .map_err(|_| E::InvalidInput)?;
        let next = head.generation().next().map_err(|_| E::InvalidInput)?;
        for row in &data.retention {
            let before = &row.parent_features;
            let after = &row.candidate_features;
            if before.encoder_digest() != head.encoder_digest()
                || after.encoder_digest() != head.encoder_digest()
                || before.generation() != head.generation()
                || after.generation() != next
                || before.features_for_cell(head.cell_id()).is_none()
                || after.features_for_cell(head.cell_id()).is_none()
                || before.feature_vector_q24().len() != head.input_width()
                || before.input_digest() != after.input_digest()
                || before.feature_digest() != after.feature_digest()
                || before.feature_vector_q24() != after.feature_vector_q24()
                || !TargetChannels::ActionOnlyOneHot.accepts(head.action_width(), &row.targets_q24)
            {
                return Err(E::InvalidInput);
            }
        }
        let material = material::build(parent, binding, data, plan, groups, program)?;
        let facts = material::validate(&material, parent, binding)?;
        let material_bytes = material::encode(&material, material::MAX_MATERIAL)?;
        let base = material::base_digest(&material)?;
        let dataset = Digest32::of_bytes(&material_bytes);
        let retention_groups = data
            .retention
            .iter()
            .map(|row| {
                let context = facts
                    .coverage
                    .get(&(1, row.row_id.into_array()))
                    .ok_or(E::InvalidInput)?;
                material
                    .groups
                    .binary_search_by_key(context, |g| g.context)
                    .map_err(|_| E::InvalidInput)
            })
            .collect::<Result<_, _>>()?;
        Ok(Self {
            parent,
            binding,
            data,
            plan,
            material,
            material_bytes,
            base,
            dataset,
            mask,
            retention_groups,
            steps: facts.steps,
            payload: facts.payload,
            attempt: None,
            artifact: None,
        })
    }
}
