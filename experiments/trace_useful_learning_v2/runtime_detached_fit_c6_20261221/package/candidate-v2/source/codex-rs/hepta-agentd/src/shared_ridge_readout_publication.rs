//! V3 publication from the actual readout and private fitted input.
//! Historical fit capture is a prefix; publication uses a fresh complete CAS.
use super::RidgeReadoutErrorV1;
use super::RidgeReadoutSlotV1;
use super::RidgeReadoutVersionV1;
use super::fit::RidgeReadoutFitBindingV1;
use super::fit::RidgeReadoutFittedCandidateV1;
use crate::CurrentPublishedRidgeParent;
use crate::DescendantRidgeReplayHostV2;
use crate::SharedRidgeCellErrorV1;
use crate::shared_ridge_descendant_target::parent_binding;
use codex_hepta_intelligence::CellRidgeArtifactErrorV1;
use codex_hepta_intelligence::CellRidgeReadoutArtifactOutcomeV3;
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV3;
use codex_hepta_intelligence::CellRidgeReadoutArtifactV3;
use codex_hepta_intelligence::CellRidgeReadoutProvenanceV3;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_intelligence::publish_cell_ridge_readout_artifact_v3;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::LedgerWriter;

#[derive(Debug, thiserror::Error)]
pub enum RidgeReadoutPublicationErrorV3 {
    #[error("readout owner: {0}")]
    Readout(#[from] RidgeReadoutErrorV1),
    #[error("readout source: {0}")]
    Source(#[from] SharedRidgeCellErrorV1),
    #[error("readout artifact: {0}")]
    Artifact(#[from] CellRidgeArtifactErrorV1),
    #[error("readout restore: {0}")]
    Restore(#[from] crate::SharedRidgeRestoreErrorV1),
    #[error("publication committed, sources currently unavailable: {source}")]
    AcknowledgedUnavailable {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source: Box<RidgeReadoutPublicationErrorV3>,
    },
}
type Error = RidgeReadoutPublicationErrorV3;

pub struct SharedRidgeReadoutCandidateV3 {
    pub(crate) fitted: RidgeReadoutFittedCandidateV1,
    pub(crate) artifact: CellRidgeReadoutArtifactV3,
}

pub enum SharedRidgeReadoutBuildOutcomeV3 {
    /// Retain exact prepared rows even though no artifact is generated.
    NoParameterChange(RidgeReadoutFittedCandidateV1),
    Candidate(SharedRidgeReadoutCandidateV3),
}

impl SharedRidgeReadoutCandidateV3 {
    pub fn pin(&self) -> &CellRidgeReadoutArtifactPinV3 {
        self.artifact.pin()
    }
    pub fn payload(&self) -> &[u8] {
        self.artifact.payload()
    }
    /// Exact history only, available even after the live slot/source closes.
    pub fn publication_history(
        &self,
        owner: &LearningArtifactOwnerService,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, Error> {
        Ok(self.artifact.acknowledged_receipt(owner, request)?)
    }
}

fn require_fitted_parent(
    fitted: &RidgeReadoutFittedCandidateV1,
    parent: &CurrentPublishedRidgeParent,
) -> Result<(), Error> {
    if parent_binding(parent)? != fitted.binding.deployed.exact_parent_digest
        || parent.manifest != fitted.parent_manifest
        || parent.genesis_manifest != fitted.genesis_manifest
        || parent.source.profile != fitted.profile
        || fitted.prepared.summary() != &fitted.binding.input
        || fitted.fit.deployed_head_digest() != parent.head_digest()
        || fitted.fit.numeric_snapshot_digest() != fitted.binding.input.numerical_snapshot_digest
    {
        return Err(RidgeReadoutErrorV1::Binding("readout fitted parent/input changed").into());
    }
    Ok(())
}

impl RidgeReadoutSlotV1 {
    pub(super) fn require_publication_capture(
        &self,
        current: &RidgeReadoutVersionV1,
        fitted: &RidgeReadoutFitBindingV1,
    ) -> Result<(), RidgeReadoutErrorV1> {
        if self.journal.state.pending.is_some() {
            return Err(RidgeReadoutErrorV1::Pending.into());
        }
        let captured = &fitted.expected_version;
        if self.journal.binding != fitted.deployed
            || self.journal.binding_digest != current.binding
            || self.journal.state.epoch != current.epoch
            || self.journal.anchor != Some(current.anchor)
            || captured.binding != current.binding
            || captured.epoch != current.epoch
            || !self.journal.state.receipts.iter().any(|receipt| {
                receipt.sequence == captured.anchor.sequence
                    && receipt.checkpoint_digest == captured.anchor.checkpoint_digest
                    && receipt.epoch == captured.epoch
            })
        {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        self.journal.reserve(0)?;
        Ok(())
    }

    /// No fit occurs here. Recheck the actual model, writer position and sources.
    #[allow(
        clippy::too_many_arguments,
        reason = "independent live owner and source roles"
    )]
    pub async fn build_descendant_readout_artifact_v3(
        &mut self,
        current: &RidgeReadoutVersionV1,
        mut fitted: RidgeReadoutFittedCandidateV1,
        descendant: &DescendantRidgeReplayHostV2,
        ledger: &LedgerWriter,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<SharedRidgeReadoutBuildOutcomeV3, Error> {
        self.require_version(current)?;
        let mut parent = self.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        self.require_publication_capture(current, &fitted.binding)?;
        require_fitted_parent(&fitted, &parent)?;
        descendant
            .revalidate_descendant_ridge_sources_v2(
                &mut fitted.prepared,
                &mut parent,
                ledger,
                owner,
                now,
            )
            .await?;
        require_fitted_parent(&fitted, &parent)?;
        let input = &fitted.binding.input;
        let captured = &fitted.binding.expected_version;
        let provenance = CellRidgeReadoutProvenanceV3 {
            target_digest: input.target_digest,
            original_member_index_digest: input.original_member_index_digest,
            training_closure_frontier: input.training_closure_frontier,
            running_g2_source_frontier: input.running_g2_source_frontier,
            normalization_digest: fitted.profile.normalization_digest(),
            captured_checkpoint_digest: captured.anchor.checkpoint_digest,
            captured_sequence: captured.anchor.sequence,
            captured_epoch: captured.epoch,
            rows: CellRidgeRowSourcesV1::new(
                input.numerical_snapshot_digest,
                input.training_closure_frontier,
                input.source_dataset_digests.clone(),
            )?,
        };
        let artifact = CellRidgeReadoutArtifactV3::from_fit(
            fitted.binding.proposal_id.clone(),
            &fitted.fit,
            fitted.prepared.snapshot()?.anchor.clone(),
            parent.head.clone(),
            parent.genesis_manifest.clone(),
            parent.manifest.clone(),
            provenance,
            now,
        )?;
        descendant
            .revalidate_descendant_ridge_sources_v2(
                &mut fitted.prepared,
                &mut parent,
                ledger,
                owner,
                now,
            )
            .await?;
        require_fitted_parent(&fitted, &parent)?;
        self.require_publication_capture(current, &fitted.binding)?;
        self.parent = Some(parent);
        Ok(match artifact {
            CellRidgeReadoutArtifactOutcomeV3::NoParameterChange => {
                SharedRidgeReadoutBuildOutcomeV3::NoParameterChange(fitted)
            }
            CellRidgeReadoutArtifactOutcomeV3::Candidate(artifact) => {
                SharedRidgeReadoutBuildOutcomeV3::Candidate(SharedRidgeReadoutCandidateV3 {
                    fitted,
                    artifact,
                })
            }
        })
    }

    /// Preserve old capture as a prefix and use a fresh current CAS. This does
    /// not stall merely because ordinary inference advanced the journal head.
    #[allow(
        clippy::too_many_arguments,
        reason = "current slot CAS and independent publication/source owners"
    )]
    pub async fn publish_descendant_readout_artifact_v3(
        &mut self,
        current: &RidgeReadoutVersionV1,
        candidate: &mut SharedRidgeReadoutCandidateV3,
        descendant: &DescendantRidgeReplayHostV2,
        ledger: &LedgerWriter,
        owner: &mut LearningArtifactOwnerService,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, Error> {
        let now = request.now;
        self.require_version(current)?;
        let mut parent = self.parent.take().ok_or(RidgeReadoutErrorV1::Closed)?;
        self.require_publication_capture(current, &candidate.fitted.binding)?;
        require_fitted_parent(&candidate.fitted, &parent)?;
        if let Err(source) = descendant
            .revalidate_descendant_ridge_sources_v2(
                &mut candidate.fitted.prepared,
                &mut parent,
                ledger,
                owner,
                now,
            )
            .await
        {
            return match candidate.artifact.acknowledged_receipt(owner, &request)? {
                Some(receipt) => Err(Error::AcknowledgedUnavailable {
                    receipt: Box::new(receipt),
                    source: Box::new(source.into()),
                }),
                None => Err(source.into()),
            };
        }
        require_fitted_parent(&candidate.fitted, &parent)?;
        let receipt = publish_cell_ridge_readout_artifact_v3(&candidate.artifact, owner, request)?;
        let postcheck = async {
            descendant
                .revalidate_descendant_ridge_sources_v2(
                    &mut candidate.fitted.prepared,
                    &mut parent,
                    ledger,
                    owner,
                    now,
                )
                .await?;
            require_fitted_parent(&candidate.fitted, &parent)?;
            self.require_publication_capture(current, &candidate.fitted.binding)?;
            Ok::<(), Error>(())
        }
        .await;
        if let Err(source) = postcheck {
            return Err(Error::AcknowledgedUnavailable {
                receipt: Box::new(receipt),
                source: Box::new(source),
            });
        }
        self.parent = Some(parent);
        Ok(receipt)
    }
}
