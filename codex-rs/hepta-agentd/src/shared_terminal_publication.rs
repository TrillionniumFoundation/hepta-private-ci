//! Exact terminal-cell binding to the durable artifact owner's V2/V3 path.
//!
//! The compatibility registry stores the complete V2 manifest digest as support,
//! not the dataset digest. Keep that distinction through publication and reload.
//! These consumers return read-only predictions; selection and FinalUse remain
//! the responsibility of the independently authorized product caller.

use std::fs::File;

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularOperatorArtifactV1;
use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadError;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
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
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Debug, thiserror::Error)]
pub enum SharedTerminalPublicationErrorV1 {
    #[error("terminal publication binding: {0}")]
    Binding(&'static str),
    #[error("artifact manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("pinned artifact: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("tabular payload: {0}")]
    Payload(#[from] TabularPayloadError),
}

pub(crate) struct PreparedTerminalPublicationV1 {
    artifact: TabularOperatorArtifactV1,
    request: LearningArtifactPublishRequestV1,
}

pub(crate) struct PublishedTerminalArtifactV1 {
    artifact: TabularOperatorArtifactV1,
    manifest: ValidatedArtifactManifestV2,
    receipt: ArtifactPublicationReceiptV1,
    storage_binding: Digest32,
    trust_digest: Digest32,
}

pub(crate) struct LoadedPublishedTerminalV1 {
    manifest: ValidatedArtifactManifestV2,
    model: LoadedTabularOperatorV1,
    cache: Option<RevalidatingCandidate>,
    trust_digest: Digest32,
}

impl PreparedTerminalPublicationV1 {
    pub(crate) fn prepare(
        artifact: &TabularOperatorArtifactV1,
        source_use_digest: Digest32,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<Self, SharedTerminalPublicationErrorV1> {
        let manifest = &request.admission.validated_manifest;
        if validate_artifact_manifest_v2(manifest.manifest.clone(), request.admission.admitted_at)?
            != *manifest
        {
            return Err(SharedTerminalPublicationErrorV1::Binding("manifest digest"));
        }
        let expected = encode_tabular_payload_v1(artifact)?;
        let value = &manifest.manifest;
        if request.payload != expected
            || value.bytes_digest != Digest32::of_bytes(&expected)
            || value.encoded_size_bytes != expected.len() as u64
        {
            return Err(SharedTerminalPublicationErrorV1::Binding("payload"));
        }
        if value.artifact_id != artifact.artifact_id
            || value.kind != ArtifactKind::Policy
            || value.generation != artifact.generation
            || value.producer_id != artifact.producer_id
            || value.provenance_mode != ProvenanceModeV1::DatasetDerived
            || value.source_dataset_digests != [artifact.dataset_digest]
            || value.objective_class_digest != artifact.objective_digest
            || value.compatibility_digest != artifact.training_profile_digest
        {
            return Err(SharedTerminalPublicationErrorV1::Binding(
                "candidate manifest",
            ));
        }
        if source_use_digest.is_zero()
            || [
                artifact.artifact_digest,
                artifact.sensor_core_digest,
                artifact.training_profile_digest,
                source_use_digest,
            ]
            .iter()
            .any(|digest| !value.lineage_digests.contains(digest))
        {
            return Err(SharedTerminalPublicationErrorV1::Binding(
                "candidate lineage",
            ));
        }
        Ok(Self {
            artifact: artifact.clone(),
            request,
        })
    }

    pub(crate) fn acknowledged_receipt(
        &self,
        owner: &LearningArtifactOwnerService,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, SharedTerminalPublicationErrorV1> {
        Ok(owner.acknowledged_publication_receipt(&self.request)?)
    }

    pub(crate) fn publish(
        mut self,
        owner: &mut LearningArtifactOwnerService,
        now: u64,
    ) -> Result<PublishedTerminalArtifactV1, SharedTerminalPublicationErrorV1> {
        self.request.now = now;
        let manifest = self.request.admission.validated_manifest.clone();
        let storage_binding = self.request.signed_current_head.binding;
        let trust_digest = owner.trust_digest();
        let receipt = owner.publish(self.request)?;
        Ok(PublishedTerminalArtifactV1 {
            artifact: self.artifact,
            manifest,
            receipt,
            storage_binding,
            trust_digest,
        })
    }
}

impl PublishedTerminalArtifactV1 {
    pub(crate) fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.receipt
    }

    pub(crate) fn load(
        self,
        snapshot: File,
        payload: File,
        current: VerifiedCurrentRegistryViewV1,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<LoadedPublishedTerminalV1, SharedTerminalPublicationErrorV1> {
        if current.receipt().binding != self.storage_binding
            || current.trust_digest() != self.trust_digest
        {
            return Err(SharedTerminalPublicationErrorV1::Binding(
                "publication owner",
            ));
        }
        require_current_manifest(&self.manifest, owner, now)?;
        let value = &self.manifest.manifest;
        let manifest = ArtifactManifest {
            artifact_id: value.artifact_id.clone(),
            kind: value.kind,
            generation: value.generation,
            predecessor_id: if value.predecessor_ids.len() == 1 {
                value.predecessor_ids.first().cloned()
            } else {
                None
            },
            content_digest: value.bytes_digest,
            objective_digest: value.objective_class_digest,
            support_digest: self.manifest.manifest_digest,
            producer_id: value.producer_id.clone(),
            compatibility_digest: value.compatibility_digest,
            encoded_size_bytes: value.encoded_size_bytes,
        };
        if !current
            .registry()
            .records()
            .iter()
            .any(|record| record.chain_digest == self.receipt.registry_head_digest)
            || current.registry().manifest(&manifest.artifact_id) != Some(&manifest)
        {
            return Err(SharedTerminalPublicationErrorV1::Binding(
                "published registry",
            ));
        }
        let candidate = load_pinned_candidate(
            snapshot,
            payload,
            PinnedCandidateSpec {
                registry_receipt: current.receipt(),
                manifest,
            },
        )?;
        if candidate.bytes() != encode_tabular_payload_v1(&self.artifact)? {
            return Err(SharedTerminalPublicationErrorV1::Binding("loaded payload"));
        }
        let artifact = &self.artifact;
        let model = LoadedTabularOperatorV1::from_pinned_payload(
            candidate.bytes(),
            &TabularPayloadPinV1 {
                payload_digest: value.bytes_digest,
                artifact_digest: artifact.artifact_digest,
                objective_digest: artifact.objective_digest,
                dataset_digest: artifact.dataset_digest,
                sensor_core_digest: artifact.sensor_core_digest,
                training_profile_digest: artifact.training_profile_digest,
                generation: artifact.generation,
            },
        )?;
        let trust_digest = current.trust_digest();
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(current, |_| ())?;
        Ok(LoadedPublishedTerminalV1 {
            manifest: self.manifest,
            model,
            cache: Some(cache),
            trust_digest,
        })
    }
}

impl LoadedPublishedTerminalV1 {
    pub(crate) fn close(&mut self) {
        self.cache = None;
    }

    pub(crate) fn revalidate_manifest(
        &self,
        owner: &LearningArtifactOwnerService,
        now: u64,
    ) -> Result<(), SharedTerminalPublicationErrorV1> {
        require_current_manifest(&self.manifest, owner, now)
    }

    pub(crate) fn predict(
        &mut self,
        current: VerifiedCurrentRegistryViewV1,
        owner: &LearningArtifactOwnerService,
        sensor: &StableId,
        action: &StableId,
        now: u64,
    ) -> Result<TabularOperatorPredictionV1, SharedTerminalPublicationErrorV1> {
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        self.revalidate_manifest(owner, now)?;
        if current.trust_digest() != self.trust_digest {
            return Err(SharedTerminalPublicationErrorV1::Binding(
                "current publication",
            ));
        }
        let prediction = cache.with_current(current, |_| self.model.predict(sensor, action))?;
        self.cache = Some(cache);
        Ok(prediction?)
    }
}

/// CURRENT authenticates the compatibility registry, not the current dataset
/// frontier. Keep the actual owner's V2 admission and dependency graph separate.
fn require_current_manifest(
    manifest: &ValidatedArtifactManifestV2,
    owner: &LearningArtifactOwnerService,
    now: u64,
) -> Result<(), SharedTerminalPublicationErrorV1> {
    if manifest.manifest.predecessor_ids.len() > 1 {
        return Err(SharedTerminalPublicationErrorV1::Binding(
            "compatibility predecessor graph",
        ));
    }
    if owner
        .withdrawal_registry()
        .admit_manifest(manifest.manifest.clone(), now)?
        != *manifest
    {
        return Err(SharedTerminalPublicationErrorV1::Binding(
            "current manifest",
        ));
    }
    Ok(())
}
