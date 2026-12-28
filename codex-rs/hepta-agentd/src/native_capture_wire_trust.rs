//! Descriptor-only trust shape. Requests never choose this trust, and decoding
//! must be followed by the original root signature activation.

use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::LearningTrustDistributionV1;
use codex_hepta_learning_ledger::LearningTrustRootV1;
use codex_hepta_learning_ledger::SignedLearningTrustDistributionV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Deserializer;
use serde::Serialize;
use serde::Serializer;

use super::learning::Principal;
use super::learning::Role;
use super::scalars::*;

#[derive(Serialize, Deserialize)]
#[serde(remote = "LearningTrustRootV1", deny_unknown_fields)]
pub(super) struct Root {
    #[serde(with = "id")]
    root_id: StableId,
    #[serde(with = "digest")]
    scope_digest: Digest32,
    verifying_key: [u8; 32],
    valid_from: u64,
    expires_at: u64,
    revoked_at: Option<u64>,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "TrustedLearningSignerV1", deny_unknown_fields)]
struct Signer {
    #[serde(with = "Principal")]
    principal: AuthenticatedPrincipalV1,
    #[serde(with = "id")]
    controller_id: StableId,
    verifying_key: [u8; 32],
    #[serde(with = "roles")]
    roles: Vec<LearningEvidenceRoleV1>,
    revoked_at: Option<u64>,
}

mod roles {
    use super::*;
    #[derive(Serialize, Deserialize)]
    struct Value(#[serde(with = "Role")] LearningEvidenceRoleV1);
    pub fn serialize<S: Serializer>(
        values: &[LearningEvidenceRoleV1],
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        values
            .iter()
            .copied()
            .map(Value)
            .collect::<Vec<_>>()
            .serialize(serializer)
    }
    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> Result<Vec<LearningEvidenceRoleV1>, D::Error> {
        let values = Vec::<Value>::deserialize(deserializer)?;
        if !(1..=6).contains(&values.len()) {
            return Err(serde::de::Error::custom("learning role bound"));
        }
        Ok(values.into_iter().map(|value| value.0).collect())
    }
}

mod signers {
    use super::*;
    #[derive(Serialize, Deserialize)]
    struct Value(#[serde(with = "Signer")] TrustedLearningSignerV1);
    pub fn serialize<S: Serializer>(
        values: &[TrustedLearningSignerV1],
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        values
            .iter()
            .cloned()
            .map(Value)
            .collect::<Vec<_>>()
            .serialize(serializer)
    }
    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> Result<Vec<TrustedLearningSignerV1>, D::Error> {
        let values = Vec::<Value>::deserialize(deserializer)?;
        if !(1..=64).contains(&values.len()) {
            return Err(serde::de::Error::custom("learning signer bound"));
        }
        Ok(values.into_iter().map(|value| value.0).collect())
    }
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "LearningEvidenceTrustV1", deny_unknown_fields)]
struct Trust {
    #[serde(with = "digest")]
    scope_digest: Digest32,
    #[serde(with = "digest")]
    objective_digest: Digest32,
    authority_epoch: u64,
    #[serde(with = "signers")]
    signers: Vec<TrustedLearningSignerV1>,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "LearningTrustDistributionV1", deny_unknown_fields)]
struct Distribution {
    #[serde(with = "id")]
    distribution_id: StableId,
    generation: u64,
    effective_at: u64,
    #[serde(with = "Trust")]
    trust: LearningEvidenceTrustV1,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "SignedLearningTrustDistributionV1", deny_unknown_fields)]
pub(super) struct SignedDistribution {
    #[serde(with = "Distribution")]
    distribution: LearningTrustDistributionV1,
    #[serde(with = "id")]
    root_id: StableId,
    issued_at: u64,
    expires_at: u64,
    #[serde(with = "signature")]
    signature: [u8; 64],
}
