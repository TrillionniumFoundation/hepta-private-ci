//! Live final-use authority bound to one actual allocation and physical effect.
//! Returned witnesses are audit evidence; only the dispatch callback authorizes
//! an effect while both the actual authority and fleet owner remain fenced.

use crate::AllocationGrant;
use crate::DurableFleetError;
use crate::DurableFleetOwner;
use crate::FleetNodeRevocationState;
use crate::FleetRevocationError;
use crate::FleetRevocationSnapshotError;
use crate::FleetRevocationTrustV1;
use crate::GrantUseWitnessV1;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use std::fmt;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum FleetEffectKindV1 {
    AgentSpawn,
    AgentAdopt,
    MatrixSpawn,
    MatrixAdopt,
}

/// Exact invocation data derived by the process adapter from its actual spec.
/// This request and its digest are a proposal, never a grant or bearer token.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FleetEffectRequestV1 {
    pub kind: FleetEffectKindV1,
    pub node_id: String,
    pub agent_id: String,
    pub agent_generation: u64,
    pub allocation_id: String,
    pub lease_generation: u64,
    pub host_id: String,
    pub host_generation: u64,
    pub semantic_digest: String,
    pub effect_sha256: [u8; 32],
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RevocationBoundGrantUseWitnessV1 {
    pub grant: GrantUseWitnessV1,
    pub revocation_snapshot_sha256: String,
    pub revocation_authority_epoch: u64,
    pub revocation_revision: u64,
    pub node_id: String,
    pub signed_final_use_grant_id: String,
    pub authority_witness: VerifiedUseTokenWitnessV1,
}

/// Compute the exact binding for an independent issuer. This function issues
/// no grant and accepts no witness as authorization.
pub fn binding_for_fleet_effect(
    grant: &AllocationGrant,
    request: &FleetEffectRequestV1,
) -> Result<FinalUseBinding, FleetFinalUseError> {
    if request.agent_generation == 0
        || request.effect_sha256 == [0; 32]
        || request.node_id.is_empty()
        || request.node_id.len() > 128
        || !request
            .node_id
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"_-.:/".contains(&byte))
        || request.allocation_id != grant.allocation_id
        || request.agent_id != grant.principal_id
        || request.lease_generation != grant.lease_generation
        || request.host_id != grant.host_id
        || request.host_generation != grant.host_generation
        || request.semantic_digest != grant.semantic_digest
    {
        return Err(FleetFinalUseError::BindingMismatch);
    }
    let request_bytes =
        serde_json::to_vec(request).map_err(|_| FleetFinalUseError::BindingMismatch)?;
    let grant_bytes = serde_json::to_vec(grant).map_err(|_| FleetFinalUseError::BindingMismatch)?;
    let digest = |domain: &[u8], bytes: &[u8]| -> [u8; 32] {
        let mut hash = Sha256::new();
        hash.update(domain);
        hash.update([0]);
        hash.update(bytes);
        hash.finalize().into()
    };
    Ok(FinalUseBinding {
        subject_id: grant.principal_id.clone(),
        destination_id: match request.kind {
            FleetEffectKindV1::AgentSpawn => "runtime.fleet.agent.spawn",
            FleetEffectKindV1::AgentAdopt => "runtime.fleet.agent.adopt",
            FleetEffectKindV1::MatrixSpawn => "runtime.fleet.matrix.spawn",
            FleetEffectKindV1::MatrixAdopt => "runtime.fleet.matrix.adopt",
        }
        .into(),
        request_sha256: digest(b"hepta.runtime.fleet.effect-request.v1", &request_bytes),
        scope_sha256: digest(b"hepta.runtime.fleet.effect-allocation.v1", &grant_bytes),
        payload_sha256: request.effect_sha256,
    })
}

/// Claim the real signed final-use grant, revalidate the current allocation and
/// converged frontier, and retain both fences through this bounded local effect.
/// A rejected attempt after nonce claim consumes that grant; it is not retried
/// with the same nonce and does not fabricate replacement authorization.
pub fn dispatch_final_use_with_revocation<T>(
    owner: &mut DurableFleetOwner,
    authority: &FinalUseAuthority,
    trust: &FleetRevocationTrustV1,
    signed: &SignedFinalUseGrant,
    request: &FleetEffectRequestV1,
    effect: impl FnOnce(&RevocationBoundGrantUseWitnessV1) -> T,
) -> Result<(T, RevocationBoundGrantUseWitnessV1), FleetFinalUseError> {
    owner.dispatch_fleet_effect(authority, trust, signed, request, effect)
}

#[derive(Debug)]
pub enum FleetFinalUseError {
    BindingMismatch,
    RevocationSnapshotMissing,
    RevocationSnapshotChanged,
    NodeNotReady(FleetNodeRevocationState),
    Durable(DurableFleetError),
    Snapshot(FleetRevocationSnapshotError),
    Revocation(FleetRevocationError),
    Authority(FinalUseError),
}

impl fmt::Display for FleetFinalUseError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for FleetFinalUseError {}
