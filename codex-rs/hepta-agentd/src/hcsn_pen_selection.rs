//! Explicit independently selected HCSNPD01 load/use profile.
//! Selection is checked against the real artifact owner's CURRENT on each use.
//! This is numeric advice, not activation, training or external-effect authority.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactSelectionVerifierV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::SignedArtifactSelectionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

use crate::AgentdSharedReplayHostV1;
use crate::HcsnPenModelErrorV1;
use crate::HcsnPenModelPredictionV1;
use crate::PublishedHcsnPenPhaseModelV1;

pub(crate) struct SelectedHcsnPenPhaseModelV1 {
    model: PublishedHcsnPenPhaseModelV1,
    selection: SignedArtifactSelectionV1,
}

/// Exact independently selected generation used by this numeric prediction.
/// The nested prediction retains DENY_ALL authority.
#[derive(Clone, Debug, PartialEq)]
pub struct SelectedHcsnPenPhasePredictionV1 {
    pub selection_digest: Digest32,
    pub artifact_generation: Generation,
    pub prediction: HcsnPenModelPredictionV1,
}

impl AgentdSharedReplayHostV1 {
    pub(crate) async fn load_selected_pen_phase(
        &self,
        owner: &LearningArtifactOwnerService,
        verifier: &ArtifactSelectionVerifierV1,
        selection: SignedArtifactSelectionV1,
        manifest: LearningArtifactManifestV2,
        policy_id: &Sha256Digest,
        snapshot: File,
        payload: File,
    ) -> Result<SelectedHcsnPenPhaseModelV1, HcsnPenModelErrorV1> {
        if selection.artifact_id != manifest.artifact_id {
            return Err(HcsnPenModelErrorV1::Binding("selected Pen artifact"));
        }
        let model = self
            .load_pen_phase_checked(
                owner,
                manifest,
                policy_id,
                snapshot,
                payload,
                |current, now| {
                    verifier.verify(&selection, current, now)?;
                    Ok(())
                },
            )
            .await?;
        Ok(SelectedHcsnPenPhaseModelV1 { model, selection })
    }

    pub(crate) async fn predict_selected_pen_phase(
        &self,
        selected: &mut SelectedHcsnPenPhaseModelV1,
        owner: &LearningArtifactOwnerService,
        verifier: &ArtifactSelectionVerifierV1,
        points: &[u8; 16],
    ) -> Result<SelectedHcsnPenPhasePredictionV1, HcsnPenModelErrorV1> {
        let mut selection_digest = Digest32::ZERO;
        let selection = &selected.selection;
        let prediction = self
            .predict_pen_phase_checked(&mut selected.model, owner, points, |current, now| {
                let verified = verifier.verify(selection, current, now)?;
                selection_digest = verified.selection_digest();
                Ok(())
            })
            .await?;
        Ok(SelectedHcsnPenPhasePredictionV1 {
            selection_digest,
            artifact_generation: selection.artifact_generation,
            prediction,
        })
    }
}
