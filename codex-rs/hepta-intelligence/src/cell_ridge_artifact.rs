//! Native ridge candidates on the existing signed artifact-owner path.
//!
//! Publication is Candidate/DENY_ALL. The host still owns current capture Replay
//! permission, independent evaluation, selection and FinalUse. A head digest is
//! not a complete encoder/router/runtime/release bundle or a useful-work proof.

use std::fmt;
use std::fs::File;

use codex_hepta_learning_artifacts::ArtifactClosureError;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_artifacts::DatasetWithdrawalRegistry;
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
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellHeadPayloadErrorV1;
use codex_hepta_neuron::CellHeadRidgeLearnerV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::CellUpdateRequestV1;
use codex_hepta_neuron::decode_cell_head_payload_v1;
use codex_hepta_neuron::encode_cell_head_payload_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Independently retained expected metadata for cold readback. These fields are
/// claims until checked against the actual signed current registry and payload.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRidgeArtifactPinV1 {
    pub update: CellUpdateRequestV1,
    pub definition_digest: Digest32,
    pub normalization_digest: Digest32,
    pub encoder_digest: Digest32,
    pub parent_artifact_id: StableId,
    pub parent_head_digest: Digest32,
    pub parent_manifest: ValidatedArtifactManifestV2,
    pub head_digest: Digest32,
}

impl CellRidgeArtifactPinV1 {
    /// The ridge prior retains every declared parent dataset dependency. The
    /// numeric snapshot is an additional input, not a replacement for lineage.
    /// The existing V2 source-count bound still applies at publication.
    pub fn source_dataset_digests(&self) -> Vec<Digest32> {
        let mut sources = self.parent_manifest.manifest.source_dataset_digests.clone();
        sources.push(self.update.dataset_digest);
        sources.sort_unstable();
        sources.dedup();
        sources
    }

    pub fn compatibility_digest(&self) -> Digest32 {
        let r = &self.update;
        let mut parameters = Vec::new();
        parameters.extend_from_slice(&(r.trainable_parameters.len() as u64).to_be_bytes());
        for parameter in &r.trainable_parameters {
            parameters.extend_from_slice(&(parameter.as_str().len() as u64).to_be_bytes());
            parameters.extend_from_slice(parameter.as_str().as_bytes());
        }
        let sources = self.source_dataset_digests();
        let mut source_bytes = (sources.len() as u64).to_be_bytes().to_vec();
        for source in sources {
            source_bytes.extend_from_slice(source.as_array());
        }
        Digest32::of_parts(&[
            b"hepta.cell-ridge.artifact-binding.v1",
            &(r.proposal_id.as_str().len() as u64).to_be_bytes(),
            r.proposal_id.as_str().as_bytes(),
            r.scope.digest().as_array(),
            &(self.parent_artifact_id.as_str().len() as u64).to_be_bytes(),
            self.parent_artifact_id.as_str().as_bytes(),
            self.parent_head_digest.as_array(),
            self.parent_manifest.manifest_digest.as_array(),
            self.head_digest.as_array(),
            self.definition_digest.as_array(),
            self.normalization_digest.as_array(),
            self.encoder_digest.as_array(),
            r.base_bundle_digest.as_array(),
            r.source_frontier.as_array(),
            r.dataset_digest.as_array(),
            r.credit_profile_digest.as_array(),
            r.trainable_mask_digest.as_array(),
            &r.from_generation.get().to_be_bytes(),
            &r.candidate_generation.get().to_be_bytes(),
            &r.dataset_bytes.to_be_bytes(),
            &r.budget.maximum_dataset_bytes.to_be_bytes(),
            &r.budget.maximum_steps.to_be_bytes(),
            &r.budget.maximum_elapsed_micros.to_be_bytes(),
            &r.budget.maximum_working_bytes.to_be_bytes(),
            &parameters,
            &source_bytes,
        ])
    }

    pub fn schema_profile_digest(&self) -> Digest32 {
        Digest32::of_bytes(b"hepta.neuron.cell-head.v1")
    }

    pub fn lineage_digests(&self) -> Vec<Digest32> {
        let mut values = vec![
            self.definition_digest,
            self.parent_head_digest,
            self.parent_manifest.manifest_digest,
            self.head_digest,
            self.update.base_bundle_digest,
            self.update.source_frontier,
            self.compatibility_digest(),
        ];
        values.sort_unstable();
        values.dedup();
        values
    }
}

pub struct CellRidgeArtifactV1 {
    pin: CellRidgeArtifactPinV1,
    payload: Vec<u8>,
}

