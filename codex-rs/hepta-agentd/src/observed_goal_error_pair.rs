//! Compare both candidates from one original observation and one research read.

use codex_hepta_types::Digest32;

use super::feature::ObservedGoalErrorFeatureV1;
use super::model::ObservedGoalErrorModelV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;

/// A descriptive pair of uncalibrated observed-program GoalError estimates.
/// Both features retain the complete model, original observation and their
/// own 1024-dimensional tensors. The selection and head describe admission
/// at the supplied owner time. This result carries no permission to act.
pub struct RegisteredObservedGoalErrorPairV1<'a> {
    features: [ObservedGoalErrorFeatureV1<'a>; 2],
    registry_head: Digest32,
    selection: Digest32,
    admitted_at: u64,
}

impl<'a> RegisteredObservedGoalErrorPairV1<'a> {
    pub(super) fn from_observation(
        model: &'a ObservedGoalErrorModelV1,
        observation: &'a SoftwarePredictionObservationV1,
        registry_head: Digest32,
        selection: Digest32,
        admitted_at: u64,
    ) -> SemanticPredictionResultV1<Self> {
        let [first, second] = observation.activations();
        let features = [
            model.semantic_goal_error_feature_v1(observation, first.candidate_id())?,
            model.semantic_goal_error_feature_v1(observation, second.candidate_id())?,
        ];
        Ok(Self {
            features,
            registry_head,
            selection,
            admitted_at,
        })
    }

    /// The order is the actual producer's order in this observation.
    pub fn features(&self) -> &[ObservedGoalErrorFeatureV1<'a>; 2] {
        &self.features
    }

    pub fn registry_head(&self) -> Digest32 {
        self.registry_head
    }

    pub fn selection_digest(&self) -> Digest32 {
        self.selection
    }

    pub fn admitted_at(&self) -> u64 {
        self.admitted_at
    }

    /// Compare the original finite binary64 values. Q24 rounding is for
    /// encoding only. Numerically equal values, including signed zero, tie.
    pub fn lower_raw_estimate(&self) -> Option<&ObservedGoalErrorFeatureV1<'a>> {
        let [first, second] = &self.features;
        lower_index(first.raw_goal_error(), second.raw_goal_error())
            .map(|index| &self.features[index])
    }
}

// Both inputs have already passed the source-bound feature's finite/range check.
fn lower_index(first: f64, second: f64) -> Option<usize> {
    if first < second {
        Some(0)
    } else if second < first {
        Some(1)
    } else {
        None
    }
}

#[cfg(test)]
#[path = "observed_goal_error_pair_tests.rs"]
mod tests;
