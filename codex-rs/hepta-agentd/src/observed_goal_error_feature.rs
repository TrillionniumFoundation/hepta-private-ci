//! A new research feature space derived from the complete source-bound model.
//! This is neither the original embedding nor an inference-control receipt.

use codex_hepta_types::Digest32;

use super::model::ObservedGoalErrorModelV1;
use crate::SemanticActivationV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;

const Q24: f64 = (1_u64 << 24) as f64;

/// One raw observed-program GoalError estimate with its original provenance.
///
/// The immutable borrows retain the entire signed FP32 observation and exact
/// model, rather than replacing them with a projection. Construction accepts
/// neither an external score nor an independently supplied tensor. There is
/// deliberately no deserialization or conversion into a Neuron tick/receipt.
///
/// Q24 encoding is nearest with ties away from zero, without clipping. For a
/// raw estimate p in [0, 1], |value_q24 / 2^24 - p| <= 2^-25. This bound concerns
/// encoding only: the estimate remains uncalibrated and confers no confidence,
/// outcome, utility, current source-use, deployment or adoption authority.
pub struct ObservedGoalErrorFeatureV1<'a> {
    model: &'a ObservedGoalErrorModelV1,
    observation: &'a SoftwarePredictionObservationV1,
    activation: &'a SemanticActivationV1,
    raw_goal_error: f64,
    value_q24: i64,
    descriptor_digest: Digest32,
    feature_digest: Digest32,
}

impl<'a> ObservedGoalErrorFeatureV1<'a> {
    pub fn model(&self) -> &'a ObservedGoalErrorModelV1 {
        self.model
    }

    pub fn observation(&self) -> &'a SoftwarePredictionObservationV1 {
        self.observation
    }

    pub fn activation(&self) -> &'a SemanticActivationV1 {
        self.activation
    }

    pub fn raw_goal_error(&self) -> f64 {
        self.raw_goal_error
    }

    pub fn value_q24(&self) -> i64 {
        self.value_q24
    }

    /// Descriptive recipe/model commitment, not a registered model descriptor.
    /// A model generation or parameter change creates a different feature space.
    pub fn descriptor_digest(&self) -> Digest32 {
        self.descriptor_digest
    }

    /// Commits the original source, selected tensor, exact raw bits and encoding.
    /// This commitment does not authenticate a current owner or source-use grant.
    pub fn feature_digest(&self) -> Digest32 {
        self.feature_digest
    }
}

impl ObservedGoalErrorModelV1 {
    /// Derive a bounded scalar in a new target-specific research feature space.
    /// The source-bound scorer validates encoder/base/checkpoint before reading
    /// the named candidate's own complete tensor. All original identities remain
    /// accessible through the retained model and observation.
    pub fn semantic_goal_error_feature_v1<'a>(
        &'a self,
        observation: &'a SoftwarePredictionObservationV1,
        candidate_id: &str,
    ) -> SemanticPredictionResultV1<ObservedGoalErrorFeatureV1<'a>> {
        let raw_goal_error = self.estimate_semantic_candidate_v1(observation, candidate_id)?;
        if !raw_goal_error.is_finite() || !(0.0..=1.0).contains(&raw_goal_error) {
            return Err("finite raw GoalError estimate in [0, 1] required".into());
        }
        let activation = observation
            .activations()
            .iter()
            .find(|activation| activation.candidate_id() == candidate_id)
            .ok_or("GoalError feature candidate absent from its original observation")?;
        let value_q24 = (raw_goal_error * Q24).round() as i64;

        let mut descriptor =
            b"hepta.observed-program-goal-error.scalar-feature.q24.v1\0nearest-ties-away\0"
                .to_vec();
        descriptor.extend_from_slice(self.digest()?.as_array());
        descriptor.extend_from_slice(self.numerical_digest().as_array());
        let descriptor_digest = Digest32::of_bytes(&descriptor);

        let mut feature = b"hepta.observed-program-goal-error.scalar-observation.v1".to_vec();
        feature.extend_from_slice(descriptor_digest.as_array());
        feature.extend_from_slice(observation.source_digest().as_array());
        feature.extend_from_slice(activation.tensor_digest().as_array());
        let candidate = candidate_id.as_bytes();
        feature.extend_from_slice(&(candidate.len() as u64).to_be_bytes());
        feature.extend_from_slice(candidate);
        feature.extend_from_slice(&raw_goal_error.to_bits().to_be_bytes());
        feature.extend_from_slice(&value_q24.to_be_bytes());

        Ok(ObservedGoalErrorFeatureV1 {
            model: self,
            observation,
            activation,
            raw_goal_error,
            value_q24,
            descriptor_digest,
            feature_digest: Digest32::of_bytes(&feature),
        })
    }
}
