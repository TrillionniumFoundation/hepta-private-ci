//! Publication from an opaque completed fit and the actual registered g3.
//! Fit capture is a prefix; each operation pins the current full journal CAS.
use codex_hepta_intelligence::CellRidgeArtifactErrorV1;
use codex_hepta_intelligence::CellRidgeReadoutArtifactOutcomeV4;
use codex_hepta_intelligence::CellRidgeReadoutArtifactPinV4;
use codex_hepta_intelligence::CellRidgeReadoutArtifactV4;
use codex_hepta_intelligence::CellRidgeReadoutProvenanceV4;
use codex_hepta_intelligence::CellRidgeRowSourcesV1;
use codex_hepta_intelligence::publish_cell_ridge_readout_artifact_v4;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use super::Capture;
use super::Guard;
use super::Prefix;
use super::RegisteredRidgeReadoutOwnerV1;
use super::RegisteredRidgeReadoutVersionV1;
use super::RidgeReadoutG4FittedCandidateV1;
use crate::FixedAnchorRidgeStateV1;
use crate::RegisteredRidgeReadoutErrorV1;
use crate::RidgeReadoutErrorV1;
use crate::SharedRidgeCellErrorV1;
use crate::SharedRidgeSourceBatchV2;

#[derive(Debug, thiserror::Error)]
pub enum RidgeReadoutPublicationErrorV4 {
    #[error("g4 registered owner: {0}")]
    Registered(#[from] RegisteredRidgeReadoutErrorV1),
    #[error("g4 readout state: {0}")]
    Readout(#[from] RidgeReadoutErrorV1),
    #[error("g4 source: {0}")]
    Source(#[from] SharedRidgeCellErrorV1),
    #[error("g4 artifact: {0}")]
    Artifact(#[from] CellRidgeArtifactErrorV1),
    #[error("g4 ancestor: {0}")]
    Ancestor(#[from] crate::RidgeReadoutPublicationErrorV3),
    #[error("g4 restore: {0}")]
    Restore(#[from] crate::SharedRidgeRestoreErrorV1),
    #[error("g4 publication committed, consumer unavailable: {source}")]
    PublishedUnavailable { receipt: Box<ArtifactPublicationReceiptV1>, source: Box<RidgeReadoutPublicationErrorV4> },
}
type Error = RidgeReadoutPublicationErrorV4;

pub struct SharedRidgeReadoutCandidateV4 {
    fitted: RidgeReadoutG4FittedCandidateV1,
    artifact: CellRidgeReadoutArtifactV4,
}
pub enum SharedRidgeReadoutBuildOutcomeV4 {
    NoParameterChange(RidgeReadoutG4FittedCandidateV1),
    Candidate(SharedRidgeReadoutCandidateV4),
}
impl SharedRidgeReadoutCandidateV4 {
    pub fn pin(&self) -> &CellRidgeReadoutArtifactPinV4 { self.artifact.pin() }
    pub fn payload(&self) -> &[u8] { self.artifact.payload() }
    /// History remains queryable even after the current input consumer closes.
    pub fn publication_history(&self, owner: &LearningArtifactOwnerService, request: &LearningArtifactPublishRequestV1)
        -> Result<Option<ArtifactPublicationReceiptV1>, Error>
    { Ok(self.artifact.acknowledged_receipt(owner, request)?) }
    pub fn into_fixed_anchor_state(self) -> Result<FixedAnchorRidgeStateV1, SharedRidgeCellErrorV1> {
        self.fitted.into_fixed_anchor_state()
    }
    pub(crate) fn retained_g4_claims(&self) -> Result<(Vec<u8>, Vec<SharedRidgeSourceBatchV2>), Error> {
        if self.fitted.capture.prepared.summary() != &self.fitted.capture.observation.input {
            return Err(RidgeReadoutErrorV1::Binding("g4 retained input changed").into());
        }
        Ok(self.fitted.capture.prepared.retained_g4_claims()?)
    }
}

impl RegisteredRidgeReadoutOwnerV1<'_> {
    fn require_g4_publication_capture(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1, capture: &Capture,
        owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<Prefix, Error> {
        self.require_g4_fit_owner(expected, owner, now)?;
        let current = self.g4_fit_prefix()?;
        if self.identity != capture.registration || *expected != capture.version
            || current.binding != capture.prefix.binding || current.epoch != capture.prefix.epoch
            || !self.slot.journal.state.receipts.iter().any(|receipt| {
                receipt.sequence == capture.prefix.sequence && receipt.checkpoint_digest == capture.prefix.checkpoint
                    && receipt.epoch == capture.prefix.epoch
            })
        { return Err(RegisteredRidgeReadoutErrorV1::Binding("g4 publication registered model/prefix").into()); }
        Ok(current)
    }
    async fn recheck_g4_fitted(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1,
        fitted: &mut RidgeReadoutG4FittedCandidateV1, owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<(), Error> {
        self.revalidate_ridge_g4_sources_v1(expected, &mut fitted.capture.prepared, owner, now).await?;
        let observed = self.g4_fit_observation(expected, &fitted.capture.prepared, owner, now).await?;
        if observed != fitted.capture.observation
            || fitted.fit.anchor_head_digest() != observed.anchor.head_digest()
            || fitted.fit.deployed_head_digest() != observed.deployed.head_digest()
            || fitted.fit.numeric_snapshot_digest() != observed.input.numerical_snapshot_digest
            || fitted.fit.numeric_snapshot_bytes() != observed.snapshot_bytes
            || fitted.fit.regularization_q24() != observed.profile.regularization_q24()
            || fitted.fit.head().generation().get() != 4
        { return Err(RegisteredRidgeReadoutErrorV1::Binding("g4 publication fitted input").into()); }
        Ok(())
    }

    /// No solver, signer, new permission or runtime adoption. The original fit
    /// timer ended at complete; this call does not alter the saved fit cost.
    pub async fn build_descendant_readout_artifact_v4(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1,
        mut fitted: RidgeReadoutG4FittedCandidateV1, owner: &LearningArtifactOwnerService, now: u64,
    ) -> Result<SharedRidgeReadoutBuildOutcomeV4, Error> {
        let mut guard = Guard { owner: self, armed: true };
        let current = guard.owner.require_g4_publication_capture(expected, &fitted.capture, owner, now)?;
        guard.owner.recheck_g4_fitted(expected, &mut fitted, owner, now).await?;
        let capture = &fitted.capture;
        let observed = &capture.observation;
        let input = &observed.input;
        let (_, model) = guard.owner.g3.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?;
        // C7.3 capture did not store this pin: take it from the held, current,
        // owner-loaded g3 after exact observation/source revalidation.
        let predecessor_pin = model.pin.clone();
        if predecessor_pin.anchor_manifest != observed.genesis_manifest
            || predecessor_pin.predecessor_manifest != observed.original_parent_manifest
            || predecessor_pin.head_digest != observed.deployed.head_digest()
            || model.loaded.as_ref().ok_or(RidgeReadoutErrorV1::Closed)?.manifest() != &observed.deployed_manifest
        { return Err(RegisteredRidgeReadoutErrorV1::Binding("g4 publication actual V3 pin").into()); }
        let provenance = CellRidgeReadoutProvenanceV4 {
            native_namespace_digest: capture.registration.namespace_digest,
            predecessor_active_binding_digest: capture.version.active_binding_digest,
            target_digest: input.target_digest, original_member_index_digest: input.original_member_index_digest,
            inherited_g3_training_closure: input.inherited_g3_training_closure,
            training_closure_frontier: input.training_closure_frontier,
            normalization_digest: observed.profile.normalization_digest(),
            captured_checkpoint_digest: capture.prefix.checkpoint, captured_sequence: capture.prefix.sequence,
            captured_epoch: capture.prefix.epoch,
            rows: CellRidgeRowSourcesV1::new(input.numerical_snapshot_digest, input.training_closure_frontier,
                input.source_dataset_digests.clone())?,
        };
        let artifact = CellRidgeReadoutArtifactV4::from_fit(
            capture.proposal_id.clone(), &fitted.fit, predecessor_pin,
            observed.deployed_manifest.clone(), observed.deployed.clone(), provenance, now,
        )?;
        guard.owner.recheck_g4_fitted(expected, &mut fitted, owner, now).await?;
        if guard.owner.require_g4_publication_capture(expected, &fitted.capture, owner, now)? != current {
            return Err(RidgeReadoutErrorV1::Conflict.into());
        }
        guard.armed = false;
        Ok(match artifact {
            CellRidgeReadoutArtifactOutcomeV4::NoParameterChange => SharedRidgeReadoutBuildOutcomeV4::NoParameterChange(fitted),
            CellRidgeReadoutArtifactOutcomeV4::Candidate(artifact) =>
                SharedRidgeReadoutBuildOutcomeV4::Candidate(SharedRidgeReadoutCandidateV4 { fitted, artifact }),
        })
    }

    /// Commit a candidate artifact while retaining actual g3 service. Any
    /// historical ACK survives later source or native-owner unavailability.
    pub async fn publish_descendant_readout_artifact_v4(
        &mut self, expected: &RegisteredRidgeReadoutVersionV1, candidate: &mut SharedRidgeReadoutCandidateV4,
        owner: &mut LearningArtifactOwnerService, request: LearningArtifactPublishRequestV1,
    ) -> Result<ArtifactPublicationReceiptV1, Error> {
        let now = request.now;
        let mut guard = Guard { owner: self, armed: true };
        let previous_ack = candidate.artifact.acknowledged_receipt(owner, &request)?;
        let before = async {
            let current = guard.owner.require_g4_publication_capture(expected, &candidate.fitted.capture, owner, now)?;
            guard.owner.recheck_g4_fitted(expected, &mut candidate.fitted, owner, now).await?;
            if guard.owner.require_g4_publication_capture(expected, &candidate.fitted.capture, owner, now)? != current {
                return Err(RidgeReadoutErrorV1::Conflict.into());
            }
            Ok::<_, Error>(current)
        }.await;
        let current = match before {
            Ok(current) => current,
            Err(source) => return Err(match previous_ack {
                Some(receipt) => Error::PublishedUnavailable { receipt: Box::new(receipt), source: Box::new(source) },
                None => source,
            }),
        };
        let receipt = publish_cell_ridge_readout_artifact_v4(&candidate.artifact, owner, request)?;
        let after = async {
            guard.owner.recheck_g4_fitted(expected, &mut candidate.fitted, owner, now).await?;
            if guard.owner.require_g4_publication_capture(expected, &candidate.fitted.capture, owner, now)? != current {
                return Err(RidgeReadoutErrorV1::Conflict.into());
            }
            Ok::<(), Error>(())
        }.await;
        if let Err(source) = after {
            return Err(Error::PublishedUnavailable { receipt: Box::new(receipt), source: Box::new(source) });
        }
        guard.armed = false;
        Ok(receipt)
    }
}
