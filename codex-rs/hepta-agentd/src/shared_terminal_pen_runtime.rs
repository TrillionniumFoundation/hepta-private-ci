//! HCSN numeric requests share the actual terminal actor, admission and cache.

use std::fs::File;
use std::sync::Arc;
use std::sync::Weak;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use tokio_util::sync::CancellationToken;

use crate::AgentdState;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;

use super::MAX_TERMINAL_RESIDENT_MODELS;
use super::ResidentModel;
use super::ResidentValue;
use super::SharedTerminalRuntimeOwnerV1;

impl SharedTerminalRuntimeOwnerV1 {
    pub(super) fn store_model(
        &mut self,
        model: ResidentValue,
    ) -> Result<SharedTerminalRuntimeModelV1, Error> {
        self.prune_models();
        if self.models.len() >= MAX_TERMINAL_RESIDENT_MODELS {
            return Err(Error::ModelCapacity);
        }
        let slot = Arc::new(());
        self.models.push(ResidentModel {
            slot: Arc::downgrade(&slot),
            model,
        });
        Ok(SharedTerminalRuntimeModelV1 {
            owner: Arc::clone(&self.identity),
            slot,
        })
    }

    pub(super) fn take_model(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
    ) -> Result<ResidentModel, Error> {
        if !Arc::ptr_eq(&model.owner, &self.identity) {
            return Err(Error::Binding("model runtime owner"));
        }
        let slot = Arc::downgrade(&model.slot);
        let position = self
            .models
            .iter()
            .position(|resident| Weak::ptr_eq(&resident.slot, &slot))
            .ok_or(Error::Binding("model is not resident"))?;
        // Removal precedes every family, permission and numeric check. An error
        // destroys decoded state and bytes even if callers keep cloned handles.
        Ok(self.models.swap_remove(position))
    }

    pub(super) async fn load_pen_phase(
        &mut self,
        manifest: LearningArtifactManifestV2,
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
        let model = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            model = self.replay.load_pen_phase(&self.artifacts, manifest, policy_id, snapshot, payload) => model?,
        };
        Self::require_admission(state, cancellation)?;
        Ok(Reply::Loaded(
            self.store_model(ResidentValue::PenPhase(Box::new(model)))?,
        ))
    }

    pub(super) async fn predict_pen_phase(
        &mut self,
        model: &SharedTerminalRuntimeModelV1,
        points: &[u8; 16],
        state: &AgentdState,
        cancellation: &CancellationToken,
    ) -> Result<Reply, Error> {
        let mut resident = self.take_model(model)?;
        let ResidentValue::PenPhase(pen) = &mut resident.model else {
            return Err(Error::Binding("model family"));
        };
        let prediction = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err(Error::NotReady),
            prediction = self.replay.predict_pen_phase(pen, &self.artifacts, points) => prediction?,
        };
        Self::require_admission(state, cancellation)?;
        self.models.push(resident);
        Ok(Reply::PenPhasePrediction(prediction))
    }
}