impl CellRidgeArtifactV1 {
    /// A complete canonical V2 parent is required; a legacy head hash alone is
    /// insufficient. Publication checks this metadata commitment against the
    /// actual owner registry before inheriting its declared source dependencies.
    pub fn from_learner(
        learner: &CellHeadRidgeLearnerV1<'_>,
        update: &CellUpdateRequestV1,
        parent_manifest: ValidatedArtifactManifestV2,
    ) -> Result<Self, CellRidgeArtifactErrorV1> {
        let candidate = learner
            .readback(update)
            .map_err(CellRidgeArtifactErrorV1::Update)?
            .ok_or(CellRidgeArtifactErrorV1::Binding("no completed candidate"))?;
        let input = learner.input_binding();
        let parent = &parent_manifest.manifest;
        if validate_artifact_manifest_v2(parent.clone(), parent.created_at)
            .map_err(CellRidgeArtifactErrorV1::Manifest)?
            != parent_manifest
            || parent.kind != ArtifactKind::Parameters
            || parent.generation != update.from_generation
            || parent.bytes_digest != learner.prior_head().head_digest()
            || parent.encoded_size_bytes
                != encode_cell_head_payload_v1(learner.prior_head()).len() as u64
        {
            return Err(CellRidgeArtifactErrorV1::Binding(
                "parent manifest identity",
            ));
        }
        Ok(Self {
            pin: CellRidgeArtifactPinV1 {
                update: update.clone(),
                definition_digest: input.definition_digest,
                normalization_digest: input.normalization_digest,
                encoder_digest: candidate.head.encoder_digest(),
                parent_artifact_id: parent.artifact_id.clone(),
                parent_head_digest: learner.prior_head().head_digest(),
                parent_manifest,
                head_digest: candidate.head.head_digest(),
            },
            payload: encode_cell_head_payload_v1(&candidate.head),
        })
    }
    pub fn pin(&self) -> &CellRidgeArtifactPinV1 {
        &self.pin
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
}

#[derive(Debug)]
pub enum CellRidgeArtifactErrorV1 {
    Binding(&'static str),
    Update(CellExecutionError),
    Payload(CellHeadPayloadErrorV1),
    Manifest(ArtifactClosureError),
    Owner(LearningArtifactOwnerServiceError),
    Pin(PinnedCandidateLoadError),
}
impl fmt::Display for CellRidgeArtifactErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellRidgeArtifactErrorV1 {}

/// Caller revalidates capture/feature permission separately. The signed owner
/// authenticates its writer/head and actual withdrawal admission; this helper
/// never creates a signer, substitutes a receipt, or installs live weights.
pub fn publish_cell_ridge_artifact_v1(
    artifact: &CellRidgeArtifactV1,
    owner: &mut LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
) -> Result<ArtifactPublicationReceiptV1, CellRidgeArtifactErrorV1> {
    validate_request(&artifact.pin, &request, request.admission.admitted_at)?;
    if request.payload != artifact.payload {
        return Err(CellRidgeArtifactErrorV1::Binding("candidate payload"));
    }
    // Exact terminal retry reconciles historical publication before asking for
    // a fresh parent. It grants no usable head after later source withdrawal.
    if let Some(receipt) = owner
        .acknowledged_publication_receipt(&request)
        .map_err(CellRidgeArtifactErrorV1::Owner)?
    {
        return Ok(receipt);
    }
    validate_request(&artifact.pin, &request, request.now)?;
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
    validate_parent(
        &artifact.pin,
        registry,
        owner.withdrawal_registry(),
        request.now,
    )?;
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
pub fn load_cell_ridge_artifact_v1(
    pin: &CellRidgeArtifactPinV1,
    owner: &LearningArtifactOwnerService,
    request: &LearningArtifactPublishRequestV1,
    snapshot: File,
    payload: File,
    now: u64,
) -> Result<LoadedCellRidgeArtifactV1, CellRidgeArtifactErrorV1> {
    validate_request(pin, request, now)?;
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
        .with_current(current, |_| ())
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
            .with_current(current, |_| consume(&self.head))
            .map_err(CellRidgeArtifactErrorV1::Pin)?;
        self.cache = Some(cache);
        Ok(value)
    }
}

fn validate_request(
    pin: &CellRidgeArtifactPinV1,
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
        || m.source_dataset_digests != pin.source_dataset_digests()
        || m.predecessor_ids != [pin.parent_artifact_id.clone()]
        || m.rollback_predecessor.as_ref() != Some(&pin.parent_artifact_id)
        || m.bytes_digest != pin.head_digest
        || m.encoded_size_bytes != request.payload.len() as u64
        || m.compatibility_digest != pin.compatibility_digest()
        // The existing registry preserves the parent's objective class across
        // generations. The generation-specific training contract remains bound
        // separately by the compatibility digest above.
        || m.objective_class_digest != parent.objective_class_digest
        || m.normalization_digest != pin.normalization_digest
        || m.schema_profile_digest != pin.schema_profile_digest()
        || m.lineage_digests != pin.lineage_digests()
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

#[cfg(test)]
#[path = "cell_ridge_artifact_tests.rs"]
mod tests;
