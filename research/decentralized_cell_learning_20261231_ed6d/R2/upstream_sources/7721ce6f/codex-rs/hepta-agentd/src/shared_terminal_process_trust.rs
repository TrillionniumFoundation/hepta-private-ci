//! Strict bootstrap claims. Decoding does not activate trust or open an owner.

use std::fmt::Display;
use std::path::PathBuf;
use std::str::FromStr;

use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Deserializer;
use serde::de::Error;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Descriptor {
    pub schema: String,
    pub agent_id: String,
    pub spawn_generation: u64,
    pub workspace: PathBuf,
    pub ledger: PathBuf,
    pub witness: PathBuf,
    #[serde(deserialize_with = "parse")]
    pub binding: Digest32,
    pub max_records: usize,
    pub acknowledged_sequence: u64,
    #[serde(deserialize_with = "parse")]
    pub acknowledged_chain_digest: Digest32,
    pub required_trust_generation: u64,
    #[serde(with = "Root")]
    pub root: LearningTrustRootV1,
    #[serde(with = "SignedDistribution")]
    pub distribution: SignedLearningTrustDistributionV1,
}

#[derive(Deserialize)]
#[serde(remote = "LearningTrustRootV1", deny_unknown_fields)]
struct Root {
    #[serde(deserialize_with = "id")]
    root_id: StableId,
    #[serde(deserialize_with = "parse")]
    scope_digest: Digest32,
    #[serde(deserialize_with = "key")]
    verifying_key: [u8; 32],
    valid_from: u64,
    expires_at: u64,
    revoked_at: Option<u64>,
}

#[derive(Deserialize)]
#[serde(remote = "SignedLearningTrustDistributionV1", deny_unknown_fields)]
struct SignedDistribution {
    #[serde(with = "Distribution")]
    distribution: LearningTrustDistributionV1,
    #[serde(deserialize_with = "id")]
    root_id: StableId,
    issued_at: u64,
    expires_at: u64,
    #[serde(deserialize_with = "signature")]
    signature: [u8; 64],
}

#[derive(Deserialize)]
#[serde(remote = "LearningTrustDistributionV1", deny_unknown_fields)]
struct Distribution {
    #[serde(deserialize_with = "id")]
    distribution_id: StableId,
    generation: u64,
    effective_at: u64,
    #[serde(with = "Trust")]
    trust: LearningEvidenceTrustV1,
}

#[derive(Deserialize)]
#[serde(remote = "LearningEvidenceTrustV1", deny_unknown_fields)]
struct Trust {
    #[serde(deserialize_with = "parse")]
    scope_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    objective_digest: Digest32,
    authority_epoch: u64,
    #[serde(deserialize_with = "signers")]
    signers: Vec<TrustedLearningSignerV1>,
}

#[derive(Deserialize)]
#[serde(remote = "TrustedLearningSignerV1", deny_unknown_fields)]
struct Signer {
    #[serde(with = "Principal")]
    principal: AuthenticatedPrincipalV1,
    #[serde(deserialize_with = "id")]
    controller_id: StableId,
    #[serde(deserialize_with = "key")]
    verifying_key: [u8; 32],
    #[serde(deserialize_with = "roles")]
    roles: Vec<LearningEvidenceRoleV1>,
    revoked_at: Option<u64>,
}

#[derive(Deserialize)]
#[serde(remote = "AuthenticatedPrincipalV1", deny_unknown_fields)]
struct Principal {
    #[serde(deserialize_with = "id")]
    principal_id: StableId,
    #[serde(deserialize_with = "parse")]
    credential_chain_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    signing_key_digest: Digest32,
    #[serde(deserialize_with = "parse")]
    scope_digest: Digest32,
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
}

pub(crate) fn parse<'de, D: Deserializer<'de>, T: FromStr>(de: D) -> Result<T, D::Error>
where
    T::Err: Display,
{
    String::deserialize(de)?.parse().map_err(D::Error::custom)
}

pub(crate) fn id<'de, D: Deserializer<'de>>(de: D) -> Result<StableId, D::Error> {
    StableId::new(String::deserialize(de)?).map_err(D::Error::custom)
}

pub(crate) fn key<'de, D: Deserializer<'de>>(de: D) -> Result<[u8; 32], D::Error> {
    decode_hex(de)
}

pub(crate) fn signature<'de, D: Deserializer<'de>>(de: D) -> Result<[u8; 64], D::Error> {
    decode_hex(de)
}

fn decode_hex<'de, D: Deserializer<'de>, const N: usize>(de: D) -> Result<[u8; N], D::Error> {
    let value = String::deserialize(de)?;
    if value.len() != N * 2 || !value.is_ascii() {
        return Err(D::Error::custom("fixed-width hexadecimal bytes required"));
    }
    let mut result = [0; N];
    for (index, byte) in result.iter_mut().enumerate() {
        *byte =
            u8::from_str_radix(&value[index * 2..index * 2 + 2], 16).map_err(D::Error::custom)?;
    }
    Ok(result)
}

fn signers<'de, D: Deserializer<'de>>(de: D) -> Result<Vec<TrustedLearningSignerV1>, D::Error> {
    #[derive(Deserialize)]
    struct Entry(#[serde(with = "Signer")] TrustedLearningSignerV1);
    let entries = Vec::<Entry>::deserialize(de)?;
    if entries.is_empty() || entries.len() > 64 {
        return Err(D::Error::custom("one to 64 trusted signers required"));
    }
    Ok(entries.into_iter().map(|entry| entry.0).collect())
}

fn roles<'de, D: Deserializer<'de>>(de: D) -> Result<Vec<LearningEvidenceRoleV1>, D::Error> {
    Vec::<String>::deserialize(de)?
        .into_iter()
        .map(|role| match role.as_str() {
            "generator" => Ok(LearningEvidenceRoleV1::Generator),
            "observer" => Ok(LearningEvidenceRoleV1::Observer),
            "evaluator" => Ok(LearningEvidenceRoleV1::Evaluator),
            "credit_allocator" => Ok(LearningEvidenceRoleV1::CreditAllocator),
            "unlearning_authority" => Ok(LearningEvidenceRoleV1::UnlearningAuthority),
            "selector" => Ok(LearningEvidenceRoleV1::Selector),
            _ => Err(D::Error::custom("unknown learning role")),
        })
        .collect()
}
