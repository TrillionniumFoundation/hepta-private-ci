use crate::ProcessDriverError;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseIssuerTrustKey;
use codex_hepta_contracts::FinalUseRevocationConvergenceVerifier;
use codex_hepta_contracts::FinalUseRevocationFeedVerifier;
use codex_hepta_contracts::FinalUseRevocationNodeTrust;
use codex_hepta_contracts::FinalUseTrustKey;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_fleet::FleetEffectKindV1;
use codex_hepta_fleet::FleetRevocationSnapshotV1;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;

pub const FLEET_PROCESS_ADMISSION_SCHEMA_VERSION: u32 = 2;
pub const MAX_FLEET_PROCESS_ADMISSION_PROFILE_BYTES: u64 =
    super::fleet_profile_file::MAX_PROFILE_BYTES;
const MAX_ASSIGNMENTS: usize = 256 * 4;
const MAX_TRUST_KEYS: usize = 8;

/// Pinned configuration is separated from refreshable signed input. A running
/// Supervisor never changes this trust digest when the profile is republished.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct FleetAdmissionTrustConfigV2 {
    pub node_id: String,
    pub distributor_id: String,
    pub distributor_keys: Vec<TrustKeyConfigV2>,
    pub node_trust: Vec<NodeTrustConfigV2>,
    pub convergence_sla_ms: u64,
    pub authority_directory: PathBuf,
    pub clock_owner_id: String,
    pub final_use_state_directory: PathBuf,
    pub signer_id: String,
    pub issuer_keys: Vec<TrustKeyConfigV2>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct TrustKeyConfigV2 {
    pub key_id: String,
    pub verifying_key_hex: String,
    pub not_before_authority_epoch: u64,
    pub not_after_authority_epoch: u64,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct NodeTrustConfigV2 {
    pub node_id: String,
    pub keys: Vec<TrustKeyConfigV2>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct FleetProcessAssignmentV2 {
    pub kind: FleetEffectKindV1,
    pub agent_id: AgentId,
    pub agent_generation: u64,
    pub allocation_id: String,
    pub lease_generation: u64,
    pub host_id: String,
    pub host_generation: u64,
    pub semantic_digest: String,
    pub signed_final_use_grant: SignedFinalUseGrant,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct FleetProcessAdmissionProfileV2 {
    pub schema_version: u32,
    pub trust: FleetAdmissionTrustConfigV2,
    pub revocation_snapshot: FleetRevocationSnapshotV1,
    pub assignments: Vec<FleetProcessAssignmentV2>,
}

pub(super) fn load_profile(
    path: &Path,
) -> Result<FleetProcessAdmissionProfileV2, ProcessDriverError> {
    let bytes = super::fleet_profile_file::read(path)?;
    let profile = serde_json::from_slice(&bytes)
        .map_err(|error| invalid(format!("decode fleet profile: {error}")))?;
    validate_profile(profile)
}

pub(super) fn validate_profile(
    profile: FleetProcessAdmissionProfileV2,
) -> Result<FleetProcessAdmissionProfileV2, ProcessDriverError> {
    if profile.schema_version != FLEET_PROCESS_ADMISSION_SCHEMA_VERSION
        || profile.assignments.len() > MAX_ASSIGNMENTS
        || !valid_identity(&profile.trust.node_id)
        || !valid_identity(&profile.trust.clock_owner_id)
        || !valid_identity(&profile.trust.signer_id)
        || profile.trust.clock_owner_id == profile.trust.signer_id
        || !profile.trust.authority_directory.is_absolute()
        || !profile.trust.final_use_state_directory.is_absolute()
        || profile.trust.convergence_sla_ms != profile.revocation_snapshot.convergence_sla_ms
    {
        return Err(invalid(
            "invalid fleet profile shape or authority owner identities",
        ));
    }
    profile
        .revocation_snapshot
        .validate_shape()
        .map_err(|error| invalid(format!("invalid signed snapshot: {error}")))?;
    if profile.revocation_snapshot.current_update.is_none() {
        return Err(invalid(
            "configured fleet profile requires an actual signed frontier",
        ));
    }
    profile.trust.feed()?;
    profile.trust.convergence()?;
    profile.trust.issuer_keys()?;
    if !profile
        .trust
        .node_trust
        .iter()
        .any(|node| node.node_id == profile.trust.node_id)
    {
        return Err(invalid(
            "fleet profile node is not in the pinned closed node set",
        ));
    }
    let mut assignments = BTreeSet::new();
    for assignment in &profile.assignments {
        let grant = &assignment.signed_final_use_grant;
        let kind =
            serde_json::to_string(&assignment.kind).map_err(|error| invalid(error.to_string()))?;
        if assignment.agent_generation == 0
            || assignment.lease_generation == 0
            || assignment.host_generation == 0
            || !valid_fleet_identity(&assignment.allocation_id)
            || !valid_fleet_identity(&assignment.host_id)
            || !valid_digest(&assignment.semantic_digest)
            || grant.signature.len() != 64
            || grant.grant.signer_id != profile.trust.signer_id
            || grant.grant.binding.subject_id != assignment.agent_id.to_string()
            || !assignments.insert((assignment.agent_id.clone(), kind))
        {
            return Err(invalid("invalid or duplicate fleet effect assignment"));
        }
        grant
            .grant
            .signing_bytes()
            .map_err(|error| invalid(format!("invalid signed grant shape: {error}")))?;
    }
    Ok(profile)
}

impl FleetAdmissionTrustConfigV2 {
    pub fn digest(&self) -> Result<[u8; 32], ProcessDriverError> {
        let encoded = serde_json::to_vec(self).map_err(|error| invalid(error.to_string()))?;
        let mut digest = Sha256::new();
        digest.update(b"hepta.supervisor.fleet-admission-trust.v2\0");
        digest.update(encoded);
        Ok(digest.finalize().into())
    }
    pub fn feed(&self) -> Result<FinalUseRevocationFeedVerifier, ProcessDriverError> {
        FinalUseRevocationFeedVerifier::new_with_keys(
            self.distributor_id.clone(),
            convert_keys(&self.distributor_keys)?,
        )
        .map_err(|error| invalid(format!("invalid pinned distributor trust: {error}")))
    }
    pub fn convergence(&self) -> Result<FinalUseRevocationConvergenceVerifier, ProcessDriverError> {
        if self.node_trust.is_empty() || self.node_trust.len() > 256 {
            return Err(invalid("invalid pinned node count"));
        }
        let nodes = self
            .node_trust
            .iter()
            .map(|node| {
                Ok(FinalUseRevocationNodeTrust {
                    node_id: node.node_id.clone(),
                    keys: convert_keys(&node.keys)?,
                })
            })
            .collect::<Result<Vec<_>, ProcessDriverError>>()?;
        FinalUseRevocationConvergenceVerifier::new(nodes)
            .map_err(|error| invalid(format!("invalid pinned node trust: {error}")))
    }
    pub fn issuer_keys(&self) -> Result<Vec<FinalUseIssuerTrustKey>, ProcessDriverError> {
        Ok(convert_keys(&self.issuer_keys)?
            .into_iter()
            .map(|key| FinalUseIssuerTrustKey {
                key_id: key.key_id,
                verifying_key: key.verifying_key,
                not_before_authority_epoch: key.not_before_authority_epoch,
                not_after_authority_epoch: key.not_after_authority_epoch,
            })
            .collect())
    }
}

fn convert_keys(keys: &[TrustKeyConfigV2]) -> Result<Vec<FinalUseTrustKey>, ProcessDriverError> {
    if keys.is_empty() || keys.len() > MAX_TRUST_KEYS {
        return Err(invalid("invalid fleet trust-key count"));
    }
    let mut ids = BTreeSet::new();
    let mut public_keys = BTreeSet::new();
    keys.iter()
        .map(|key| {
            let verifying_key = decode_key(&key.verifying_key_hex)?;
            let parsed = ed25519_dalek::VerifyingKey::from_bytes(&verifying_key)
                .map_err(|_| invalid("invalid Ed25519 verifier"))?;
            if !valid_identity(&key.key_id)
                || parsed.is_weak()
                || key.not_before_authority_epoch == 0
                || key.not_after_authority_epoch < key.not_before_authority_epoch
                || !ids.insert(key.key_id.clone())
                || !public_keys.insert(verifying_key)
            {
                return Err(invalid("invalid or duplicate fleet trust key"));
            }
            Ok(FinalUseTrustKey {
                key_id: key.key_id.clone(),
                verifying_key,
                not_before_authority_epoch: key.not_before_authority_epoch,
                not_after_authority_epoch: key.not_after_authority_epoch,
            })
        })
        .collect()
}

fn decode_key(value: &str) -> Result<[u8; 32], ProcessDriverError> {
    if value.len() != 64
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(invalid(
            "fleet verifier key must be 64 lowercase hexadecimal digits",
        ));
    }
    let digit = |byte: u8| {
        if byte.is_ascii_digit() {
            byte - b'0'
        } else {
            byte - b'a' + 10
        }
    };
    let mut output = [0; 32];
    for (index, pair) in value.as_bytes().chunks_exact(2).enumerate() {
        output[index] = digit(pair[0]) * 16 + digit(pair[1]);
    }
    Ok(output)
}

fn valid_identity(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"_-.:/".contains(&byte))
}
fn valid_fleet_identity(value: &str) -> bool {
    valid_identity(value) && !value.contains('/')
}
fn valid_digest(value: &str) -> bool {
    value.len() == 64
        && !value.bytes().all(|byte| byte == b'0')
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}
fn invalid(message: impl Into<String>) -> ProcessDriverError {
    ProcessDriverError::new(message.into())
}

#[cfg(test)]
#[path = "fleet_admission_profile_tests.rs"]
pub(crate) mod tests;
