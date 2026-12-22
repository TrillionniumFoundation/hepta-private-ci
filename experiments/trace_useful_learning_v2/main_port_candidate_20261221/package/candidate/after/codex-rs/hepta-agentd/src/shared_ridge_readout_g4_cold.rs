//! Current three-scope evidence for a published g4, without a live Version.
//! These loaded bytes are a candidate, not an installed g3 or g4 capability.
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV4;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_intelligence::LoadedCellRidgeReadoutArtifactV4;
use codex_hepta_intelligence::load_cell_ridge_readout_artifact_v4;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::StableId;
use std::fs::File;
use super::CurrentG4SourceEvidenceV1;
use super::RidgeG4InputOriginV1;
use crate::DescendantRidgeReplayHostV2;
use crate::FixedAnchorRidgeStateV1;
use crate::LoadedSharedRidgeReadoutCandidateV3;
use crate::RidgeReadoutErrorV1;
use crate::RidgeReadoutPublicationErrorV4 as Error;
use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeSourceBatchV2;
use crate::shared_ridge_readout::describe_g4_target;

pub struct LoadedSharedRidgeReadoutCandidateV4 {
    ancestor: Option<LoadedSharedRidgeReadoutCandidateV3>,
    evidence: Option<CurrentG4SourceEvidenceV1>,
    loaded: Option<LoadedCellRidgeReadoutArtifactV4>,
    pin: CellRidgeReadoutArtifactPinV4,
}
impl LoadedSharedRidgeReadoutCandidateV4 {
    pub(crate) fn original_parent(&self) -> Result<&crate::CurrentPublishedRidgeParent, Error> {
        if self.loaded.is_none() || self.evidence.is_none() {
            return Err(RidgeReadoutErrorV1::Closed.into());
        }
        self.ancestor.as_ref().and_then(|ancestor| ancestor.parent.as_ref())
            .ok_or_else(|| RidgeReadoutErrorV1::Closed.into())
    }
    /// Historical descriptor only; it grants no source reads or installation.
    pub fn pin(&self) -> &CellRidgeReadoutArtifactPinV4 { &self.pin }
    pub fn manifest(&self) -> Result<&ValidatedArtifactManifestV2, Error> {
        Ok(self.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?.manifest())
    }
}

fn require_binding(
    pin: &CellRidgeReadoutArtifactPinV4, ancestor: &LoadedSharedRidgeReadoutCandidateV3,
    head: &CellHeadV1, evidence: &CurrentG4SourceEvidenceV1,
) -> Result<(), Error> {
    let parent = ancestor.parent.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
    let loaded = ancestor.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
    let summary = &evidence.summary;
    let snapshot = evidence.snapshot()?;
    let statistics = &snapshot.statistics;
    let (digest, bytes) = statistics.snapshot_binding().map_err(SharedRidgeCellErrorV1::from)?;
    let target = describe_g4_target(pin.provenance.native_namespace_digest,
        pin.provenance.predecessor_active_binding_digest, ancestor, head)?;
    let rows = CellRidgeRowSourcesV1::new(summary.numerical_snapshot_digest,
        summary.training_closure_frontier, summary.source_dataset_digests.clone())?;
    if pin.predecessor_pin != ancestor.pin || &pin.predecessor_manifest != loaded.manifest()
        || &pin.predecessor_head != head || target != evidence.target
        || pin.predecessor_pin.anchor_head != snapshot.anchor
        || pin.numerical_contract_digest != statistics.contract().digest().map_err(SharedRidgeCellErrorV1::from)?
        || pin.numerical_snapshot_digest != digest || pin.numerical_snapshot_bytes != bytes
        || pin.regularization_q24 != parent.source.profile.regularization_q24()
        || pin.provenance.target_digest != summary.target_digest || target.digest() != summary.target_digest
        || pin.provenance.original_member_index_digest != summary.original_member_index_digest
        || pin.provenance.inherited_g3_training_closure != summary.inherited_g3_training_closure
        || pin.provenance.training_closure_frontier != summary.training_closure_frontier
        || pin.provenance.normalization_digest != parent.source.profile.normalization_digest()
        || pin.provenance.rows != rows
    { return Err(RidgeReadoutErrorV1::Binding("g4 cold numerical/source/ancestor binding").into()); }
    Ok(())
}

