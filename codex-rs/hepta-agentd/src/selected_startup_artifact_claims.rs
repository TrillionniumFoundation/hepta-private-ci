//! Bounded public Artifact claims. Verified owner bindings are never decoded.
use super::*;
use codex_hepta_learning_artifacts::LearningArtifactManifestV2;
use codex_hepta_learning_artifacts::ProvenanceModeV1;
use codex_hepta_learning_artifacts::SignedDatasetWithdrawalFrontierV1;

record!(SignedDatasetWithdrawalFrontierV1 {
    registry_id: StableId,
    withdrawal_scope_digest: Digest32,
    storage_binding: Digest32,
    statement_sequence: u64,
    predecessor_statement_digest: Digest32,
    records: u64,
    withdrawal_head_digest: Digest32,
    signer_id: StableId,
    signing_key_digest: Digest32,
    authority_epoch: u64,
    issued_at: u64,
    signature: [u8; 64]
});

impl Claim for ProvenanceModeV1 {
    fn read(value: &Value) -> ClaimResult<Self> {
        if value.as_str() == Some("dataset-derived") {
            Ok(Self::DatasetDerived)
        } else {
            Err(invalid(
                "selected ranker requires original dataset-derived provenance",
            ))
        }
    }
}

record!(TabularPayloadPinV1 {
    payload_digest: Digest32,
    artifact_digest: Digest32,
    objective_digest: Digest32,
    dataset_digest: Digest32,
    sensor_core_digest: Digest32,
    training_profile_digest: Digest32,
    generation: Generation
});
record!(ArtifactManifest { artifact_id: StableId, kind: ArtifactKind, generation: Generation, predecessor_id: Option<StableId>, content_digest: Digest32, objective_digest: Digest32, support_digest: Digest32, producer_id: StableId, compatibility_digest: Digest32, encoded_size_bytes: u64 });
record!(RegistrySnapshotReceipt {
    binding: Digest32,
    head_digest: Digest32,
    file_digest: Digest32,
    records: usize,
    encoded_bytes: usize
});

record!(LearningArtifactManifestV2 {
    artifact_id: StableId,
    kind: ArtifactKind,
    generation: Generation,
    provenance_mode: ProvenanceModeV1,
    source_dataset_digests: Vec<Digest32>,
    lineage_digests: Vec<Digest32>,
    predecessor_ids: Vec<StableId>,
    rollback_predecessor: Option<StableId>,
    bytes_digest: Digest32,
    encoded_size_bytes: u64,
    training_code_digest: Digest32,
    runtime_tuple_digest: Digest32,
    device_profile_digest: Digest32,
    objective_class_digest: Digest32,
    compatibility_digest: Digest32,
    schema_profile_digest: Digest32,
    normalization_digest: Digest32,
    producer_id: StableId,
    created_at: u64,
    expires_at: u64
});
