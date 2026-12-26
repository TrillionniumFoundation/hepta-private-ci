//! Strict completed CellHead publication through the existing Artifact owner.
//!
//! The embedding supplies real journal/witness, current Memory owners and
//! independently issued Artifact writer/head authority. Descriptive pins are
//! not attestations. No selector, activation, FinalUse or effect is created.

use crate::CellHeadMemoryReplayEntryV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactOwnerServiceError;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::PinnedCandidateLoadError;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellActionHeadBindingV1;
use codex_hepta_neuron::CellActionHeadErrorV1;
use codex_hepta_neuron::CellActionHeadPortV1;
use codex_hepta_neuron::CellHeadArtifactV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingJournalV1;
use codex_hepta_neuron::CellHeadSourceSetTrainingUseV1;
use codex_hepta_neuron::CellHeadTrainingCompletionV1;
use codex_hepta_neuron::CellHeadTrainingErrorV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::FrozenCellActionHeadV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fs::File;

#[path = "cell_head_artifact_lineage.rs"]
mod lineage;
#[path = "cell_head_artifact_parent.rs"]
mod parent;
pub use parent::CellHeadParentReadAttemptV1;
pub use parent::CellHeadParentReadRequestV1;
pub use parent::CurrentCellHeadParentV1;
#[cfg(unix)]
#[path = "cell_head_artifact_parent_use.rs"]
mod parent_use;
#[cfg(unix)]
pub use parent_use::CellHeadDerivedParentAttemptV1;
#[cfg(unix)]
pub use parent_use::CellHeadParentUseAdmissionV1;
#[cfg(unix)]
pub use parent_use::CellHeadParentUsePublicationIdentityV1;
#[cfg(unix)]
pub use parent_use::CellHeadParentUsePublicationOriginV1;
#[cfg(unix)]
#[path = "cell_head_artifact_parent_reopen.rs"]
mod parent_reopen;
#[path = "cell_head_artifact_reopen.rs"]
mod reopen;
#[path = "cell_head_artifact_shadow.rs"]
mod shadow;
pub use shadow::CellHeadPublishedShadowV1;
pub use shadow::CellHeadShadowAdmissionV1;
pub use shadow::CellHeadShadowAttemptV1;

pub const CELL_HEAD_PUBLICATION_PROFILE_V1: &str =
    "hepta.cell-head.strict-source-set-publication.v1";

/// Host-owned frozen build/objective observations, not verified provenance.
/// The named parent must already be published by the real Artifact owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadPublicationPinsV1 {
    pub artifact_id: StableId,
    pub predecessor_artifact_id: StableId,
    /// All signed predecessor V2 nodes, including every ancestor to genesis.
    /// Values remain descriptive until matched to the actual CURRENT registry.
    pub predecessor_closure: Vec<ValidatedArtifactManifestV2>,
    pub objective_class_digest: Digest32,
    pub training_code_digest: Digest32,
    pub runtime_tuple_digest: Digest32,
    pub device_profile_digest: Digest32,
}

/// Borrow the actual original journal and the current locked Memory consumer.
/// Neither value can be reconstructed by this adapter from a JSON description.
pub struct CellHeadPublicationSourceV1<'a, 'memory, W: AnchorWitnessStore> {
    pub journal: &'a mut CellHeadSourceSetTrainingJournalV1<W>,
    pub request: &'a CellUpdateRequestV1,
    pub replay: &'a CellHeadMemoryReplayEntryV1<'memory>,
}

