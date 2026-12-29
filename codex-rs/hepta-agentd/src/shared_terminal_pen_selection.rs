//! Selected PenPhase requests use the same native actor and opaque cache slots.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use tokio_util::sync::CancellationToken;

use crate::AgentdState;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;

use super::MAX_TERMINAL_RESIDENT_MODELS;
use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn load_selected_pen_phase(
        &mut self,
        manifest: LearningArtifactManifestV2,
        selection: SignedArtifactSelectionV1,
        policy_id: &Sha256Digest,
        snapshot: File,
        payload: File,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        self.prune_models();
        if self.models.len() >= MAX_TERMINAL_RESIDENT_MODELS {
            return Err(Error::ModelCapacity);
        }
        let verifier = self
            .pen_phase_selector
            .as_ref()
            .ok_or(Error::Binding("Pen selector is not configured"))?;
        let model = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            model = self.replay.load_selected_pen_phase(
                &self.artifacts, verifier, selection, manifest, policy_id, snapshot, payload,
            ) => model?,
        };
        Self::require_admission(state, cancellation)?;
        Ok(Reply::Loaded(self.store_model(
            ResidentValue::SelectedPenPhase(Box::new(model)),
        )?))
    }

    pub(super) async fn predict_selected_pen_phase(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
        points: &[u8; 16],
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        // The same fail-closed slot rule applies to trust, source and numeric
        // failures. Neither a cloned handle nor a legacy request can revive it.
        let mut resident = self.take_model(model)?;
        let ResidentValue::SelectedPenPhase(pen) = &mut resident.model else {
            return Err(Error::Binding("model family"));
        };
        let verifier = self
            .pen_phase_selector
            .as_ref()
            .ok_or(Error::Binding("Pen selector is not configured"))?;
        let prediction = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            prediction = self.replay.predict_selected_pen_phase(
                pen, &self.artifacts, verifier, points,
            ) => prediction?,
        };
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok(Reply::SelectedPenPhasePrediction(prediction))
    }
}
