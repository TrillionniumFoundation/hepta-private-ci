//! Bounded JSON inputs for the existing artifact owner; not admission tokens.

use crate::shared_terminal_process_ledger::trust::id;
use crate::shared_terminal_process_ledger::trust::key;
use crate::shared_terminal_process_ledger::trust::parse;
use crate::shared_terminal_process_ledger::trust::signature;
use codex_hepta_learning_artifacts::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Deserializer;
use serde::de::Error;
use std::path::PathBuf;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Descriptor {
    pub schema: String,
    pub agent_id: String,
    pub spawn_generation: u64,
    pub workspace: PathBuf,
    pub root: PathBuf,
    #[serde(deserialize_with = "parse")]
    pub storage_binding: Digest32,
    #[serde(with = "Trust")]
    pub trust: ArtifactOwnerTrustV1,
    #[serde(with = "Lease")]
    pub writer_lease: SignedArtifactWriterLeaseV1,
    pub recovery: Recovery,
    pub withdrawals: PathBuf,
    #[serde(with = "WithdrawalReceipt")]
    pub withdrawal_receipt: DatasetWithdrawalSnapshotReceiptV1,
}

#[derive(Deserialize)]
#[serde(tag = "mode", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Recovery {
    Genesis,
    Resume {
        #[serde(with = "Head")]
        current: SignedCurrentArtifactHeadV1,
    },
}

#[derive(Deserialize)]
#[serde(remote = "ArtifactOwnerTrustV1", deny_unknown_fields)]
struct Trust {
    #[serde(deserialize_with = "id")]
    registry_id: StableId,
    #[serde(deserialize_with = "parse")]
    withdrawal_scope_digest: Digest32,
    #[serde(deserialize_with = "generation")]
    minimum_registry_generation: Generation,
    #[serde(deserialize_with = "parse")]
    genesis_predecessor_head_digest: Digest32,
    minimum_authority_epoch: u64,
    #[serde(deserialize_with = "signers")]
    writer_signers: Vec<TrustedArtifactSignerV1>,
    #[serde(deserialize_with = "signers")]
    head_signers: Vec<TrustedArtifactSignerV1>,
}

#[derive(Deserialize)]
#[serde(remote = "TrustedArtifactSignerV1", deny_unknown_fields)]
struct Signer {
    #[serde(deserialize_with = "id")]
    signer_id: StableId,
    #[serde(deserialize_with = "key")]
    verifying_key: [u8; 32],
    minimum_authority_epoch: u64,
    maximum_authority_epoch: u64,
    valid_from: u64,
    expires_at: u64,
    revoked_at: Option<u64>,
}

#[derive(Deserialize)]
#[serde(remote = "SignedArtifactWriterLeaseV1", deny_unknown_fields)]
struct Lease {
    #[serde(deserialize_with = "id")]
    lease_id: StableId,
    #[serde(deserialize_with = "id")]
    producer_id: StableId,
    #[serde(deserialize_with = "id")]
    registry_id: StableId,
    #[serde(deserialize_with = "parse")]
    withdrawal_scope_digest: Digest32,
    #[serde(deserialize_with = "id")]
    signer_id: StableId,
    #[serde(deserialize_with = "parse")]
    signing_key_digest: Digest32,
    authority_epoch: u64,
    lease_generation: u64,
    issued_at: u64,
    expires_at: u64,
    #[serde(deserialize_with = "signature")]
    signature: [u8; 64],
}

#[derive(Deserialize)]
#[serde(remote = "SignedCurrentArtifactHeadV1", deny_unknown_fields)]
struct Head {
    #[serde(deserialize_with = "parse")]
    withdrawal_scope_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    binding: Digest32,
    #[serde(with = "Witness")]
    witness: RegistryHeadWitnessV1,
    #[serde(deserialize_with = "signature")]
    signature: [u8; 64],
}

#[derive(Deserialize)]
#[serde(remote = "RegistryHeadWitnessV1", deny_unknown_fields)]
struct Witness {
    #[serde(deserialize_with = "id")]
    registry_id: StableId,
    #[serde(deserialize_with = "generation")]
    generation: Generation,
    #[serde(deserialize_with = "parse")]
    head_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    predecessor_head_digest: Digest32,
    authority_epoch: u64,
    #[serde(deserialize_with = "id")]
    signer_id: StableId,
    #[serde(deserialize_with = "parse")]
    signing_key_digest: Digest32,
    issued_at: u64,
    expires_at: u64,
}

#[derive(Deserialize)]
#[serde(remote = "DatasetWithdrawalSnapshotReceiptV1", deny_unknown_fields)]
struct WithdrawalReceipt {
    #[serde(deserialize_with = "parse")]
    binding: Digest32,
    #[serde(deserialize_with = "parse")]
    scope_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    head_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    file_digest: Digest32,
    records: usize,
    encoded_bytes: usize,
}

fn generation<'de, D: Deserializer<'de>>(de: D) -> Result<Generation, D::Error> {
    Generation::new(u64::deserialize(de)?).map_err(D::Error::custom)
}

fn signers<'de, D: Deserializer<'de>>(de: D) -> Result<Vec<TrustedArtifactSignerV1>, D::Error> {
    #[derive(Deserialize)]
    struct Entry(#[serde(with = "Signer")] TrustedArtifactSignerV1);
    let entries = Vec::<Entry>::deserialize(de)?;
    if entries.is_empty() || entries.len() > 32 {
        return Err(D::Error::custom("one to 32 artifact signers required"));
    }
    Ok(entries.into_iter().map(|entry| entry.0).collect())
}
