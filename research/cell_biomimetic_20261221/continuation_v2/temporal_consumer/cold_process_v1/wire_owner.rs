//! Saved public owner trust, original signed records and exact ACK request.
//! Deserialization never signs, publishes, renews a lease or repairs history.
use super::*;
use serde::{Deserialize, Serialize};
use wire::{Hash, generation, hash, require, signature, stable};
use wire_manifest::ManifestWire;

#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct SignerWire { id: String, key: Hash, numbers: [u64; 4], revoked: Option<u64> }
impl SignerWire {
    fn capture(v: &TrustedArtifactSignerV1) -> Self {
        Self { id: v.signer_id.to_string(), key: v.verifying_key,
            numbers: [v.minimum_authority_epoch, v.maximum_authority_epoch, v.valid_from, v.expires_at], revoked: v.revoked_at }
    }
    fn restore(&self) -> PipelineResult<TrustedArtifactSignerV1> {
        Ok(TrustedArtifactSignerV1 { signer_id: stable(&self.id)?, verifying_key: self.key,
            minimum_authority_epoch: self.numbers[0], maximum_authority_epoch: self.numbers[1],
            valid_from: self.numbers[2], expires_at: self.numbers[3], revoked_at: self.revoked })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct TrustWire { registry: String, hashes: [Hash; 2], numbers: [u64; 2], writers: Vec<SignerWire>, heads: Vec<SignerWire> }
impl TrustWire {
    fn capture(v: &ArtifactOwnerTrustV1) -> Self {
        Self { registry: v.registry_id.to_string(), hashes: [v.withdrawal_scope_digest, v.genesis_predecessor_head_digest].map(Digest32::into_array),
            numbers: [v.minimum_registry_generation.get(), v.minimum_authority_epoch],
            writers: v.writer_signers.iter().map(SignerWire::capture).collect(), heads: v.head_signers.iter().map(SignerWire::capture).collect() }
    }
    fn restore(&self) -> PipelineResult<ArtifactOwnerTrustV1> {
        require(self.writers.len() <= 32 && self.heads.len() <= 32, "bounded retained owner trust")?;
        Ok(ArtifactOwnerTrustV1 { registry_id: stable(&self.registry)?, withdrawal_scope_digest: hash(self.hashes[0]),
            genesis_predecessor_head_digest: hash(self.hashes[1]), minimum_registry_generation: generation(self.numbers[0])?,
            minimum_authority_epoch: self.numbers[1], writer_signers: self.writers.iter().map(SignerWire::restore).collect::<PipelineResult<_>>()?,
            head_signers: self.heads.iter().map(SignerWire::restore).collect::<PipelineResult<_>>()? })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct HeadWire { ids: [String; 2], hashes: [Hash; 5], numbers: [u64; 4], signature: Vec<u8> }
impl HeadWire {
    pub fn capture(v: &SignedCurrentArtifactHeadV1) -> Self {
        Self { ids: [v.witness.registry_id.to_string(), v.witness.signer_id.to_string()],
            hashes: [v.withdrawal_scope_digest, v.binding, v.witness.head_digest, v.witness.predecessor_head_digest, v.witness.signing_key_digest].map(Digest32::into_array),
            numbers: [v.witness.generation.get(), v.witness.authority_epoch, v.witness.issued_at, v.witness.expires_at], signature: v.signature.to_vec() }
    }
    pub fn restore(&self) -> PipelineResult<SignedCurrentArtifactHeadV1> {
        Ok(SignedCurrentArtifactHeadV1 { withdrawal_scope_digest: hash(self.hashes[0]), binding: hash(self.hashes[1]),
            witness: RegistryHeadWitnessV1 { registry_id: stable(&self.ids[0])?, signer_id: stable(&self.ids[1])?,
                generation: generation(self.numbers[0])?, authority_epoch: self.numbers[1], issued_at: self.numbers[2], expires_at: self.numbers[3],
                head_digest: hash(self.hashes[2]), predecessor_head_digest: hash(self.hashes[3]), signing_key_digest: hash(self.hashes[4]) },
            signature: signature(&self.signature)? })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct LeaseWire { ids: [String; 4], hashes: [Hash; 2], numbers: [u64; 4], signature: Vec<u8> }
impl LeaseWire {
    fn capture(v: &SignedArtifactWriterLeaseV1) -> Self {
        Self { ids: [v.lease_id.to_string(), v.producer_id.to_string(), v.registry_id.to_string(), v.signer_id.to_string()],
            hashes: [v.withdrawal_scope_digest, v.signing_key_digest].map(Digest32::into_array),
            numbers: [v.authority_epoch, v.lease_generation, v.issued_at, v.expires_at], signature: v.signature.to_vec() }
    }
    fn restore(&self) -> PipelineResult<SignedArtifactWriterLeaseV1> {
        Ok(SignedArtifactWriterLeaseV1 { lease_id: stable(&self.ids[0])?, producer_id: stable(&self.ids[1])?,
            registry_id: stable(&self.ids[2])?, signer_id: stable(&self.ids[3])?, withdrawal_scope_digest: hash(self.hashes[0]), signing_key_digest: hash(self.hashes[1]),
            authority_epoch: self.numbers[0], lease_generation: self.numbers[1], issued_at: self.numbers[2], expires_at: self.numbers[3], signature: signature(&self.signature)? })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct RequestWire {
    operation: String, manifest: ManifestWire, admission: [Hash; 3], admitted_at: u64,
    payload: Vec<u8>, head: HeadWire, predecessor: Hash, now: u64,
}
impl RequestWire {
    pub fn capture(v: &LearningArtifactPublishRequestV1) -> PipelineResult<Self> {
        require(!v.admission.authority.grants_any(), "retained admission does not grant")?;
        Ok(Self { operation: v.operation_id.to_string(), manifest: ManifestWire::capture(&v.admission.validated_manifest)?,
            admission: [v.admission.withdrawal_scope_digest, v.admission.withdrawal_head_digest, v.admission.admission_digest].map(Digest32::into_array),
            admitted_at: v.admission.admitted_at, payload: v.payload.clone(), head: HeadWire::capture(&v.signed_current_head),
            predecessor: v.expected_registry_predecessor_head.into_array(), now: v.now })
    }
    pub fn restore(&self) -> PipelineResult<LearningArtifactPublishRequestV1> {
        require(self.payload.len() <= 1_048_576, "bounded retained publication payload")?;
        let admission = WithdrawalBoundArtifactAdmissionV3 { validated_manifest: self.manifest.restore()?,
            withdrawal_scope_digest: hash(self.admission[0]), withdrawal_head_digest: hash(self.admission[1]),
            admission_digest: hash(self.admission[2]), admitted_at: self.admitted_at, authority: AuthorityPosture::DENY_ALL };
        verify_artifact_admission_v3(&admission, hash(self.admission[1]), self.now)?;
        require(Digest32::of_bytes(&self.payload) == admission.validated_manifest.manifest.bytes_digest, "retained request payload")?;
        Ok(LearningArtifactPublishRequestV1 { operation_id: stable(&self.operation)?, admission,
            payload: self.payload.clone(), signed_current_head: self.head.restore()?,
            expected_registry_predecessor_head: hash(self.predecessor), now: self.now })
    }
}
#[derive(Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct OwnerWire {
    root: String, trust: TrustWire, lease: LeaseWire, current: HeadWire, binding: Hash, now: u64,
    withdrawal: [Hash; 4], withdrawal_counts: [usize; 2],
}
impl OwnerWire {
    pub fn capture(root: &Path, config: &LearningArtifactOwnerServiceConfigV1, current: &SignedCurrentArtifactHeadV1) -> PipelineResult<Self> {
        let w = write_dataset_withdrawal_snapshot_beneath(root, "withdrawals.snapshot", &config.withdrawal_registry, config.storage_binding)?;
        Ok(Self { root: config.root.to_str().ok_or("owner UTF-8 path")?.to_owned(), trust: TrustWire::capture(&config.trust),
            lease: LeaseWire::capture(&config.writer_lease), current: HeadWire::capture(current), binding: config.storage_binding.into_array(), now: config.now,
            withdrawal: [w.binding, w.scope_digest, w.head_digest, w.file_digest].map(Digest32::into_array), withdrawal_counts: [w.records, w.encoded_bytes] })
    }
    pub fn restore(&self, root: &Path) -> PipelineResult<LearningArtifactOwnerServiceConfigV1> {
        let owner_root = std::path::PathBuf::from(&self.root);
        require(owner_root.is_absolute() && std::fs::symlink_metadata(&owner_root)?.is_dir(), "original owner directory exists")?;
        let expected = DatasetWithdrawalSnapshotReceiptV1 { binding: hash(self.withdrawal[0]), scope_digest: hash(self.withdrawal[1]),
            head_digest: hash(self.withdrawal[2]), file_digest: hash(self.withdrawal[3]), records: self.withdrawal_counts[0], encoded_bytes: self.withdrawal_counts[1] };
        let withdrawal_registry = read_dataset_withdrawal_snapshot(wire::existing(&root.join("withdrawals.snapshot"))?, expected)?;
        Ok(LearningArtifactOwnerServiceConfigV1 { root: owner_root, trust: self.trust.restore()?, writer_lease: self.lease.restore()?,
            required_current_head: Some(self.current.restore()?), withdrawal_registry, storage_binding: hash(self.binding), now: self.now })
    }
}
