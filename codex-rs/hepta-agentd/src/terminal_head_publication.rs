//! Durable publication and current-owner readback of an owner-fenced Cell head.
//! A published parameter payload remains separate from a runtime bundle or adoption.

#[path = "terminal_head_cold.rs"]
mod cold;
pub use cold::ColdTerminalHeadConsumerV1;
pub use cold::PreparedTerminalHeadProvenancePublicationV1;
pub use cold::RetainedTerminalHeadColdPinV1;
pub use cold::TerminalHeadColdErrorV1;
pub use cold::TerminalHeadColdFilesV1;
pub use cold::TerminalHeadProvenanceDraftV1;
pub use cold::load_terminal_head_cold_v1;
pub use cold::terminal_head_provenance_schema_digest_v1;

use std::fs::File;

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
use codex_hepta_learning_artifacts::load_pinned_candidate;
use codex_hepta_learning_artifacts::validate_artifact_manifest_v2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ProductionLedgerError;
use codex_hepta_neuron::CellHeadDecodeErrorV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::SharedFeatureBatchV1;
use codex_hepta_neuron::decode_cell_head_canonical_v1;
use codex_hepta_types::Digest32;

use crate::terminal_head_update::PreparedTerminalHeadUpdateV1;

#[derive(Debug, thiserror::Error)]
pub enum TerminalHeadPublicationErrorV1 {
    #[error("terminal head publication binding: {0}")]
    Binding(&'static str),
    #[error("artifact manifest: {0}")]
    Manifest(#[from] ArtifactClosureError),
    #[error("artifact owner: {0}")]
    Owner(#[from] LearningArtifactOwnerServiceError),
    #[error("source owner: {0}")]
    Source(#[from] ProductionLedgerError),
    #[error("pinned artifact: {0}")]
    Pin(#[from] PinnedCandidateLoadError),
    #[error("head payload: {0}")]
    Decode(#[from] CellHeadDecodeErrorV1),
    #[error("head evaluation: {0}")]
    Head(#[from] CellHeadError),
}

/// Identifier for the strict, existing canonical V1 head payload format.
pub fn cell_head_payload_schema_digest_v1() -> Digest32 {
    Digest32::of_bytes(b"hepta.neuron.cell-head.v1")
}

pub struct PreparedTerminalHeadPublicationV1 {
    prepared: PreparedTerminalHeadUpdateV1,
    request: LearningArtifactPublishRequestV1,
}

pub struct PublishedTerminalHeadV1 {
    prepared: PreparedTerminalHeadUpdateV1,
    manifest: ValidatedArtifactManifestV2,
    receipt: ArtifactPublicationReceiptV1,
    storage_binding: Digest32,
    trust_digest: Digest32,
}

pub struct LoadedPublishedTerminalHeadV1 {
    manifest: ValidatedArtifactManifestV2,
    dataset: DatasetSnapshotReceiptV3,
    head: CellHeadV1,
    cache: Option<RevalidatingCandidate>,
    storage_binding: Digest32,
    trust_digest: Digest32,
}

impl PreparedTerminalHeadPublicationV1 {
    /// The code digest is supplied by the host's pinned training deployment.
    /// Runtime/device/normalization are the definition actually checked by Cell.
    pub fn prepare(
        prepared: PreparedTerminalHeadUpdateV1,
        expected_training_code_digest: Digest32,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<Self, TerminalHeadPublicationErrorV1> {
        let validated = &request.admission.validated_manifest;
        if validate_artifact_manifest_v2(validated.manifest.clone(), request.admission.admitted_at)?
            != *validated
        {
            return Err(TerminalHeadPublicationErrorV1::Binding("manifest digest"));
        }
        let manifest = &validated.manifest;
        let candidate = prepared.candidate();
        if request.payload != prepared.payload()
            || manifest.bytes_digest != candidate.candidate_artifact_digest
            || manifest.bytes_digest != Digest32::of_bytes(prepared.payload())
            || manifest.encoded_size_bytes != prepared.payload().len() as u64
        {
            return Err(TerminalHeadPublicationErrorV1::Binding(
                "exact candidate payload",
            ));
        }
        if manifest.artifact_id != *prepared.artifact_id()
            || manifest.producer_id != *prepared.producer_id()
            || manifest.kind != ArtifactKind::Parameters
            || manifest.generation != prepared.head().generation()
            || manifest.generation != candidate.candidate_generation
            || manifest.provenance_mode != ProvenanceModeV1::DatasetDerived
            || manifest.source_dataset_digests != [candidate.dataset_digest]
            || manifest.objective_class_digest != prepared.dataset().snapshot.objective_digest
            || manifest.compatibility_digest != candidate.credit_profile_digest
            || manifest.schema_profile_digest != cell_head_payload_schema_digest_v1()
            || manifest.runtime_tuple_digest != prepared.runtime_digest()
            || manifest.device_profile_digest != prepared.device_digest()
            || manifest.normalization_digest != prepared.normalization_digest()
            || expected_training_code_digest.is_zero()
            || manifest.training_code_digest != expected_training_code_digest
        {
            return Err(TerminalHeadPublicationErrorV1::Binding(
                "candidate manifest",
            ));
        }
        if required_lineage(&prepared)
            .iter()
            .any(|d| d.is_zero() || !manifest.lineage_digests.contains(d))
        {
            return Err(TerminalHeadPublicationErrorV1::Binding("candidate lineage"));
        }
        Ok(Self { prepared, request })
    }

    /// Historical acknowledgment survives source withdrawal; it grants no use.
    pub fn acknowledged_receipt(
        &self,
        owner: &LearningArtifactOwnerService,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, TerminalHeadPublicationErrorV1> {
        Ok(owner.acknowledged_publication_receipt(&self.request)?)
    }

    pub fn publish(
        mut self,
        owner: &mut LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<PublishedTerminalHeadV1, TerminalHeadPublicationErrorV1> {
        let now = current_host_time(now)?;
        ledger.revalidate_dataset_snapshot(self.prepared.dataset(), now)?;
        self.request.now = now;
        let manifest = self.request.admission.validated_manifest.clone();
        let storage_binding = self.request.signed_current_head.binding;
        let trust_digest = owner.trust_digest();
        let receipt = owner.publish(self.request)?;
        Ok(PublishedTerminalHeadV1 {
            prepared: self.prepared,
            manifest,
            receipt,
            storage_binding,
            trust_digest,
        })
    }
}

fn required_lineage(prepared: &PreparedTerminalHeadUpdateV1) -> [Digest32; 11] {
    [
        prepared.head().head_digest(),
        prepared.head().encoder_digest(),
        prepared.original_definition_digest(),
        prepared.binding().base_bundle_digest,
        prepared.binding().source_frontier,
        prepared.binding().selected_artifact_digest,
        prepared.rows_digest(),
        prepared.source_profile_digest(),
        prepared.unit_profile_digest(),
        prepared.run_snapshot_digest(),
        prepared.candidate().trainable_mask_digest,
    ]
}

fn registry_manifest(validated: &ValidatedArtifactManifestV2) -> ArtifactManifest {
    let value = &validated.manifest;
    ArtifactManifest {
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
        support_digest: validated.manifest_digest,
        producer_id: value.producer_id.clone(),
        compatibility_digest: value.compatibility_digest,
        encoded_size_bytes: value.encoded_size_bytes,
    }
}

fn validate_source(
    owner: &LearningArtifactOwnerService,
    ledger: &LedgerWriter,
    dataset: &DatasetSnapshotReceiptV3,
    now: u64,
) -> Result<(), TerminalHeadPublicationErrorV1> {
    ledger.revalidate_dataset_snapshot(dataset, now)?;
    if owner
        .withdrawal_registry()
        .is_withdrawn(dataset.snapshot.dataset_digest)
    {
        return Err(TerminalHeadPublicationErrorV1::Binding("withdrawn dataset"));
    }
    Ok(())
}

fn current_host_time(not_before: u64) -> Result<u64, TerminalHeadPublicationErrorV1> {
    let now = crate::authbus_ingress::now_ms()
        .map_err(|_| TerminalHeadPublicationErrorV1::Binding("native clock unavailable"))?;
    if now < not_before {
        return Err(TerminalHeadPublicationErrorV1::Binding(
            "nonmonotonic host time",
        ));
    }
    Ok(now)
}

impl PublishedTerminalHeadV1 {
    pub fn receipt(&self) -> &ArtifactPublicationReceiptV1 {
        &self.receipt
    }

    /// Borrow the original owner-fenced update for pure bundle composition.
    /// This historical value grants no current-use, calibration or adoption authority.
    pub fn prepared_update(&self) -> &PreparedTerminalHeadUpdateV1 {
        &self.prepared
    }

    /// Read both durable files and strictly decode their actual pinned bytes.
    pub fn load(
        self,
        owner: &LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        snapshot: File,
        payload: File,
        now: u64,
    ) -> Result<LoadedPublishedTerminalHeadV1, TerminalHeadPublicationErrorV1> {
        validate_source(owner, ledger, self.prepared.dataset(), now)?;
        let current = owner.current_registry_view(now)?;
        if current.receipt().binding != self.storage_binding
            || current.trust_digest() != self.trust_digest
        {
            return Err(TerminalHeadPublicationErrorV1::Binding("publication owner"));
        }
        if validate_artifact_manifest_v2(self.manifest.manifest.clone(), now)? != self.manifest {
            return Err(TerminalHeadPublicationErrorV1::Binding("manifest digest"));
        }
        let manifest = registry_manifest(&self.manifest);
        if !current
            .registry()
            .records()
            .iter()
            .any(|record| record.chain_digest == self.receipt.registry_head_digest)
            || current.registry().manifest(&manifest.artifact_id) != Some(&manifest)
        {
            return Err(TerminalHeadPublicationErrorV1::Binding(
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
        if candidate.bytes() != self.prepared.payload() {
            return Err(TerminalHeadPublicationErrorV1::Binding("loaded payload"));
        }
        let head =
            decode_cell_head_canonical_v1(candidate.bytes(), self.manifest.manifest.bytes_digest)?;
        let now = current_host_time(now)?;
        validate_source(owner, ledger, self.prepared.dataset(), now)?;
        validate_artifact_manifest_v2(self.manifest.manifest.clone(), now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        let mut cache = RevalidatingCandidate::new(candidate);
        cache.with_current(current, |_| ())?;
        Ok(LoadedPublishedTerminalHeadV1 {
            manifest: self.manifest,
            dataset: self.prepared.dataset().clone(),
            head,
            cache: Some(cache),
            storage_binding: self.storage_binding,
            trust_digest: self.trust_digest,
        })
    }
}

impl LoadedPublishedTerminalHeadV1 {
    pub fn close(&mut self) {
        self.cache = None;
    }

    /// Bounded read-only inference under the current ledger and artifact owner.
    pub fn evaluate(
        &mut self,
        owner: &LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        batch: &SharedFeatureBatchV1,
        now: u64,
    ) -> Result<CellHeadOutputV1, TerminalHeadPublicationErrorV1> {
        let mut cache = self
            .cache
            .take()
            .ok_or(PinnedCandidateLoadError::Unavailable)?;
        validate_source(owner, ledger, &self.dataset, now)?;
        let current = owner.current_registry_view(now)?;
        if current.receipt().binding != self.storage_binding
            || current.trust_digest() != self.trust_digest
            || validate_artifact_manifest_v2(self.manifest.manifest.clone(), now)? != self.manifest
        {
            return Err(TerminalHeadPublicationErrorV1::Binding(
                "current publication",
            ));
        }
        let now = current_host_time(now)?;
        validate_source(owner, ledger, &self.dataset, now)?;
        validate_artifact_manifest_v2(self.manifest.manifest.clone(), now)?;
        owner.revalidate_current_registry_view(&current, now)?;
        let output = cache.with_current(current, |_| self.head.evaluate(batch))??;
        self.cache = Some(cache);
        Ok(output)
    }
}

#[cfg(all(test, target_os = "linux"))]
#[path = "terminal_head_publication_tests.rs"]
mod tests;
