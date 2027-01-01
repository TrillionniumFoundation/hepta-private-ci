//! The existing live actor retains the only registered stopping-head cache.
use super::MAX_TERMINAL_RESIDENT_MODELS;
use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;
use crate::AgentdState;
use crate::PublishedHcsnLatticeModelV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::shared_terminal_clock::SharedTerminalClockV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use std::fs::File;
use tokio_util::sync::CancellationToken;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn load_lattice(
        &mut self,
        manifest: LearningArtifactManifestV2,
        snapshot: File,
        payload: File,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        Self::require_admission(state, cancellation)?;
        self.prune_models();
        if self.models.len() >= MAX_TERMINAL_RESIDENT_MODELS {
            return Err(Error::ModelCapacity);
        }
        let model = PublishedHcsnLatticeModelV1::load(
            &self.artifacts,
            manifest,
            snapshot,
            payload,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        Self::require_admission(state, cancellation)?;
        Ok(Reply::Loaded(
            self.store_model(ResidentValue::Lattice(Box::new(model)))?,
        ))
    }

    pub(super) fn predict_lattice(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
        belief_state: u8,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let mut resident = self.take_model(model)?;
        Self::require_admission(state, cancellation)?;
        let ResidentValue::Lattice(head) = &mut resident.model else {
            return Err(Error::Binding("model family"));
        };
        let prediction = head.predict(
            &self.artifacts,
            belief_state,
            SharedTerminalClockV1::NativeMilliseconds.now()?,
        )?;
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok(Reply::LatticePrediction(prediction))
    }
}
