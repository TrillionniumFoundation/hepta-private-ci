//! Shared artifact-owner operations for explicit ridge binding versions.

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

use super::CellRidgeArtifactErrorV1;
use super::CellRidgeArtifactPinV1;

pub(super) struct ExpectedManifestBinding {
    pub(super) source_dataset_digests: Vec<Digest32>,
    pub(super) compatibility_digest: Digest32,
    pub(super) lineage_digests: Vec<Digest32>,
}

impl ExpectedManifestBinding {
    pub(super) fn v1(pin: &CellRidgeArtifactPinV1) -> Self {
        Self {
            source_dataset_digests: pin.source_dataset_digests(),
            compatibility_digest: pin.compatibility_digest(),
            lineage_digests: pin.lineage_digests(),
        }
    }
}

/// Reconcile only the exact already-published bytes and binding. This historical
/// acknowledgement does not grant current source access or a usable head.
pub(super) fn acknowledged_receipt(
    pin: &CellRidgeArtifactPinV1,
    payload: &[u8],
    binding: &ExpectedManifestBinding,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
) -> Result<Option<ArtifactPublicationReceiptV1>, CellRidgeArtifactErrorV1> {
    validate_request(pin, binding, request, request.admission.admitted_at)?;
    if request.payload.as_slice() != payload {
        return Err(CellRidgeArtifactErrorV1::Binding("candidate payload"));
    }
    owner
        .acknowledged_publication_receipt(request)
        .map_err(CellRidgeArtifactErrorV1::Owner)
}

