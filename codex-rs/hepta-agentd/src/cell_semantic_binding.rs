//! Causal attachment at the actual canonical predecision boundary.
//! Raw PRED sources remain distinct from any adopted head's replacement utility.

use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_types::Digest32;

use crate::SemanticPredictionResultV1;
use crate::SoftwarePredictionObservationV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct ObservedSemanticSourceV1 {
    pub digest: Digest32,
    pub bytes: Vec<u8>,
    pub raw_pred_utilities: bool,
}

impl SoftwarePredictionObservationV1 {
    pub(crate) fn require_policy_input(
        &self,
        request: &CalibratedDecisionRequestV1,
    ) -> SemanticPredictionResultV1<()> {
        if self.request().request_id != request.decision_id.as_str()
            || request.candidates.len() != 2
            || self.source_digest().is_zero()
        {
            return Err("actual prediction must describe this two-candidate policy input".into());
        }
        for (candidate, activation) in request.candidates.iter().zip(self.activations()) {
            let raw = (activation.estimated_success() * 4_294_967_296.0).round() as u64;
            if candidate.candidate_id.as_str() != activation.candidate_id()
                || candidate.support_digest != activation.evidence_digest()
                || candidate.calibrated_confidence.raw() != raw
            {
                return Err("actual raw PRED score or executable public program changed".into());
            }
        }
        Ok(())
    }

    pub(crate) fn bind_source(
        &self,
        request: &CalibratedDecisionRequestV1,
    ) -> SemanticPredictionResultV1<ObservedSemanticSourceV1> {
        self.require_policy_input(request)?;
        let raw_pred_utilities =
            request
                .candidates
                .iter()
                .zip(self.activations())
                .all(|(candidate, activation)| {
                    candidate.utility.raw()
                        == (activation.estimated_success() * 4_294_967_296.0).round() as i64
                });
        Ok(ObservedSemanticSourceV1 {
            digest: self.source_digest(),
            bytes: self.source_bytes().to_vec(),
            raw_pred_utilities,
        })
    }
}
