//! Exact PFT owner contract identity. This marker grants no authority.

use super::*;

pub(super) fn check_descriptor(
    operation: &StableId,
    admission: &WithdrawalBoundArtifactAdmissionV3,
    bytes: &[u8],
    verified: &VerifiedPftParameterShardsV1,
) -> Result<(), ArtifactOwnerHostError> {
    let binding = verified.binding();
    let manifest = &admission.validated_manifest.manifest;
    if *operation != binding.operation_id
        || Digest32::of_bytes(bytes) != verified.manifest_digest()
        || manifest.bytes_digest != verified.manifest_digest()
        || manifest.generation != binding.target_generation
        || manifest.training_code_digest != binding.training_code_digest
        || manifest.runtime_tuple_digest != binding.runtime_tuple_digest
        || manifest.source_dataset_digests != vec![binding.dataset_digest]
        || !matches!(
            manifest.kind,
            crate::ArtifactKind::Model | crate::ArtifactKind::Parameters
        )
        || manifest.provenance_mode != crate::ProvenanceModeV1::DatasetDerived
        || binding.outer_step_budget == 0
    {
        return Err(ArtifactOwnerHostError::IdentityConflict);
    }
    let mut required = vec![
        binding.request_digest,
        binding.graph_digest,
        binding.variable_metric_digest,
        binding.residual_metric_digest,
        binding.variable_layout_digest,
        binding.batch_measure_digest,
        binding.base_checkpoint_digest,
        binding.boundary_digest,
    ];
    for shard in verified.shards() {
        required.extend([shard.bytes_digest, shard.spec.layout_digest]);
    }
    if required
        .iter()
        .any(|digest| digest.is_zero() || !manifest.lineage_digests.contains(digest))
    {
        return Err(ArtifactOwnerHostError::ParameterShards(
            PftParameterShardErrorV1::MissingShardLineage,
        ));
    }
    Ok(())
}

pub(super) fn contract_bytes(
    intent: Digest32,
    admission: Digest32,
    verified: &VerifiedPftParameterShardsV1,
) -> Vec<u8> {
    let b = verified.binding();
    let mut bytes = b"hepta.pft.sharded-owner-contract.v1\0".to_vec();
    for digest in [
        intent,
        admission,
        verified.manifest_digest(),
        Digest32::of_bytes(b.operation_id.as_str().as_bytes()),
        b.request_digest,
        b.training_code_digest,
        b.runtime_tuple_digest,
        b.graph_digest,
        b.variable_metric_digest,
        b.residual_metric_digest,
        b.variable_layout_digest,
        b.batch_measure_digest,
        b.base_checkpoint_digest,
        b.dataset_digest,
        b.boundary_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        b.target_generation.get(),
        b.outer_step_budget,
        u64::from(b.logical_owners),
        b.trainable_parameters,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for shard in verified.shards() {
        let tag = match shard.spec.encoding {
            PftParameterEncodingV1::Float32LittleEndian => 1_u64,
            PftParameterEncodingV1::Float64LittleEndian => 2_u64,
        };
        for value in [u64::from(shard.spec.owner), shard.spec.parameters, tag] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        bytes.extend_from_slice(shard.spec.layout_digest.as_array());
        bytes.extend_from_slice(shard.bytes_digest.as_array());
    }
    bytes
}

pub(super) fn require_contract(path: &Path, expected: &[u8]) -> Result<(), ArtifactOwnerHostError> {
    match read_small_record(path, MAX_SMALL_RECORD_BYTES) {
        Ok(bytes) if bytes == expected => Ok(()),
        Ok(_) => Err(ArtifactOwnerHostError::IdentityConflict),
        Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => {
            Err(ArtifactOwnerHostError::LegacyShardedCheckpoint)
        }
        Err(error) => Err(error),
    }
}

impl From<PftParameterShardStorageErrorV1> for ArtifactOwnerHostError {
    fn from(value: PftParameterShardStorageErrorV1) -> Self {
        match value {
            PftParameterShardStorageErrorV1::Storage(error) => Self::Storage(error),
            PftParameterShardStorageErrorV1::Parameters(error) => Self::ParameterShards(error),
            PftParameterShardStorageErrorV1::Coverage
            | PftParameterShardStorageErrorV1::ReceiptMismatch
            | PftParameterShardStorageErrorV1::TotalPayloadCapacity => {
                Self::Storage(crate::ArtifactStorageError::PayloadMismatch)
            }
        }
    }
}
