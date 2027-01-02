//! Multi-source proposals through the existing bounded retention/replay path.

use super::*;
use crate::CellActionHeadBindingV1;

pub const CELL_HEAD_ACTION_ONLY_SOURCE_SET_UPDATE_PROFILE_V1: &str =
    "cell-head-action-only-onehot-source-set-update-v1";

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Bind a privately constructed source set to its complete original rows
    /// and consumer scope. Source contexts, row ownership and interpretation
    /// remain committed by the set; a union is never relabeled as one source.
    /// Withdrawn rows must be absent from both the set and the raw dataset.
    ///
    /// The existing cold decode, paired retention, exact-request replay and
    /// DENY_ALL result apply. The budget covers the moments solve and retention;
    /// earlier encoding, accumulation, pooling and input validation remain host
    /// costs. The borrowed set and raw rows are outside the internal payload
    /// bound. This does not add source/model-update authority, durable attempt
    /// admission, per-source retention guarantees, adoption or FinalUse.
    pub fn new_for_action_only_source_set(
        binding: &CellActionHeadBindingV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        sources: &'a CellHeadActionOnlySourceSetV1,
    ) -> Result<Self, CellExecutionError> {
        sources
            .validate_update_inputs(binding, &data.scope, parent, &data.training)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let context_digest = Digest32::of_parts(&[
            CELL_HEAD_ACTION_ONLY_SOURCE_SET_UPDATE_PROFILE_V1.as_bytes(),
            sources.context_digest().as_array(),
            sources.digest().as_array(),
        ]);
        Self::build_bound(
            data::UpdateDatasetBinding {
                target_channels: TargetChannels::ActionOnlyOneHot,
                domain: "hepta.cell.action-only-onehot.source-set-update-dataset.v1",
                context_digest,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context_digest,
                statistics: Some(UpdateStatistics::SourceSet(sources)),
            },
            parent,
            data,
            plan,
        )
    }
}
