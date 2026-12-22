//! Readout-only V4 binding on the original signed owner and pinned-byte loader.
use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::DatasetWithdrawalRegistry;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::RevalidatingCandidate;
use codex_hepta_learning_artifacts::ValidatedArtifactManifestV2;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::decode_cell_head_payload_v1;
use codex_hepta_types::Digest32;

use super::CellRidgeReadoutArtifactPinV4;
use super::CellRidgeReadoutArtifactV4;
use super::Error;

pub(super) fn acknowledged_receipt(
    pin: &CellRidgeReadoutArtifactPinV4,
    payload: &[u8],
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
) -> Result<Option<ArtifactPublicationReceiptV1>, Error> {
    validate_request(pin, request, request.admission.admitted_at)?;
    if payload != request.payload {
        return Err(Error::Binding("readout candidate payload"));
    }
    owner
        .acknowledged_publication_receipt(request)
        .map_err(Error::Owner)
}

pub(super) fn publish(
    artifact: &CellRidgeReadoutArtifactV4,
    owner: &mut LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, Error> {
    if let Some(receipt) = acknowledged_receipt(&artifact.pin, &artifact.payload, owner, &request)?
    {
        return Ok(receipt);
    }
    validate_request(&artifact.pin, &request, request.now)?;
    let current = if owner.recovery_required() == Some(&request.operation_id) {
        None
    } else {
        Some(
            owner
                .current_registry_view(request.now)
                .map_err(Error::Owner)?,
        )
    };
    let registry = current
        .as_ref()
        .map_or(owner.registry(), VerifiedCurrentRegistryViewV1::registry);
    validate_ancestors(
        &artifact.pin,
        registry,
        owner.withdrawal_registry(),
        request.now,
    )?;
    if let Some(current) = current {
        owner
            .revalidate_current_registry_view(&current, request.now)
            .map_err(Error::Owner)?;
    }
    owner.publish(request).map_err(Error::Owner)
}

pub(super) fn load(
    pin: &CellRidgeReadoutArtifactPinV4,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    snapshot: File,
    payload: File,
    now: u64,
) -> Result<LoadedCellRidgeReadoutArtifactV4, Error> {
    validate_request(pin, request, now)?;
    owner
        .withdrawal_registry()
        .admit_manifest(request.admission.validated_manifest.manifest.clone(), now)
        .map_err(Error::Manifest)?;
    let acknowledged = owner
        .acknowledged_publication_receipt(request)
        .map_err(Error::Owner)?
        .ok_or(Error::Binding("readout publication not acknowledged"))?;
    let current = owner.current_registry_view(now).map_err(Error::Owner)?;
    validate_ancestors(pin, current.registry(), owner.withdrawal_registry(), now)?;
    if !current
        .registry()
        .records()
        .iter()
        .any(|record| record.chain_digest == acknowledged.registry_head_digest)
    {
        return Err(Error::Binding("readout acknowledged history absent"));
    }
    let validated = &request.admission.validated_manifest;
    let m = &validated.manifest;
    let manifest = ArtifactManifest {
        artifact_id: m.artifact_id.clone(),
        kind: m.kind,
        generation: m.generation,
        predecessor_id: Some(pin.predecessor_manifest.manifest.artifact_id.clone()),
        content_digest: m.bytes_digest,
        objective_digest: m.objective_class_digest,
        support_digest: validated.manifest_digest,
        producer_id: m.producer_id.clone(),
        compatibility_digest: m.compatibility_digest,
        encoded_size_bytes: m.encoded_size_bytes,
    };
    let loaded = load_pinned_candidate(
        snapshot,
        payload,
        PinnedCandidateSpec {
            registry_receipt: current.receipt(),
            manifest,
        },
    )
    .map_err(Error::Pin)?;
    let head =
        decode_cell_head_payload_v1(loaded.bytes(), pin.head_digest).map_err(Error::Payload)?;
    pin.validate(&head, now)?;
    if loaded.bytes() != request.payload {
        return Err(Error::Binding("readout owner payload readback"));
    }
    owner
        .revalidate_current_registry_view(&current, now)
        .map_err(Error::Owner)?;
    let trust_digest = current.trust_digest();
    let storage_binding = current.receipt().binding;
    let mut cache = RevalidatingCandidate::new(loaded);
    cache.with_current(current, |_| ()).map_err(Error::Pin)?;
    Ok(LoadedCellRidgeReadoutArtifactV4 {
        pin: pin.clone(),
        head,
        manifest: validated.clone(),
        cache: Some(cache),
        trust_digest,
        storage_binding,
    })
}

/// Actual loaded g4 bytes, not an installed readout or a Memory Replay grant.
pub struct LoadedCellRidgeReadoutArtifactV4 {
    pin: CellRidgeReadoutArtifactPinV4,
    head: CellHeadV1,
    manifest: ValidatedArtifactManifestV2,
    cache: Option<RevalidatingCandidate>,
    trust_digest: Digest32,
    storage_binding: Digest32,
}

impl LoadedCellRidgeReadoutArtifactV4 {
    /// Historical identity only; current readout still requires with_head.
    pub fn manifest(&self) -> &ValidatedArtifactManifestV2 {
        &self.manifest
    }

    /// The host must additionally recheck the three actual source closures.
    /// Errors close this consumer; historical ACKs do not renew current use.
    pub fn with_head<T>(
        &mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
        consume: impl FnOnce(&CellHeadV1) -> T,
    ) -> Result<T, Error> {
        let mut cache = self
            .cache
            .take()
            .ok_or(Error::Binding("readout candidate consumer closed"))?;
        if owner
            .withdrawal_registry()
            .admit_manifest(self.manifest.manifest.clone(), now)
            .map_err(Error::Manifest)?
            != self.manifest
        {
            return Err(Error::Binding("readout candidate manifest changed"));
        }
        let current = owner.current_registry_view(now).map_err(Error::Owner)?;
        if current.trust_digest() != self.trust_digest
            || current.receipt().binding != self.storage_binding
        {
            return Err(Error::Binding("readout artifact owner changed"));
        }
        self.pin.validate(&self.head, now)?;
        validate_ancestors(
            &self.pin,
            current.registry(),
            owner.withdrawal_registry(),
            now,
        )?;
        owner
            .revalidate_current_registry_view(&current, now)
            .map_err(Error::Owner)?;
        let value = cache
            .with_current(current, |_| consume(&self.head))
            .map_err(Error::Pin)?;
        self.cache = Some(cache);
        Ok(value)
    }
}

fn validate_request(
    pin: &CellRidgeReadoutArtifactPinV4,
    request: &LearningArtifactPublishRequestV1,
    now: u64,
) -> Result<(), Error> {
    let validated = &request.admission.validated_manifest;
    if validate_artifact_manifest_v2(validated.manifest.clone(), now).map_err(Error::Manifest)?
        != *validated
    {
        return Err(Error::Binding("readout candidate manifest identity"));
    }
    let head =
        decode_cell_head_payload_v1(&request.payload, pin.head_digest).map_err(Error::Payload)?;
    pin.validate(&head, now)?;
    let action_weights = head.input_width() * head.action_width();
    if head.weights_q24()[..action_weights] == pin.predecessor_head.weights_q24()[..action_weights]
        && head.bias_q24()[..head.action_width()]
            == pin.predecessor_head.bias_q24()[..head.action_width()]
    {
        return Err(Error::Binding("readout publication has no action change"));
    }
    let m = &validated.manifest;
    let parent = &pin.predecessor_manifest.manifest;
    if request.operation_id != pin.operation_id
        || m.artifact_id != pin.operation_id
        || m.kind != ArtifactKind::Parameters
        || m.generation.get() != 4
        || m.provenance_mode != ProvenanceModeV1::DatasetDerived
        || m.source_dataset_digests != pin.source_dataset_digests()?
        || m.predecessor_ids != [parent.artifact_id.clone()]
        || m.rollback_predecessor.as_ref() != Some(&parent.artifact_id)
        || m.bytes_digest != pin.head_digest
        || m.encoded_size_bytes != request.payload.len() as u64
        || m.compatibility_digest != pin.compatibility_digest()?
        || m.objective_class_digest != parent.objective_class_digest
        || m.normalization_digest != pin.provenance.normalization_digest
        || m.schema_profile_digest != pin.schema_profile_digest()
        || m.lineage_digests != pin.lineage_digests()?
    {
        return Err(Error::Binding("readout candidate manifest binding"));
    }
    Ok(())
}

fn validate_ancestors(
    pin: &CellRidgeReadoutArtifactPinV4,
    registry: &ArtifactRegistry,
    withdrawals: &DatasetWithdrawalRegistry,
    now: u64,
) -> Result<(), Error> {
    for expected in [&pin.predecessor_pin.anchor_manifest, &pin.predecessor_pin.predecessor_manifest, &pin.predecessor_manifest] {
        if withdrawals
            .admit_manifest(expected.manifest.clone(), now)
            .map_err(Error::Manifest)?
            != *expected
        {
            return Err(Error::Binding("readout ancestor manifest identity"));
        }
        let m = &expected.manifest;
        let actual = registry
            .manifest(&m.artifact_id)
            .ok_or(Error::Binding("readout ancestor absent"))?;
        if !registry.is_eligible(&m.artifact_id)
            || actual.kind != ArtifactKind::Parameters
            || actual.generation != m.generation
            || actual.content_digest != m.bytes_digest
            || actual.encoded_size_bytes != m.encoded_size_bytes
            || actual.support_digest != expected.manifest_digest
            || actual.objective_digest != m.objective_class_digest
            || actual.compatibility_digest != m.compatibility_digest
            || actual.producer_id != m.producer_id
            || actual.predecessor_id.as_ref() != m.predecessor_ids.first()
        {
            return Err(Error::Binding("readout ancestor current identity"));
        }
    }
    Ok(())
}