#[derive(Debug, thiserror::Error)]
pub enum CellHeadPublicationErrorV1 {
    #[error("dense CellHead publication binding: {0}")]
    Binding(&'static str),
    #[error("original strict journal or current Memory: {0}")]
    Source(#[from] CellHeadTrainingErrorV1),
    #[error("Artifact manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("Artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("pinned published bytes: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("CellHead binding: {0}")]
    Head(#[from] CellActionHeadErrorV1),
    #[error("authority clock: {0}")]
    Clock(#[from] AuthorityTrustError),
    #[cfg(unix)]
    #[error("derived ParentUse: {0}")]
    ParentUse(#[from] crate::HostCurrentCutMemoryErrorV1),
    #[error("host shadow admission I/O: {0}")]
    HostIo(#[from] std::io::Error),
    #[error("publication refused; exact historical acknowledgement readback retained: {cause}")]
    PublicationRefused {
        cause: Box<CellHeadPublicationErrorV1>,
        historical_readback:
            Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError>,
    },
    #[error("publication acknowledged; current postchecks refuse use")]
    AcknowledgedUnavailable {
        receipt: Box<ArtifactPublicationReceiptV1>,
        source_postcheck: Result<(), CellHeadTrainingErrorV1>,
        artifact_postcheck: Result<(), Box<CellHeadPublicationErrorV1>>,
    },
}

type Error = CellHeadPublicationErrorV1;

/// Private construction binds a completed original strict attempt to its source.
/// It carries historical data, never current permission or production selection.
pub struct CompletedCellHeadPublicationV1 {
    pins: CellHeadPublicationPinsV1,
    artifact: CellHeadArtifactV1,
    payload: Vec<u8>,
    binding: CellActionHeadBindingV1,
    request: CellUpdateRequestV1,
    producer_id: StableId,
    use_digest: Digest32,
    lineage: lineage::Lineage,
    source_authority_root: Option<CellHeadSourceAuthorityCommitmentV1>,
}

impl CompletedCellHeadPublicationV1 {
    pub fn read_completed<W: AnchorWitnessStore>(
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        pins: CellHeadPublicationPinsV1,
    ) -> Result<Self, Error> {
        source
            .journal
            .with_completed_readback(source.request, |usage, completion| {
                source.replay.require_training_use(usage)?;
                Self::from_completion(pins, source.request, usage, completion)
            })?
    }

    // Historical data only. Callers must already hold the correct distinct
    // current purpose; this helper never reconstructs a source-use permission.
    fn from_completion(
        pins: CellHeadPublicationPinsV1,
        request: &CellUpdateRequestV1,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        completion: &CellHeadTrainingCompletionV1,
    ) -> Result<Self, Error> {
        if pins.artifact_id == pins.predecessor_artifact_id
            || [
                pins.objective_class_digest,
                pins.training_code_digest,
                pins.runtime_tuple_digest,
                pins.device_profile_digest,
            ]
            .into_iter()
            .any(Digest32::is_zero)
        {
            return Err(Error::Binding("host publication pins"));
        }
        let artifact = completion
            .artifact
            .as_ref()
            .ok_or(Error::Binding("completed attempt has no candidate"))?
            .clone();
        let payload = artifact
            .to_bytes()
            .map_err(|_| Error::Binding("candidate encoding"))?;
        let mut spec = usage.inputs().binding.spec.clone();
        spec.artifact_digest = Digest32::of_bytes(&payload);
        let model = FrozenCellActionHeadV1::from_activation_identity_bytes(&payload, spec)?;
        let binding = model.binding().clone();
        let mut lineage = lineage::Lineage::bind(
            &pins,
            &usage.inputs().parent,
            &usage.inputs().binding,
            request.dataset_digest,
        )?;
        lineage.digests.extend([
            usage.inputs().binding.spec.artifact_digest,
            usage.inputs().parent.head().head_digest(),
            usage.digest(),
            request.base_bundle_digest,
            request.source_frontier,
            request.trainable_mask_digest,
        ]);
        lineage.digests.sort_unstable();
        lineage.digests.dedup();
        Ok(Self {
            pins,
            artifact,
            payload,
            binding,
            request: request.clone(),
            producer_id: usage.owners().training_owner_id.clone(),
            use_digest: usage.digest(),
            lineage,
            source_authority_root: None,
        })
    }

    pub fn binding(&self) -> &CellActionHeadBindingV1 {
        &self.binding
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    pub fn source_use_digest(&self) -> Digest32 {
        self.use_digest
    }

    /// Data-only proposal for the real withdrawal admission and signed-head
    /// issuer. It does not sign, authorize or write an Artifact owner.
    pub fn manifest(&self, created_at: u64, expires_at: u64) -> LearningArtifactManifestV2 {
        let mut lineage_digests = self.lineage.digests.clone();
        let profile = if let Some(commitment) = self.source_authority_root {
            lineage_digests.extend([
                commitment.root(),
                Digest32::of_bytes(commitment.profile().as_bytes()),
            ]);
            lineage_digests.sort_unstable();
            lineage_digests.dedup();
            commitment.profile()
        } else {
            CELL_HEAD_PUBLICATION_PROFILE_V1
        };
        LearningArtifactManifestV2 {
            artifact_id: self.pins.artifact_id.clone(),
            kind: ArtifactKind::Policy,
            generation: self.artifact.head().generation(),
            provenance_mode: ProvenanceModeV1::DatasetDerived,
            source_dataset_digests: self.lineage.datasets.clone(),
            lineage_digests,
            predecessor_ids: vec![self.pins.predecessor_artifact_id.clone()],
            rollback_predecessor: None,
            bytes_digest: self.binding.spec.artifact_digest,
            encoded_size_bytes: self.payload.len() as u64,
            training_code_digest: self.pins.training_code_digest,
            runtime_tuple_digest: self.pins.runtime_tuple_digest,
            device_profile_digest: self.pins.device_profile_digest,
            objective_class_digest: self.pins.objective_class_digest,
            compatibility_digest: self.binding.binding_digest,
            schema_profile_digest: Digest32::of_bytes(profile.as_bytes()),
            normalization_digest: self.binding.spec.source_profile_digest,
            producer_id: self.producer_id.clone(),
            created_at,
            expires_at,
        }
    }

    fn require_source<W: AnchorWitnessStore>(
        &self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
    ) -> Result<(), Error> {
        if source.request != &self.request {
            return Err(Error::Binding("original training request"));
        }
        source
            .journal
            .with_completed_readback(source.request, |usage, completion| {
                source.replay.require_training_use(usage)?;
                if usage.digest() != self.use_digest
                    || usage.owners().training_owner_id != self.producer_id
                    || completion.artifact.as_ref() != Some(&self.artifact)
                {
                    return Err(Error::Binding("original completed candidate"));
                }
                Ok(())
            })?
    }

    /// Re-enter current original Memory before publishing. The signed request
    /// must already exist; never await an issuer while holding Memory locks.
    /// The outer Memory consumer's source_postcheck must also be retained.
    pub fn publish<W: AnchorWitnessStore>(
        self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &mut LearningArtifactOwnerService,
        mut request: LearningArtifactPublishRequestV1,
        clock: &dyn AuthorityClock,
    ) -> Result<PublishedCellHeadArtifactV1, Error> {
        let manifest = &request.admission.validated_manifest;
        let value = &manifest.manifest;
        // Historical validation is only an identity check. Every current gate
        // below still uses the actual owner clock and live registry.
        if validate_artifact_manifest_v2(value.clone(), value.created_at)? != *manifest
            || value != &self.manifest(value.created_at, value.expires_at)
            || request.payload != self.payload
        {
            return Err(Error::Binding("exact candidate manifest or payload"));
        }
        let manifest = manifest.clone();
        let storage_binding = request.signed_current_head.binding;
        let trust_digest = owner.trust_digest();
        let admission = (|| {
            self.require_source(source)?;
            let now = clock.now_unix_ms()? / 1000;
            validate_artifact_manifest_v2(manifest.manifest.clone(), now)?;
            let current = owner.current_registry_view(now)?;
            owner.revalidate_current_registry_view(&current, now)?;
            self.lineage.require_current(owner, &current, now)?;
            request.now = clock.now_unix_ms()? / 1000;
            source.replay.check_current()?;
            Ok::<_, Error>(())
        })();
        if let Err(cause) = admission {
            return Err(Error::PublicationRefused {
                cause: Box::new(cause),
                historical_readback: owner.acknowledged_publication_receipt(&request),
            });
        }
        let receipt = match owner.publish(request.clone()) {
            Ok(receipt) => receipt,
            Err(cause) => {
                return Err(Error::PublicationRefused {
                    cause: Box::new(cause.into()),
                    historical_readback: owner.acknowledged_publication_receipt(&request),
                });
            }
        };
        let published = PublishedCellHeadArtifactV1 {
            candidate: self,
            manifest,
            receipt,
            storage_binding,
            trust_digest,
        };
        // Both observations survive. Failure never erases the durable ACK.
        let source_postcheck = source.replay.check_current();
        let artifact_postcheck = (|| {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            published.require_current(owner, &current, now)
        })();
        if source_postcheck.is_err() || artifact_postcheck.is_err() {
            return Err(Error::AcknowledgedUnavailable {
                receipt: Box::new(published.receipt),
                source_postcheck,
                artifact_postcheck: artifact_postcheck.map_err(Box::new),
            });
        }
        Ok(published)
    }
}

/// An actual durable publication acknowledgement, still no selection/activation.
pub struct PublishedCellHeadArtifactV1 {
    candidate: CompletedCellHeadPublicationV1,
    manifest: ValidatedArtifactManifestV2,
    receipt: ArtifactPublicationReceiptV1,
    storage_binding: Digest32,
    trust_digest: Digest32,
}

impl PublishedCellHeadArtifactV1 {
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.receipt
    }

    /// Identity of the manifest committed by this publication owner.
    pub fn artifact_id(&self) -> &StableId {
        &self.manifest.manifest.artifact_id
    }

    /// Reopen the exact owner snapshot/payload while original Memory is current.
    /// Construction is read-only; the returned consumer revalidates every use.
    pub fn load_shadow<W: AnchorWitnessStore>(
        self,
        source: &mut CellHeadPublicationSourceV1<'_, '_, W>,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
    ) -> Result<CellHeadPublishedShadowV1, Error> {
        self.candidate.require_source(source)?;
        self.load_shadow_checked(owner, snapshot, payload, clock, None, || {
            source.replay.check_current().map_err(Into::into)
        })
    }

    fn load_shadow_checked(
        self,
        owner: &LearningArtifactOwnerService,
        snapshot: File,
        payload: File,
        clock: &dyn AuthorityClock,
        exact_current_head: Option<Digest32>,
        check_source: impl Fn() -> Result<(), Error>,
    ) -> Result<CellHeadPublishedShadowV1, Error> {
        check_source()?;
        let now = clock.now_unix_ms()? / 1000;
        let current = owner.current_registry_view(now)?;
        self.require_current(owner, &current, now)?;
        if exact_current_head.is_some_and(|pin| pin != current.receipt().head_digest) {
            return Err(Error::Binding(
                "derived publication load CURRENT pin differs",
            ));
        }
        let manifest = lineage::projection(&self.manifest);
        if !current
            .registry()
            .records()
            .iter()
            .any(|record| record.chain_digest == self.receipt.registry_head_digest)
            || current.registry().manifest(&manifest.artifact_id) != Some(&manifest)
        {
            return Err(Error::Binding("published registry lineage"));
        }
        let loaded = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest,
            },
        )?;
        if loaded.bytes() != self.candidate.payload {
            return Err(Error::Binding("published CellHead bytes"));
        }
        let model = FrozenCellActionHeadV1::from_activation_identity_bytes(
            loaded.bytes(),
            self.candidate.binding.spec.clone(),
        )?;
        if model.binding() != &self.candidate.binding {
            return Err(Error::Binding("published CellHead interpretation"));
        }
        let mut candidate = RevalidatingCandidate::new(loaded);
        candidate.with_current(current, now, |_| ())?;
        check_source()?;
        if let Some(pin) = exact_current_head {
            let now = clock.now_unix_ms()? / 1000;
            let current = owner.current_registry_view(now)?;
            self.require_current(owner, &current, now)?;
            if current.receipt().head_digest != pin {
                return Err(Error::Binding(
                    "derived publication final load CURRENT pin differs",
                ));
            }
            candidate.with_current(current, now, |_| ())?;
            check_source()?;
        }
        Ok(CellHeadPublishedShadowV1 {
            published: self,
            model,
            cache: Some(candidate),
            attempted_executions: 0,
            attempted_parent_reads: 0,
        })
    }

    fn require_current(
        &self,
        owner: &LearningArtifactOwnerService,
        current: &VerifiedCurrentRegistryViewV1,
        now: u64,
    ) -> Result<(), Error> {
        owner.revalidate_current_registry_view(current, now)?;
        if !owner.status(now).ready
            || current.receipt().binding != self.storage_binding
            || current.trust_digest() != self.trust_digest
            || current
                .registry()
                .manifest(&self.manifest.manifest.artifact_id)
                != Some(&lineage::projection(&self.manifest))
            || !current
                .registry()
                .is_eligible(&self.manifest.manifest.artifact_id)
            || validate_artifact_manifest_v2(self.manifest.manifest.clone(), now)? != self.manifest
            || owner
                .withdrawal_registry()
                .admit_manifest(self.manifest.manifest.clone(), now)?
                != self.manifest
        {
            return Err(Error::Binding("current publication owner or manifest"));
        }
        self.candidate.lineage.require_current(owner, current, now)
    }
}

#[cfg(unix)]
#[path = "cell_head_artifact_preparation.rs"]
mod preparation;
#[cfg(unix)]
pub use preparation::CellHeadParentPreparationAdmissionV1;
#[cfg(unix)]
pub use preparation::CellHeadParentPreparationAttemptV1;
#[cfg(unix)]
pub use preparation::CellHeadParentPreparationReadRequestV1;

#[cfg(unix)]
#[path = "cell_head_prepared_successor.rs"]
mod prepared;
#[cfg(unix)]
pub use prepared::CellHeadPreparedSuccessorV1;

#[cfg(unix)]
#[path = "cell_head_source_authority_seed.rs"]
mod source_authority_seed;
#[cfg(unix)]
pub use source_authority_seed::CellHeadSingleSourceSeedV1;
#[cfg(unix)]
#[path = "cell_head_source_authority.rs"]
mod source_authority;

#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityAdmissionV1;
#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityOriginV1;
#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityParentAttemptV1;
#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityPreviewV1;
#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityShadowV1;
#[cfg(unix)]
pub use source_authority::CompletedCellHeadSourceAuthorityV1;
#[cfg(unix)]
pub use source_authority::PublishedCellHeadSourceAuthorityV1;

#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityPreparationAdmissionV1;
#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityPreparationAttemptV1;

#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthorityPreparedSuccessorV1;
#[cfg(unix)]
pub use source_authority::CellHeadSourceAuthoritySuccessorSeedV1;

#[path = "cell_head_source_authority_commitment.rs"]
mod source_authority_commitment;
#[cfg(unix)]
pub use source_authority::CellHeadThreeSourceAuthorityAdmissionV1;
#[cfg(unix)]
pub use source_authority::CellHeadThreeSourceAuthorityOriginV1;
#[cfg(unix)]
pub use source_authority::CellHeadThreeSourceAuthorityParentAttemptV1;
#[cfg(unix)]
pub use source_authority::CellHeadThreeSourceAuthorityPreviewV1;
#[cfg(unix)]
pub use source_authority::CellHeadThreeSourceAuthorityShadowV1;
#[cfg(unix)]
pub use source_authority::CompletedCellHeadThreeSourceAuthorityV1;
#[cfg(unix)]
pub use source_authority::PublishedCellHeadThreeSourceAuthorityV1;
use source_authority_commitment::CellHeadSourceAuthorityCommitmentV1;
