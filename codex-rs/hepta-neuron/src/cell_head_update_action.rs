//! Independent dense action-head training context; no fabricated source definition.

use super::*;
use crate::CellActionHeadBindingV1;
use crate::CellScopeV1;

/// Admitted interpretation of the observed source and action/value targets.
/// Digests bind assertions, not teacher truth, consent, fresh tasks or adoption.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellActionHeadTrainingSpecV1 {
    /// The Observe source may be a different Cell from data.scope's Decide head.
    pub source_scope: CellScopeV1,
    pub route_policy_digest: Digest32,
    pub action_semantics_digest: Digest32,
    pub target_recipe_digest: Digest32,
}

impl CellActionHeadTrainingSpecV1 {
    /// Canonical declared context, shared by learner and numerical statistics.
    /// Matching digests do not authenticate teachers, labels or scope authority.
    pub(crate) fn context_digest(
        &self,
        binding: &CellActionHeadBindingV1,
        head_scope: &CellScopeV1,
        parent: &CellHeadArtifactV1,
        channels: TargetChannels,
    ) -> Result<Digest32, CellExecutionError> {
        binding
            .validate_parent(parent)
            .map_err(|_| CellExecutionError::IncompatibleBundle)?;
        if head_scope.cell_id != binding.head_cell_id
            || self.source_scope.principal_digest.is_zero()
            || [
                self.route_policy_digest,
                self.action_semantics_digest,
                self.target_recipe_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let context_domain = match channels {
            TargetChannels::ActionAndValue => "hepta.cell.action-head.training-binding.v1",
            TargetChannels::ActionOnlyOneHot => "hepta.cell.action-only-onehot.training-binding.v1",
        };
        let bytes = serde_json::to_vec(&(
            context_domain,
            binding.binding_digest.into_array(),
            self.source_scope.digest().into_array(),
            head_scope.digest().into_array(),
            self.route_policy_digest.into_array(),
            self.action_semantics_digest.into_array(),
            self.target_recipe_digest.into_array(),
        ))
        .map_err(|_| CellExecutionError::InvalidInput)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

impl<'a> CellHeadUpdateLearnerV1<'a> {
    /// Fit only genuine owner-produced SharedFeatureBatch inputs under a separate
    /// action-head domain. Persisted feature values are not Encoder capabilities.
    /// data.scope names the head's update scope; source_scope names Observe.
    /// This numerical proposal is not admitted by the legacy definition wrapper.
    pub fn new_for_action_head(
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
    ) -> Result<Self, CellExecutionError> {
        Self::build_action_bound(
            binding,
            supervision,
            parent,
            data,
            plan,
            TargetChannels::ActionAndValue,
        )
    }

    /// Only explicit one-hot action targets; no value placeholder or self-label.
    /// Value, uncertainty and threshold parameters stay frozen. Retention still
    /// checks actual paired features and frozen readouts, not only parameters.
    pub fn new_for_action_only(
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
    ) -> Result<Self, CellExecutionError> {
        Self::build_action_bound(
            binding,
            supervision,
            parent,
            data,
            plan,
            TargetChannels::ActionOnlyOneHot,
        )
    }

    fn build_action_bound(
        binding: &CellActionHeadBindingV1,
        supervision: &CellActionHeadTrainingSpecV1,
        parent: &'a CellHeadArtifactV1,
        data: &'a CellHeadUpdateDatasetV1,
        plan: &'a CellHeadUpdatePlanV1,
        channels: TargetChannels,
    ) -> Result<Self, CellExecutionError> {
        let context_digest = supervision.context_digest(binding, &data.scope, parent, channels)?;
        let dataset_domain = match channels {
            TargetChannels::ActionAndValue => "hepta.cell.action-head.update-dataset.v1",
            TargetChannels::ActionOnlyOneHot => "hepta.cell.action-only-onehot.update-dataset.v1",
        };
        let mut learner = Self::build_bound(
            data::UpdateDatasetBinding {
                target_channels: channels,
                domain: dataset_domain,
                context_digest,
                parent_artifact_digest: binding.spec.artifact_digest,
                proposal_base_digest: context_digest,
                statistics: None,
            },
            parent,
            data,
            plan,
        )?;
        learner.action_context = Some((binding.clone(), supervision.clone()));
        Ok(learner)
    }
}