/// Caller revalidates capture/feature permission separately. The signed owner
/// authenticates its writer/head and actual withdrawal admission; this helper
/// never creates a signer, substitutes a receipt, or installs live weights.
pub(super) fn publish(
    pin: &CellRidgeArtifactPinV1,
    payload: &[u8],
    binding: &ExpectedManifestBinding,
    owner: &mut LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, CellRidgeArtifactErrorV1> {
    // Exact terminal retry reconciles historical publication before asking for
    // a fresh parent. It grants no usable head after later source withdrawal.
    if let Some(receipt) = acknowledged_receipt(pin, payload, binding, owner, &request)? {
        return Ok(receipt);
    }
    validate_request(pin, binding, &request, request.now)?;
    // A pending exact operation has no consumable current view. Check its
    // parent's static identity in the owner's recovered registry, then let the
    // existing owner authenticate and resume its durable transaction. This
    // path does not turn the recovery registry into a usable-model capability.
    let current = if owner.recovery_required() == Some(&request.operation_id) {
        None
    } else {
        Some(
            owner
                .current_registry_view(request.now)
                .map_err(CellRidgeArtifactErrorV1::Owner)?,
        )
    };
    let registry = current
        .as_ref()
        .map_or(owner.registry(), VerifiedCurrentRegistryViewV1::registry);
    validate_parent(pin, registry, owner.withdrawal_registry(), request.now)?;
    if let Some(current) = current {
        owner
            .revalidate_current_registry_view(&current, request.now)
            .map_err(CellRidgeArtifactErrorV1::Owner)?;
    }
    owner
        .publish(request)
        .map_err(CellRidgeArtifactErrorV1::Owner)
}

/// Decode actual owner-published bytes after restart using retained expected
/// metadata and the original publication request. An old acknowledgement alone
/// is insufficient: the current registry must still admit the exact artifact.
/// Both manifest windows and all declared parent/source dependencies are checked.
pub(super) fn load(
    pin: &CellRidgeArtifactPinV1,
    binding: &ExpectedManifestBinding,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    snapshot: File,
    payload: File,
    now: u64,
) -> Result<LoadedCellRidgeArtifactV1, CellRidgeArtifactErrorV1> {
    validate_request(pin, binding, request, now)?;
    owner
        .withdrawal_registry()
        .admit_manifest(request.admission.validated_manifest.manifest.clone(), now)
        .map_err(CellRidgeArtifactErrorV1::Manifest)?;
    let acknowledged = owner
        .acknowledged_publication_receipt(request)
        .map_err(CellRidgeArtifactErrorV1::Owner)?
        .ok_or(CellRidgeArtifactErrorV1::Binding(
            "publication not acknowledged",
        ))?;
    let current = owner
        .current_registry_view(now)
        .map_err(CellRidgeArtifactErrorV1::Owner)?;
    validate_parent(pin, current.registry(), owner.withdrawal_registry(), now)?;
    if !current
        .registry()
        .records()
        .iter()
        .any(|record| record.chain_digest == acknowledged.registry_head_digest)
    {
        return Err(CellRidgeArtifactErrorV1::Binding(
            "acknowledged history absent",
        ));
    }
    let validated = &request.admission.validated_manifest;
    let m = &validated.manifest;
    let manifest = ArtifactManifest {
        artifact_id: m.artifact_id.clone(),
        kind: m.kind,
        generation: m.generation,
        predecessor_id: Some(pin.parent_artifact_id.clone()),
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
    .map_err(CellRidgeArtifactErrorV1::Pin)?;
    let head = decode_cell_head_payload_v1(loaded.bytes(), pin.head_digest)
        .map_err(CellRidgeArtifactErrorV1::Payload)?;
    if loaded.bytes() != request.payload {
        return Err(CellRidgeArtifactErrorV1::Binding("owner payload readback"));
    }
    owner
        .revalidate_current_registry_view(&current, now)
        .map_err(CellRidgeArtifactErrorV1::Owner)?;
    let trust_digest = current.trust_digest();
    let storage_binding = current.receipt().binding;
    let mut cache = RevalidatingCandidate::new(loaded);
    cache
        .with_current(current, now, |_| ())
        .map_err(CellRidgeArtifactErrorV1::Pin)?;
    Ok(LoadedCellRidgeArtifactV1 {
        pin: pin.clone(),
        head,
        manifest: validated.clone(),
        cache: Some(cache),
        trust_digest,
        storage_binding,
    })
}

pub struct LoadedCellRidgeArtifactV1 {
    pin: CellRidgeArtifactPinV1,
    head: CellHeadV1,
    manifest: ValidatedArtifactManifestV2,
    cache: Option<RevalidatingCandidate>,
    trust_digest: Digest32,
    storage_binding: Digest32,
}

impl LoadedCellRidgeArtifactV1 {
    /// Bounded read-only use after current registry validation. An error closes
    /// this consumer. Effects still require the existing FinalUse owner guard.
    pub fn with_head<T>(
        &mut self,
        owner: &LearningArtifactOwnerService,
        now: u64,
        consume: impl FnOnce(&CellHeadV1) -> T,
    ) -> Result<T, CellRidgeArtifactErrorV1> {
        let mut cache = self
            .cache
            .take()
            .ok_or(CellRidgeArtifactErrorV1::Binding("consumer closed"))?;
        if owner
            .withdrawal_registry()
            .admit_manifest(self.manifest.manifest.clone(), now)
            .map_err(CellRidgeArtifactErrorV1::Manifest)?
            != self.manifest
        {
            return Err(CellRidgeArtifactErrorV1::Binding("manifest changed"));
        }
        let current = owner
            .current_registry_view(now)
            .map_err(CellRidgeArtifactErrorV1::Owner)?;
        if current.trust_digest() != self.trust_digest
            || current.receipt().binding != self.storage_binding
        {
            return Err(CellRidgeArtifactErrorV1::Binding("artifact owner changed"));
        }
        validate_parent(
            &self.pin,
            current.registry(),
            owner.withdrawal_registry(),
            now,
        )?;
        owner
            .revalidate_current_registry_view(&current, now)
            .map_err(CellRidgeArtifactErrorV1::Owner)?;
        let value = cache
            .with_current(current, now, |_| consume(&self.head))
            .map_err(CellRidgeArtifactErrorV1::Pin)?;
        self.cache = Some(cache);
        Ok(value)
    }
}

fn validate_request(
    pin: &CellRidgeArtifactPinV1,
    binding: &ExpectedManifestBinding,
    request: &LearningArtifactPublishRequestV1,
    now: u64,
) -> Result<(), CellRidgeArtifactErrorV1> {
    let parent = &pin.parent_manifest.manifest;
    if validate_artifact_manifest_v2(parent.clone(), now)
        .map_err(CellRidgeArtifactErrorV1::Manifest)?
        != pin.parent_manifest
        || parent.artifact_id != pin.parent_artifact_id
        || parent.kind != ArtifactKind::Parameters
        || parent.generation != pin.update.from_generation
        || parent.bytes_digest != pin.parent_head_digest
    {
        return Err(CellRidgeArtifactErrorV1::Binding(
            "parent manifest identity",
        ));
    }
    let validated = &request.admission.validated_manifest;
    if validate_artifact_manifest_v2(validated.manifest.clone(), now)
        .map_err(CellRidgeArtifactErrorV1::Manifest)?
        != *validated
    {
        return Err(CellRidgeArtifactErrorV1::Binding("manifest identity"));
    }
    let m = &validated.manifest;
    let r = &pin.update;
    let head = decode_cell_head_payload_v1(&request.payload, pin.head_digest)
        .map_err(CellRidgeArtifactErrorV1::Payload)?;
    if r.from_generation.get().checked_add(1) != Some(r.candidate_generation.get())
        || head.generation() != r.candidate_generation
        || head.cell_id() != &r.scope.cell_id
        || head.encoder_digest() != pin.encoder_digest
        || request.operation_id != r.proposal_id
        || m.artifact_id != r.proposal_id
        || m.kind != ArtifactKind::Parameters
        || m.generation != r.candidate_generation
        || m.provenance_mode != ProvenanceModeV1::DatasetDerived
        || m.source_dataset_digests != binding.source_dataset_digests
        || m.predecessor_ids != [pin.parent_artifact_id.clone()]
        || m.rollback_predecessor.as_ref() != Some(&pin.parent_artifact_id)
        || m.bytes_digest != pin.head_digest
        || m.encoded_size_bytes != request.payload.len() as u64
        || m.compatibility_digest != binding.compatibility_digest
        // The existing registry preserves the parent's objective class across
        // generations. The generation-specific training contract remains bound
        // separately by the compatibility digest above.
        || m.objective_class_digest != parent.objective_class_digest
        || m.normalization_digest != pin.normalization_digest
        || m.schema_profile_digest != pin.schema_profile_digest()
        || m.lineage_digests != binding.lineage_digests
    {
        return Err(CellRidgeArtifactErrorV1::Binding(
            "candidate manifest binding",
        ));
    }
    Ok(())
}

fn validate_parent(
    pin: &CellRidgeArtifactPinV1,
    registry: &ArtifactRegistry,
    withdrawals: &DatasetWithdrawalRegistry,
    now: u64,
) -> Result<(), CellRidgeArtifactErrorV1> {
    if withdrawals
        .admit_manifest(pin.parent_manifest.manifest.clone(), now)
        .map_err(CellRidgeArtifactErrorV1::Manifest)?
        != pin.parent_manifest
    {
        return Err(CellRidgeArtifactErrorV1::Binding(
            "parent manifest identity",
        ));
    }
    let parent = registry
        .manifest(&pin.parent_artifact_id)
        .ok_or(CellRidgeArtifactErrorV1::Binding("parent artifact absent"))?;
    if !registry.is_eligible(&pin.parent_artifact_id)
        || parent.kind != ArtifactKind::Parameters
        || parent.generation != pin.update.from_generation
        || parent.content_digest != pin.parent_head_digest
        || parent.encoded_size_bytes != pin.parent_manifest.manifest.encoded_size_bytes
    {
        return Err(CellRidgeArtifactErrorV1::Binding(
            "parent bytes or generation",
        ));
    }
    if parent.support_digest != pin.parent_manifest.manifest_digest {
        return Err(CellRidgeArtifactErrorV1::Binding("parent V2 manifest"));
    }
    Ok(())
}