impl DescendantRidgeReplayHostV2 {
    #[allow(clippy::too_many_arguments, reason = "original publication, current evidence and independent owners")]
    pub(super) async fn load_published_readout_g4(
        &self, mut ancestor: LoadedSharedRidgeReadoutCandidateV3, original: FixedAnchorRidgeStateV1,
        batches: &[SharedRidgeSourceBatchV2], pin: &CellRidgeReadoutArtifactPinV4,
        ledger: &LedgerWriter, owner: &LearningArtifactOwnerService, request: &LearningArtifactPublishRequestV1,
        snapshot: File, payload: File, now: u64,
    ) -> Result<LoadedSharedRidgeReadoutCandidateV4, Error> {
        let head = self.revalidate_loaded_readout_candidate_v3(&mut ancestor, ledger, owner, now).await?;
        let target = describe_g4_target(pin.provenance.native_namespace_digest,
            pin.provenance.predecessor_active_binding_digest, &ancestor, &head)?;
        let evidence = CurrentG4SourceEvidenceV1::collect(
            &mut ancestor, self, &target, RidgeG4InputOriginV1::Pending(Box::new(original)),
            &[], batches, ledger, owner, now,
        ).await?;
        require_binding(pin, &ancestor, &head, &evidence)?;
        let loaded = load_cell_ridge_readout_artifact_v4(pin, owner, request, snapshot, payload, now)?;
        let mut model = LoadedSharedRidgeReadoutCandidateV4 {
            ancestor: Some(ancestor), evidence: Some(evidence), loaded: Some(loaded), pin: pin.clone(),
        };
        self.revalidate_loaded_readout_candidate_v4(&mut model, ledger, owner, now).await?;
        Ok(model)
    }

    /// Reconstruct actual current sources. A historical native namespace claim
    /// is not promoted to a Version or used to open a registered runtime slot.
    pub async fn revalidate_loaded_readout_candidate_v4(
        &self, model: &mut LoadedSharedRidgeReadoutCandidateV4, ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<CellHeadV1, Error> {
        let (Some(mut ancestor), Some(mut evidence), Some(mut loaded)) =
            (model.ancestor.take(), model.evidence.take(), model.loaded.take())
        else { return Err(RidgeReadoutErrorV1::Closed.into()); };
        let head3 = self.revalidate_loaded_readout_candidate_v3(&mut ancestor, ledger, owner, now).await?;
        let (target, original, batches) = evidence.take_reconstruction(self.original.ridge_memory_owner())?;
        let fresh = CurrentG4SourceEvidenceV1::collect(
            &mut ancestor, self, &target, RidgeG4InputOriginV1::Pending(original),
            &[], &batches, ledger, owner, now,
        ).await?;
        if fresh.summary != evidence.summary {
            return Err(RidgeReadoutErrorV1::Binding("g4 current source evidence changed").into());
        }
        require_binding(&model.pin, &ancestor, &head3, &fresh)?;
        let head = loaded.with_head(owner, now, CellHeadV1::clone)?;
        let after = self.revalidate_loaded_readout_candidate_v3(&mut ancestor, ledger, owner, now).await?;
        if after != head3 { return Err(RidgeReadoutErrorV1::Binding("g4 current g3 changed").into()); }
        let mut fresh = fresh;
        let (target, original, batches) = fresh.take_reconstruction(self.original.ridge_memory_owner())?;
        let after_evidence = CurrentG4SourceEvidenceV1::collect(
            &mut ancestor, self, &target, RidgeG4InputOriginV1::Pending(original),
            &[], &batches, ledger, owner, now,
        ).await?;
        if after_evidence.summary != fresh.summary {
            return Err(RidgeReadoutErrorV1::Binding("g4 source postcheck changed").into());
        }
        require_binding(&model.pin, &ancestor, &after, &after_evidence)?;
        loaded.with_head(owner, now, |_| ())?;
        model.ancestor = Some(ancestor); model.evidence = Some(after_evidence); model.loaded = Some(loaded);
        Ok(head)
    }

    /// Actual candidate forward with current before/after checks; no journal,
    /// installation, epoch or historical runtime capability is reconstructed.
    pub async fn predict_descendant_readout_candidate_v4(
        &self, model: &mut LoadedSharedRidgeReadoutCandidateV4, ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService, request_id: StableId, features_q24: &[i64], now: u64,
    ) -> Result<CellHeadOutputV1, Error> {
        // Hold the entire consumer locally across all awaits so even a later
        // cancellation after a successful helper cannot leave it live.
        let mut local = LoadedSharedRidgeReadoutCandidateV4 {
            ancestor: model.ancestor.take(), evidence: model.evidence.take(), loaded: model.loaded.take(), pin: model.pin.clone(),
        };
        self.revalidate_loaded_readout_candidate_v4(&mut local, ledger, owner, now).await?;
        let parent = local.ancestor.as_ref().and_then(|a| a.parent.as_ref()).ok_or(RidgeReadoutErrorV1::Closed)?;
        let output = local.loaded.as_mut().ok_or(RidgeReadoutErrorV1::Closed)?.with_head(owner, now, |head| {
            let features = parent.source.profile.features_for_head(head, request_id, features_q24)?;
            Ok::<_, SharedRidgeCellErrorV1>(head.evaluate(&features)?)
        })??;
        self.revalidate_loaded_readout_candidate_v4(&mut local, ledger, owner, now).await?;
        model.ancestor = local.ancestor; model.evidence = local.evidence; model.loaded = local.loaded;
        Ok(output)
    }
}
