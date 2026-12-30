//! Both candidate caches remain closed after ANY current-use failure.
use super::*;
use TerminalHeadColdErrorV1 as E;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::decode_cell_head_canonical_v1;
use std::fs::File;
/// Independently opened files; both snapshots must equal the SAME current owner cohort.
pub struct TerminalHeadColdFilesV1 {
    pub descriptor_snapshot: File,
    pub descriptor_payload: File,
    pub head_snapshot: File,
    pub head_payload: File,
}
/// Read-only numerical consumer. It does not expose a reconstructed Prepared value.
pub struct ColdTerminalHeadConsumerV1 {
    descriptor: TerminalHeadDescriptorV1,
    descriptor_manifest: ValidatedArtifactManifestV2,
    head: CellHeadV1,
    caches: Option<(RevalidatingCandidate, RevalidatingCandidate)>,
}
/// Require original ACK checkpoints plus exact content, cohort and live source owners.
/// The host owns trusted file opening and independently retained pin distribution.
pub fn load_terminal_head_cold_v1(
    pin: RetainedTerminalHeadColdPinV1,
    owner: &LearningArtifactOwnerService,
    ledger: &LedgerWriter,
    files: TerminalHeadColdFilesV1,
    now: u64,
) -> Result<ColdTerminalHeadConsumerV1, E> {
    let now = current_host_time(now)?;
    let descriptor_manifest = &pin.descriptor.admission.validated_manifest;
    if descriptor_manifest.manifest.encoded_size_bytes > MAX_DESCRIPTOR_BYTES as u64
        || descriptor_manifest.manifest.kind != ArtifactKind::Policy
        || descriptor_manifest.manifest.schema_profile_digest
            != terminal_head_provenance_schema_digest_v1()
    {
        return Err(E::Binding("descriptor bounded schema"));
    }
    let head_view = owner
        .current_registry_view(now)
        .map_err(TerminalHeadPublicationErrorV1::from)?;
    if head_view.receipt().binding != pin.descriptor.signed_current_head.binding {
        return Err(E::Binding("retained descriptor owner"));
    }
    let descriptor_candidate = load_pinned_candidate(
        files.descriptor_snapshot,
        files.descriptor_payload,
        PinnedCandidateSpec {
            registry_receipt: head_view.receipt(),
            manifest: registry_manifest(descriptor_manifest),
        },
    )
    .map_err(TerminalHeadPublicationErrorV1::from)?;
    let descriptor = codec::decode_descriptor(
        descriptor_candidate.bytes(),
        descriptor_manifest.manifest.bytes_digest,
        now,
    )?;
    validate_descriptor_manifest(
        &descriptor,
        &pin.descriptor.admission,
        descriptor_candidate.bytes(),
        now,
    )?;
    validate_descriptor(&descriptor, owner, ledger, now)?;
    let manifest = registry_manifest(&descriptor.head.admission.validated_manifest);
    let head_candidate = load_pinned_candidate(
        files.head_snapshot,
        files.head_payload,
        PinnedCandidateSpec {
            registry_receipt: head_view.receipt(),
            manifest,
        },
    )
    .map_err(TerminalHeadPublicationErrorV1::from)?;
    require_ack(
        owner,
        &descriptor.head.request(head_candidate.bytes()),
        &descriptor.head_ack,
    )?;
    require_ack(
        owner,
        &pin.descriptor.request(descriptor_candidate.bytes()),
        &pin.descriptor_ack,
    )?;
    for ack in [&descriptor.head_ack, &pin.descriptor_ack] {
        if !head_view
            .registry()
            .records()
            .iter()
            .any(|record| record.chain_digest == ack.registry_head_digest)
        {
            return Err(E::Binding("historical ACK ancestry"));
        }
    }
    let head = decode_cell_head_canonical_v1(
        head_candidate.bytes(),
        descriptor
            .head
            .admission
            .validated_manifest
            .manifest
            .bytes_digest,
    )
    .map_err(TerminalHeadPublicationErrorV1::from)?;
    if head.encoder_digest() != descriptor.source_bindings[1]
        || head.generation()
            != descriptor
                .head
                .admission
                .validated_manifest
                .manifest
                .generation
    {
        return Err(E::Binding("actual decoded head identity"));
    }
    let now = current_host_time(now)?;
    let descriptor_view = owner
        .current_registry_view(now)
        .map_err(TerminalHeadPublicationErrorV1::from)?;
    let now = current_host_time(now)?;
    validate_descriptor(&descriptor, owner, ledger, now)?;
    validate_descriptor_manifest(
        &descriptor,
        &pin.descriptor.admission,
        descriptor_candidate.bytes(),
        now,
    )?;
    validate_cohort(&descriptor, &head_view, &descriptor_view)?;
    owner
        .revalidate_current_registry_view(&head_view, now)
        .map_err(TerminalHeadPublicationErrorV1::from)?;
    owner
        .revalidate_current_registry_view(&descriptor_view, now)
        .map_err(TerminalHeadPublicationErrorV1::from)?;
    let mut head_cache = RevalidatingCandidate::new(head_candidate);
    let mut descriptor_cache = RevalidatingCandidate::new(descriptor_candidate);
    head_cache
        .with_current(head_view, |_| ())
        .map_err(TerminalHeadPublicationErrorV1::from)?;
    descriptor_cache
        .with_current(descriptor_view, |_| ())
        .map_err(TerminalHeadPublicationErrorV1::from)?;
    Ok(ColdTerminalHeadConsumerV1 {
        descriptor,
        descriptor_manifest: descriptor_manifest.clone(),
        head,
        caches: Some((head_cache, descriptor_cache)),
    })
}
fn validate_cohort(
    d: &TerminalHeadDescriptorV1,
    head: &VerifiedCurrentRegistryViewV1,
    descriptor: &VerifiedCurrentRegistryViewV1,
) -> Result<(), E> {
    if head.receipt() != descriptor.receipt()
        || head.trust_digest() != descriptor.trust_digest()
        || head.receipt().binding != d.storage_binding
        || head.trust_digest() != d.artifact_trust_digest
    {
        return Err(E::Binding("same current owner cohort required"));
    }
    Ok(())
}
impl ColdTerminalHeadConsumerV1 {
    pub fn close(&mut self) {
        self.caches = None;
    }
    pub fn head_manifest(&self) -> &ValidatedArtifactManifestV2 {
        &self.descriptor.head.admission.validated_manifest
    }
    pub fn descriptor_manifest(&self) -> &ValidatedArtifactManifestV2 {
        &self.descriptor_manifest
    }
    pub fn dataset(&self) -> &DatasetSnapshotReceiptV3 {
        &self.descriptor.dataset
    }
    /// Acquire fresh original-owner views on EACH bounded numerical use.
    pub fn evaluate(
        &mut self,
        owner: &LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        batch: &SharedFeatureBatchV1,
        now: u64,
    ) -> Result<CellHeadOutputV1, E> {
        let caches = self
            .caches
            .take()
            .ok_or_else(|| E::Publication(PinnedCandidateLoadError::Unavailable.into()))?;
        let now = current_host_time(now)?;
        validate_descriptor(&self.descriptor, owner, ledger, now)?;
        let head_view = owner
            .current_registry_view(now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        let descriptor_view = owner
            .current_registry_view(now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        let now = current_host_time(now)?;
        validate_descriptor(&self.descriptor, owner, ledger, now)?;
        if validate_artifact_manifest_v2(self.descriptor_manifest.manifest.clone(), now)
            .map_err(TerminalHeadPublicationErrorV1::from)?
            != self.descriptor_manifest
        {
            return Err(E::Binding("current descriptor manifest"));
        }
        owner
            .revalidate_current_registry_view(&head_view, now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        owner
            .revalidate_current_registry_view(&descriptor_view, now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        self.caches = Some(caches);
        self.consume_current_cohort(head_view, descriptor_view, batch)
    }
    // Called only after production source/time/owner checks above. Its opaque inputs
    // still come exclusively from the existing artifact authority verifier.
    pub(super) fn consume_current_cohort(
        &mut self,
        head_view: VerifiedCurrentRegistryViewV1,
        descriptor_view: VerifiedCurrentRegistryViewV1,
        batch: &SharedFeatureBatchV1,
    ) -> Result<CellHeadOutputV1, E> {
        let (mut head_cache, mut descriptor_cache) = self
            .caches
            .take()
            .ok_or_else(|| E::Publication(PinnedCandidateLoadError::Unavailable.into()))?;
        validate_cohort(&self.descriptor, &head_view, &descriptor_view)?;
        head_cache
            .with_current(head_view, |_| ())
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        let output = descriptor_cache
            .with_current(descriptor_view, |_| self.head.evaluate(batch))
            .map_err(TerminalHeadPublicationErrorV1::from)?
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        self.caches = Some((head_cache, descriptor_cache));
        Ok(output)
    }
}
