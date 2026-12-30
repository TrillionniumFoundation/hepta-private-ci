//! Exact loaded identity for an explicitly bound terminal prediction.
//!
//! A pin is a comparison requirement, never selection or publication authority.
//! The caller must obtain its expected identity through its existing independent
//! admission path, rather than trusting a pin derived from an untrusted payload.

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdSharedReplayHostV1;
use super::PublishedSharedTerminalModelV1;
use super::SharedTerminalCandidateV1;
use super::SharedTerminalCellError;
use crate::shared_terminal_clock::SharedTerminalClockV1;

/// Exact immutable training, payload and Replay identities. Equality does not
/// authenticate a selector or authorize a later effect.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedTerminalModelPinV1 {
    pub artifact_id: StableId,
    pub payload: TabularPayloadPinV1,
    pub source_use_digest: Digest32,
}

/// Read-only result from the actual pinned resident model. The prediction keeps
/// its original DENY_ALL authority and does not install a new model generation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedTerminalBoundPredictionV1 {
    pub model: SharedTerminalModelPinV1,
    pub prediction: TabularOperatorPredictionV1,
}

impl SharedTerminalCandidateV1 {
    /// Identity for a separately admitted publication/selection workflow. Merely
    /// obtaining this value does not make the candidate current or selected.
    pub fn model_pin(&self) -> SharedTerminalModelPinV1 {
        let artifact = &self.artifact;
        SharedTerminalModelPinV1 {
            artifact_id: artifact.artifact_id.clone(),
            payload: TabularPayloadPinV1 {
                payload_digest: self.payload_digest,
                artifact_digest: artifact.artifact_digest,
                objective_digest: artifact.objective_digest,
                dataset_digest: artifact.dataset_digest,
                sensor_core_digest: artifact.sensor_core_digest,
                training_profile_digest: artifact.training_profile_digest,
                generation: artifact.generation,
            },
            source_use_digest: self.source_use_digest(),
        }
    }
}

impl AgentdSharedReplayHostV1 {
    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn predict_bound_with_ledger_check<F>(
        &self,
        model: &mut PublishedSharedTerminalModelV1,
        expected: &SharedTerminalModelPinV1,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
        clock: SharedTerminalClockV1,
        check_ledger: F,
    ) -> Result<SharedTerminalBoundPredictionV1, SharedTerminalCellError>
    where
        F: FnMut(&SharedTerminalCandidateV1, u64) -> Result<(), SharedTerminalCellError>,
    {
        let actual = model.candidate.model_pin();
        if actual != *expected {
            model.loaded.close();
            return Err(SharedTerminalCellError::Binding("expected terminal model"));
        }
        let prediction = self
            .predict_with_ledger_check(model, owner, sensor, action, clock, check_ledger)
            .await?;
        Ok(SharedTerminalBoundPredictionV1 {
            model: actual,
            prediction,
        })
    }
}
