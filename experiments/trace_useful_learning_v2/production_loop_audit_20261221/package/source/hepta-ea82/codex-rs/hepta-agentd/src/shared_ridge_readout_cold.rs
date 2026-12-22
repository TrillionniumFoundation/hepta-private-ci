//! Current dual-source reconstruction of an already published g3 candidate.
//! No fit, signing, publication, epoch revival or installation occurs here.
use super::RidgeReadoutErrorV1;
use super::publication::RidgeReadoutPublicationErrorV3 as Error;
use crate::CurrentPublishedRidgeParent;
use crate::DescendantRidgeReplayHostV2;
use crate::PreparedDescendantRidgeInputV2;
use crate::SharedRidgeCellErrorV1;
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV3;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_intelligence::LoadedCellRidgeReadoutArtifactV3;
use codex_hepta_intelligence::load_cell_ridge_readout_artifact_v3;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_types::StableId;
use std::fs::File;

/// Actual candidate bytes plus current, private source obligations. This is not
/// an installed-head pointer or permission to reuse a historical writer epoch.
pub struct LoadedSharedRidgeReadoutCandidateV3 {
    pub(crate) prepared: PreparedDescendantRidgeInputV2,
    pub(crate) parent: Option<CurrentPublishedRidgeParent>,
    pub(crate) loaded: Option<LoadedCellRidgeReadoutArtifactV3>,
    pub(crate) pin: CellRidgeReadoutArtifactPinV3,
}

fn require_cold_binding(
    pin: &CellRidgeReadoutArtifactPinV3,
    input: &PreparedDescendantRidgeInputV2,
    parent: &CurrentPublishedRidgeParent,
) -> Result<(), Error> {
    let summary = input.summary();
    let snapshot = input.snapshot()?;
    let statistics = &snapshot.statistics;
    let (digest, bytes) = statistics
        .snapshot_binding()
        .map_err(SharedRidgeCellErrorV1::from)?;
    let rows = CellRidgeRowSourcesV1::new(
        summary.numerical_snapshot_digest,
        summary.training_closure_frontier,
        summary.source_dataset_digests.clone(),
    )?;
    if pin.anchor_manifest != parent.genesis_manifest
        || pin.predecessor_manifest != parent.manifest
        || pin.anchor_head != snapshot.anchor
        || pin.predecessor_head != parent.head
        || pin.numerical_contract_digest
            != statistics
                .contract()
                .digest()
                .map_err(SharedRidgeCellErrorV1::from)?
        || pin.numerical_snapshot_digest != digest
        || pin.numerical_snapshot_bytes != bytes
        || pin.regularization_q24 != parent.source.profile.regularization_q24()
        || pin.provenance.target_digest != summary.target_digest
        || pin.provenance.original_member_index_digest != summary.original_member_index_digest
        || pin.provenance.training_closure_frontier != summary.training_closure_frontier
        || pin.provenance.running_g2_source_frontier != summary.running_g2_source_frontier
        || pin.provenance.normalization_digest != parent.source.profile.normalization_digest()
        || pin.provenance.rows != rows
    {
        return Err(
            RidgeReadoutErrorV1::Binding("cold readout numerical/source/parent binding").into(),
        );
    }
    Ok(())
}

impl DescendantRidgeReplayHostV2 {
    /// Callers first restore the original g2 parent and compile the old/new
    /// grants from retained claims through actual owners, without refitting.
    #[allow(
        clippy::too_many_arguments,
        reason = "original publication files and independent live owners"
    )]
    pub async fn load_descendant_readout_artifact_v3(
        &self,
        mut prepared: PreparedDescendantRidgeInputV2,
        mut parent: CurrentPublishedRidgeParent,
        pin: &CellRidgeReadoutArtifactPinV3,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        request: &LearningArtifactPublishRequestV1,
        snapshot: File,
        payload: File,
        now: u64,
    ) -> Result<LoadedSharedRidgeReadoutCandidateV3, Error> {
        self.revalidate_descendant_ridge_sources_v2(&mut prepared, &mut parent, ledger, owner, now)
            .await?;
        require_cold_binding(pin, &prepared, &parent)?;
        let mut loaded =
            load_cell_ridge_readout_artifact_v3(pin, owner, request, snapshot, payload, now)?;
        self.revalidate_descendant_ridge_sources_v2(&mut prepared, &mut parent, ledger, owner, now)
            .await?;
        require_cold_binding(pin, &prepared, &parent)?;
        loaded.with_head(owner, now, |_| ())?;
        Ok(LoadedSharedRidgeReadoutCandidateV3 {
            prepared,
            parent: Some(parent),
            loaded: Some(loaded),
            pin: pin.clone(),
        })
    }

    /// Read-only evaluation of a candidate. Same-model live source checks do
    /// not install the candidate or revive its historical capture epoch.
    #[allow(
        clippy::too_many_arguments,
        reason = "native candidate input and current source/artifact owners"
    )]
    pub async fn predict_descendant_readout_candidate_v3(
        &self,
        model: &mut LoadedSharedRidgeReadoutCandidateV3,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        request_id: StableId,
        features_q24: &[i64],
        now: u64,
    ) -> Result<CellHeadOutputV1, Error> {
        let (Some(mut parent), Some(mut loaded)) = (model.parent.take(), model.loaded.take())
        else {
            return Err(RidgeReadoutErrorV1::Closed.into());
        };
        self.revalidate_descendant_ridge_sources_v2(
            &mut model.prepared,
            &mut parent,
            ledger,
            owner,
            now,
        )
        .await?;
        require_cold_binding(&model.pin, &model.prepared, &parent)?;
        let output = loaded.with_head(owner, now, |head| {
            let features =
                parent
                    .source
                    .profile
                    .features_for_head(head, request_id, features_q24)?;
            Ok::<_, SharedRidgeCellErrorV1>(head.evaluate(&features)?)
        })??;
        self.revalidate_descendant_ridge_sources_v2(
            &mut model.prepared,
            &mut parent,
            ledger,
            owner,
            now,
        )
        .await?;
        require_cold_binding(&model.pin, &model.prepared, &parent)?;
        loaded.with_head(owner, now, |_| ())?;
        model.parent = Some(parent);
        model.loaded = Some(loaded);
        Ok(output)
    }

    /// Current binding check for the actual runtime adoption owner. This does
    /// not execute a forward pass and does not grant installation authority.
    pub(crate) async fn revalidate_loaded_readout_candidate_v3(
        &self,
        model: &mut LoadedSharedRidgeReadoutCandidateV3,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<CellHeadV1, Error> {
        let (Some(mut parent), Some(mut loaded)) = (model.parent.take(), model.loaded.take())
        else {
            return Err(RidgeReadoutErrorV1::Closed.into());
        };
        self.revalidate_descendant_ridge_sources_v2(
            &mut model.prepared,
            &mut parent,
            ledger,
            owner,
            now,
        )
        .await?;
        require_cold_binding(&model.pin, &model.prepared, &parent)?;
        let head = loaded.with_head(owner, now, CellHeadV1::clone)?;
        self.revalidate_descendant_ridge_sources_v2(
            &mut model.prepared,
            &mut parent,
            ledger,
            owner,
            now,
        )
        .await?;
        require_cold_binding(&model.pin, &model.prepared, &parent)?;
        loaded.with_head(owner, now, |_| ())?;
        model.parent = Some(parent);
        model.loaded = Some(loaded);
        Ok(head)
    }
}
