//! Exact owner-published predictions after cross-owner admission.
use std::fs::File;
use std::sync::Arc;

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_types::StableId;

use super::CrossOwnerTerminalRecipientPolicyV1;
use super::CrossOwnerTerminalReuseErrorV1;
use super::PreparedCrossOwnerTerminalReuseV1;
use super::validation::compatibility_manifest;
use crate::AgentdSharedReplayHostV1;
use crate::IntuitionPolicyLearningSink;

#[path = "cross_owner_terminal_use.rs"]
mod final_use;

/// Predictions remain DENY_ALL. `predict` is read-only; `consume_prediction`
/// additionally consumes a token from the original recipient FinalUse owner.
pub struct CrossOwnerTerminalPreviewV1 {
    admission: PreparedCrossOwnerTerminalReuseV1,
    model: LoadedTabularOperatorV1,
    cache: Option<RevalidatingCandidate>,
}

impl PreparedCrossOwnerTerminalReuseV1 {
    pub async fn load_preview(
        self,
        snapshot: File,
        payload: File,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
    ) -> Result<CrossOwnerTerminalPreviewV1, CrossOwnerTerminalReuseErrorV1> {
        self.load_preview_with_admission(
            snapshot,
            payload,
            host,
            recipient_policy,
            learning,
            owner,
            &|| Ok(()),
        )
        .await
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn load_preview_with_admission(
        self,
        snapshot: File,
        payload: File,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        admission: &(impl Fn() -> Result<(), CrossOwnerTerminalReuseErrorV1> + Sync),
    ) -> Result<CrossOwnerTerminalPreviewV1, CrossOwnerTerminalReuseErrorV1> {
        let current = self
            .with_current_admission(
                host,
                recipient_policy,
                learning,
                owner,
                admission,
                |current, _now| Ok(current),
            )
            .await?;
        let validated = &self
            .request
            .original_publication
            .admission
            .validated_manifest;
        let pinned = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest: compatibility_manifest(validated),
            },
        )?;
        let artifact = self.request.candidate.artifact();
        if pinned.bytes() != encode_tabular_payload_v1(artifact)? {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "original model payload",
            ));
        }
        let model = LoadedTabularOperatorV1::from_pinned_payload(
            pinned.bytes(),
            &TabularPayloadPinV1 {
                payload_digest: validated.manifest.bytes_digest,
                artifact_digest: artifact.artifact_digest,
                objective_digest: artifact.objective_digest,
                dataset_digest: artifact.dataset_digest,
                sensor_core_digest: artifact.sensor_core_digest,
                training_profile_digest: artifact.training_profile_digest,
                generation: artifact.generation,
            },
        )?;
        let mut cache = RevalidatingCandidate::new(pinned);
        // File reads and decoding can outlive the first view. Refresh after
        // that work, then guard the final bounded load under the real owners.
        self.with_current_admission(
            host,
            recipient_policy,
            learning,
            owner,
            admission,
            |current, now| Ok(cache.with_current(current, now, |_| ())?),
        )
        .await?;
        Ok(CrossOwnerTerminalPreviewV1 {
            admission: self,
            model,
            cache: Some(cache),
        })
    }
}

impl CrossOwnerTerminalPreviewV1 {
    pub fn admission(&self) -> &PreparedCrossOwnerTerminalReuseV1 {
        &self.admission
    }

    pub async fn predict(
        &mut self,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
    ) -> Result<TabularOperatorPredictionV1, CrossOwnerTerminalReuseErrorV1> {
        self.predict_with_admission(
            host,
            recipient_policy,
            learning,
            owner,
            sensor,
            action,
            &|| Ok(()),
        )
        .await
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn predict_with_admission(
        &mut self,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
        admission: &(impl Fn() -> Result<(), CrossOwnerTerminalReuseErrorV1> + Sync),
    ) -> Result<TabularOperatorPredictionV1, CrossOwnerTerminalReuseErrorV1> {
        // Fail closed on cancellation, source withdrawal, expiry or any error:
        // taking the cache before the first await leaves no stale fallback.
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let prediction = self
            .admission
            .with_current_admission(
                host,
                recipient_policy,
                learning,
                owner,
                admission,
                |current, now| {
                    Ok(cache
                        .with_current(current, now, |_| self.model.predict(sensor, action))??)
                },
            )
            .await?;
        if prediction.authority.grants_any() {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding("preview authority"));
        }
        self.cache = Some(cache);
        Ok(prediction)
    }
}
