//! Explicit semantic source attachment for first-generation policy distillation.
//! The later environmental outcome is not a feature or a target in this recipe.
//! A selected learned head's replacement utility cannot masquerade as raw PRED.

use codex_hepta_types::Digest32;

use crate::AgentdCellLearningObservationV1;
use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;
use crate::descriptive_calibrated_request_from_bytes_v1;

pub struct AgentdSemanticCellLearningExampleV1 {
    observation: AgentdCellLearningObservationV1,
    prediction: SoftwarePredictionObservationV1,
}

impl AgentdSemanticCellLearningExampleV1 {
    /// The attached complete source was produced by a real pinned subprocess.
    /// Q32 conversion is explicitly nearest with ties upward for nonnegative
    /// probabilities. No future outcome is inspected and no FP32 tensor changes.
    pub fn bind(
        observation: AgentdCellLearningObservationV1,
        prediction: SoftwarePredictionObservationV1,
    ) -> SemanticPredictionResultV1<Self> {
        let request =
            descriptive_calibrated_request_from_bytes_v1(observation.input().request_bytes())?;
        if prediction.request().request_id != request.decision_id.as_str()
            || request.candidates.len() != 2
            || prediction.source_digest().is_zero()
        {
            return Err(
                "semantic source must describe this original two-candidate policy invocation"
                    .into(),
            );
        }
        for (candidate, activation) in request.candidates.iter().zip(prediction.activations()) {
            let raw = (activation.estimated_success() * 4_294_967_296.0).round() as u64;
            if candidate.candidate_id.as_str() != activation.candidate_id()
                || candidate.support_digest != activation.evidence_digest()
                || candidate.calibrated_confidence.raw() != raw
                || candidate.utility.raw() != raw as i64
            {
                return Err("original policy inputs do not contain these actual raw PRED scores and program identities".into());
            }
        }
        Ok(Self {
            observation,
            prediction,
        })
    }

    pub(crate) fn into_parts(self) -> (AgentdCellLearningObservationV1, Digest32, Vec<u8>) {
        let digest = self.prediction.source_digest();
        (
            self.observation,
            digest,
            self.prediction.source_bytes().to_vec(),
        )
    }
}
