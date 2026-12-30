//! Consume the original recipient's FinalUse token for one bounded prediction.
//!
//! The host owns token issuance, controlled admission, protected time and durable
//! replay state. This adapter neither opens an authority nor creates a grant.

use std::sync::Arc;

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::CrossOwnerTerminalPreviewV1;
use crate::AgentdSharedReplayHostV1;
use crate::CrossOwnerTerminalRecipientPolicyV1;
use crate::CrossOwnerTerminalReuseBindingV1;
use crate::CrossOwnerTerminalReuseErrorV1;
use crate::IntuitionPolicyLearningSink;

impl CrossOwnerTerminalReuseBindingV1 {
    /// Derive exact signing material before the existing relation signers and
    /// FinalUse issuer approve it. The host-provided subject, destination and
    /// scope stay unchanged. This value grants no authority by itself.
    pub fn prediction_final_use_binding(
        &self,
        sensor: &StableId,
        action: &StableId,
    ) -> FinalUseBinding {
        let mut bytes = b"hepta.agentd.cross-owner-terminal-prediction.v1\0".to_vec();
        for value in [self.reuse_id.as_str(), sensor.as_str(), action.as_str()] {
            bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
            bytes.extend_from_slice(value.as_bytes());
        }
        for digest in [
            self.artifact_digest,
            self.payload_digest,
            self.training_dataset_digest,
            self.training_source_use_digest,
            self.recipient_source_use_digest,
            self.manifest_digest,
            self.publication_digest,
            self.artifact_storage_binding,
            self.artifact_trust_digest,
            self.recipient_trust_digest,
            self.qualification_digest,
            self.selection_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        FinalUseBinding {
            request_sha256: Digest32::of_bytes(&bytes).into_array(),
            payload_sha256: self.payload_digest.into_array(),
            ..self.final_use_binding.clone()
        }
    }
}

impl CrossOwnerTerminalPreviewV1 {
    /// Execute the loaded immutable model under the original recipient owner.
    ///
    /// Memory I/O finishes before entering the bounded effect. Current source,
    /// provenance, evaluation, publication and payload checks remain in force.
    /// The consumed token cannot be cloned; its original authority has already
    /// persisted the claim. Failure or cancellation never restores that claim.
    /// The prediction itself remains DENY_ALL and grants no downstream action,
    /// monetary settlement or model promotion.
    #[allow(clippy::too_many_arguments)]
    pub async fn consume_prediction(
        &mut self,
        host: &Arc<AgentdSharedReplayHostV1>,
        recipient_policy: &CrossOwnerTerminalRecipientPolicyV1,
        learning: &Arc<IntuitionPolicyLearningSink>,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
        authority: &FinalUseAuthority,
        token: VerifiedUseToken,
    ) -> Result<TabularOperatorPredictionV1, CrossOwnerTerminalReuseErrorV1> {
        // Take the cache before any fallible work, matching the existing
        // preview path's cancellation and no-stale-fallback behavior.
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        let expected = self
            .admission
            .binding()
            .prediction_final_use_binding(sensor, action);
        if expected != self.admission.binding().final_use_binding {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "prediction FinalUse binding",
            ));
        }
        let prediction = self
            .admission
            .with_current_admission(
                host,
                recipient_policy,
                learning,
                owner,
                &|| Ok(()),
                |current, now| {
                    let result = authority.with_verified_effect(token, &expected, || {
                        cache.with_current(current, now, |_| self.model.predict(sensor, action))
                    })?;
                    Ok(result??)
                },
            )
            .await?;
        if prediction.authority.grants_any() {
            return Err(CrossOwnerTerminalReuseErrorV1::Binding(
                "prediction authority",
            ));
        }
        self.cache = Some(cache);
        Ok(prediction)
    }
}
