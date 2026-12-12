//! Explicit moments-backed proposals through the same retention/replay owner.

use super::*;
use crate::CellActionHeadBindingV1;

pub const CELL_HEAD_ACTION_ONLY_STATISTICS_UPDATE_PROFILE_V1: &str =
    "cell-head-action-only-onehot-statistics-update-v1";

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Consume already accumulated/merged action-only moments, checked against
    /// the same parent, interpretation and complete admitted raw training rows.
    /// Raw rows remain required for source binding and retention split checks;
    /// they are not re-accumulated into Gram/RHS. A withdrawn row must be removed
    /// from both the statistics and the admitted dataset before construction.
    ///
    /// This distinct proposal domain preserves the per-row API's identity and
    /// arithmetic. Proposal budgets cover the moments solve and actual retention
    /// evaluations. Earlier encoding, accumulation, merge/subtraction and this
    /// constructor's validation/hashing are outside those budgets and must be
    /// accounted for by the host. No durable owner, admission or consent is added.
    pub fn new_for_action_only_statistics(
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        statistics: &'a CellHeadActionOnlyStatisticsV1,
    ) -> Result<Self, CellExecutionError> {
        statistics
            .validate_update_inputs(binding, supervision, &data.scope, parent, &data.training)
            .map_err(|_| CellExecutionError::InvalidInput)?;
        let context_digest = Digest32::of_parts(&[
            CELL_HEAD_ACTION_ONLY_STATISTICS_UPDATE_PROFILE_V1.as_bytes(),
            statistics.context_digest().as_array(),
            statistics.digest().as_array(),
        ]);
        Self::build_bound(
            data::UpdateDatasetBinding {
                target_channels: TargetChannels::ActionOnlyOneHot,
                domain: "hepta.cell.action-only-onehot.statistics-update-dataset.v1",
                context_digest,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context_digest,
                statistics: Some(UpdateStatistics::Single(statistics)),
            },
            parent,
            data,
            plan,
        )
    }
}
