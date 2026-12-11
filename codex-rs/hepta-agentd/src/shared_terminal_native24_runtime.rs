//! Native24 uses the real terminal owner, admission and bounded resident cache.

use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use tokio_util::sync::CancellationToken;

use crate::AgentdState;
use crate::HcsnNative24LoadV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;

use super::MAX_TERMINAL_RESIDENT_MODELS;
use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) async fn load_native24(
        &mut self,
        request: HcsnNative24LoadV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        self.prune_models();
        if self.models.len() >= MAX_TERMINAL_RESIDENT_MODELS {
            return Err(Error::ModelCapacity);
        }
        let family = self
            .native24
            .as_ref()
            .ok_or(Error::Binding("native24 family not configured"))?;
        let model = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            model = family.replay.load_native24_cyclic(&self.artifacts, &family.verifier, request) => model?,
        };
        Self::require_admission(state, cancellation)?;
        Ok(Reply::Loaded(
            self.store_model(ResidentValue::Native24(Box::new(model)))?,
        ))
    }

    pub(super) async fn predict_native24(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
        signed: &SignedArtifactSelectionV1,
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let mut resident = self.take_model(model)?;
        let ResidentValue::Native24(native24) = &mut resident.model else {
            return Err(Error::Binding("model family"));
        };
        let family = self
            .native24
            .as_ref()
            .ok_or(Error::Binding("native24 family not configured"))?;
        let prediction = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            prediction = family.replay.predict_native24_cyclic(native24, &self.artifacts, &family.verifier, signed) => prediction?,
        };
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok(Reply::Native24Prediction(Box::new(prediction)))
    }
}
