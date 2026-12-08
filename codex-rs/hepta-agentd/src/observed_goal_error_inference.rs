//! Source-bound research inference for the full signed-FP32 GoalError model.
//! Historical source identity grants no current use or adoption authority.

use super::model::ObservedGoalErrorModelV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use crate::cell_semantic_wire::require_digest;

impl ObservedGoalErrorModelV1 {
    /// Estimate the observed-program GoalError target for one original candidate.
    /// The V1 contract retains all 1024 signed FP32 coordinates and the model's
    /// frozen normalization. The candidate is found inside this observation;
    /// a separately supplied tensor cannot be paired with another source.
    ///
    /// This remains an uncalibrated research estimate, including after cold
    /// recovery. It is not confidence, utility, an independent outcome, or
    /// permission to use a revoked source or adopt the model. Existing owner,
    /// selection, calibration and effect boundaries remain separately required.
    pub fn estimate_semantic_candidate_v1(
        &self,
        observation: &SoftwarePredictionObservationV1,
        candidate_id: &str,
    ) -> SemanticPredictionResultV1<f64> {
        self.validate()?;
        if observation.encoder() != self.encoder()
            || observation.base_digest() != require_digest(&self.base)?
            || observation.checkpoint_digest() != self.original_checkpoint()?
        {
            return Err(
                "research GoalError source differs from the frozen encoder, base or checkpoint"
                    .into(),
            );
        }
        let activation = observation
            .activations()
            .iter()
            .find(|activation| activation.candidate_id() == candidate_id)
            .ok_or("research GoalError candidate absent from its original observation")?;
        self.estimate_goal_error(activation.values())
    }
}
