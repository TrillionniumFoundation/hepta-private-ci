//! Replay-aware publication, cold reconstruction and bounded read-only prediction.

use std::fs::File;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_intelligence::CellRidgeArtifactPinV2;
use codex_hepta_intelligence::LoadedCellRidgeArtifactV2;
use codex_hepta_intelligence::load_cell_ridge_artifact_v2;
use codex_hepta_intelligence::publish_cell_ridge_artifact_v2;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdSharedReplayHostV1;
use crate::NumericObservationRidgeProfileV1;
use crate::SharedRidgeCandidateV1;
use crate::SharedRidgeCellErrorV1;
use crate::SignedDecisionReplayBindingV1;
use crate::shared_ridge_cell::validate_initial_parent;
use crate::shared_ridge_source::SharedRidgeSourceV1;

/// Retained expected metadata is untrusted at cold load. Current Memory bytes,
/// exact frozen Ledger records, row production and the signed artifact owner
/// must independently reproduce all of it. No cached grant is accepted here.
/// The bounded restore envelope persists these claims and original publication
/// identity. Restoration still reconstructs and checks all actual owners; no
/// current grant or permission is restored from serialized metadata.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SharedRidgeRestorePinV1 {
    pub policy_id: Sha256Digest,
    pub dataset: DatasetSnapshotReceiptV3,
    pub profile: NumericObservationRidgeProfileV1,
    pub relations: Vec<SignedDecisionReplayBindingV1>,
    pub definition: CellDefinitionV1,
    pub artifact: CellRidgeArtifactPinV2,
}

impl SharedRidgeCandidateV1 {
    pub fn restore_pin(&self) -> SharedRidgeRestorePinV1 {
        SharedRidgeRestorePinV1 {
            policy_id: self.source.original.policy_id().clone(),
            dataset: self.source.dataset.clone(),
            profile: self.source.profile.clone(),
            relations: self.source.relations.clone(),
            definition: self.definition.clone(),
            artifact: self.artifact.pin().clone(),
        }
    }
}

/// An error permanently closes this consumer, including errors before inner
/// artifact use. A fresh cold load must repeat all current owner checks.
pub struct LoadedSharedRidgeModelV1 {
    source: SharedRidgeSourceV1,
    loaded: Option<LoadedCellRidgeArtifactV2>,
    artifact_binding: Digest32,
}

impl LoadedSharedRidgeModelV1 {
    pub(crate) fn into_circuit_parts(
        self,
    ) -> Result<(SharedRidgeSourceV1, LoadedCellRidgeArtifactV2, Digest32), SharedRidgeCellErrorV1>
    {
        let loaded = self
            .loaded
            .ok_or(SharedRidgeCellErrorV1::Binding("consumer closed"))?;
        Ok((self.source, loaded, self.artifact_binding))
    }
}

impl AgentdSharedReplayHostV1 {
    pub async fn publish_ridge(
        &self,
        candidate: &SharedRidgeCandidateV1,
        ledger: &LedgerWriter,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, SharedRidgeCellErrorV1> {
        let now = request.now;
        if let Err(source) = self
            .revalidate_ridge_source(&candidate.source, ledger, now)
            .await
        {
            return match candidate.artifact.acknowledged_receipt(owner, &request)? {
                Some(receipt) => Err(
                    SharedRidgeCellErrorV1::PublicationAcknowledgedSourceUnavailable {
                        receipt: Box::new(receipt),
                        source: Box::new(source),
                    },
                ),
                None => Err(source),
            };
        }
        let receipt = publish_cell_ridge_artifact_v2(&candidate.artifact, owner, request)?;
        self.revalidate_ridge_source(&candidate.source, ledger, now)
            .await
            .map_err(
                |source| SharedRidgeCellErrorV1::PublicationAcknowledgedSourceUnavailable {
                    receipt: Box::new(receipt.clone()),
                    source: Box::new(source),
                },
            )?;
        Ok(receipt)
    }

    /// Reconstruct rows without refitting. Exact original owner files and current
    /// Replay are both necessary; a historical publication ACK is insufficient.
    #[allow(
        clippy::too_many_arguments,
        reason = "retain independent owner and file handles"
    )]
    pub async fn load_ridge(
        &self,
        pin: &SharedRidgeRestorePinV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        request: &LearningArtifactPublishRequestV1,
        snapshot: File,
        payload: File,
        now: u64,
    ) -> Result<LoadedSharedRidgeModelV1, SharedRidgeCellErrorV1> {
        let prepared = self
            .prepare_ridge(
                &pin.policy_id,
                ledger,
                &pin.dataset,
                pin.profile.clone(),
                pin.relations.clone(),
                now,
            )
            .await?;
        let expected = prepared.input_binding(&pin.definition)?;
        let numerical = &pin.artifact.numerical;
        let update = &numerical.update;
        validate_initial_parent(
            &prepared.prior,
            &pin.profile,
            &numerical.parent_manifest,
            now,
        )?;
        if pin.artifact.row_sources != prepared.source.row_sources
            || numerical.definition_digest != expected.definition_digest
            || numerical.normalization_digest != expected.normalization_digest
            || numerical.encoder_digest != prepared.prior.encoder_digest()
            || numerical.parent_head_digest != prepared.prior.head_digest()
            || update.scope.agent_id.as_str()
                != prepared.source.original.consumer().agent_id().as_str()
            || update.scope.cell_id != pin.definition.cell_id
            || update.base_bundle_digest != pin.definition.bundle_digest
            || update.source_frontier != prepared.source_frontier()
            || update.dataset_digest != expected.dataset_digest
            || update.dataset_bytes != expected.dataset_bytes
            || update.credit_profile_digest != expected.credit_profile_digest
            || update.trainable_parameters != expected.trainable_parameters
            || update.trainable_mask_digest != expected.trainable_mask_digest
        {
            return Err(SharedRidgeCellErrorV1::Binding(
                "cold source/row/Cell binding",
            ));
        }
        let loaded =
            load_cell_ridge_artifact_v2(&pin.artifact, owner, request, snapshot, payload, now)?;
        self.revalidate_ridge_source(&prepared.source, ledger, now)
            .await?;
        Ok(LoadedSharedRidgeModelV1 {
            source: prepared.source,
            loaded: Some(loaded),
            artifact_binding: pin.artifact.compatibility_digest(),
        })
    }

    /// A fixed identity forward followed by the native readout, with current
    /// source checks before and after. Failed postchecks discard the result.
    /// No arbitrary callback or external effect is executed by this interface.
    pub async fn predict_ridge(
        &self,
        model: &mut LoadedSharedRidgeModelV1,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        request_id: StableId,
        features_q24: &[i64],
        now: u64,
    ) -> Result<CellHeadOutputV1, SharedRidgeCellErrorV1> {
        // Take before ANY await. Memory or Ledger failure cannot leave a live
        // inner consumer that a later stale clock or cached receipt could revive.
        let mut loaded = model
            .loaded
            .take()
            .ok_or(SharedRidgeCellErrorV1::Binding("consumer closed"))?;
        self.revalidate_ridge_source(&model.source, ledger, now)
            .await?;
        let result = loaded.with_head(owner, now, |head| {
            let batch = model
                .source
                .profile
                .features_for_head(head, request_id, features_q24)?;
            Ok::<_, SharedRidgeCellErrorV1>(head.evaluate(&batch)?)
        })??;
        self.revalidate_ridge_source(&model.source, ledger, now)
            .await?;
        model.loaded = Some(loaded);
        Ok(result)
    }
}
