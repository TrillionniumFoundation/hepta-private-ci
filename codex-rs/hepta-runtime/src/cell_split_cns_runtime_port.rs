//! Real CNS execution bridge for the admitted CellSplit cutover protocol.
//!
//! This opt-in port invokes HeptaRuntime::apply_governed_topology on the
//! *serving* CNS host. It never treats a sidecar route file as an effect.
//! A separate authenticated source owns the original signed runtime commit,
//! current Artifact/Scope/WAL frontier, old-writer drain and final-use grant.
//!
//! Runtime route publication may precede the external durable commit record
//! if the process crashes: that condition remains AMBIGUOUS, cannot be
//! retried as a second cutover, and must be recovered by the runtime owner.
//! This module does not activate the default runtime or supply an issuer.

use std::fmt;
use std::io::Read as _;
use std::path::Path;
use std::sync::Arc;

use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::SignedFinalUseGrant;
#[cfg(test)]
use codex_hepta_control_plane::NduPublicationLocalFrontierV1;
use codex_hepta_control_plane::NduPublicationOwnerV1;
use codex_hepta_control_plane::NduPublicationPendingBeginV1;
use codex_hepta_operator_acceptance::CellSplitCnsLiveRouteV1;
use codex_hepta_operator_acceptance::CellSplitCnsRouteBindingV1;
use codex_hepta_operator_acceptance::CellSplitCnsRuntimeAttestationV1;
use codex_hepta_operator_acceptance::CellSplitCnsRuntimeCommitV1;
use codex_hepta_operator_acceptance::CellSplitCnsRuntimePortV1;
use codex_hepta_operator_acceptance::CellSplitExecutionIntentV1;
use codex_hepta_operator_acceptance::CellSplitExecutionPlanV1;
use codex_hepta_operator_acceptance::CellSplitExecutionStepV1;
use codex_hepta_plasticity::TopologyCandidateKindV2;
use codex_hepta_plasticity::TopologyCandidateV2;
use codex_hepta_plasticity::TopologyOperationV2;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::NduSnapshotRefV1;
use codex_hepta_types::NonAuthorizingPosture;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;
use sha2::Digest as _;
use sha2::Sha256;

use crate::HeptaRuntime;
use crate::RuntimeTopologyApplyReceiptV1;
use crate::RuntimeTopologyApplyRequestV1;
use crate::RuntimeTopologySnapshotV1;

#[path = "cell_split_cns_runtime_backend.rs"]
mod backend;
#[path = "cell_split_cns_runtime_readback.rs"]
mod readback;

/// Independently authenticated registry and durable CNS commit source.
///
/// Implementations must bind a fresh signed observation to the actual
/// runtime snapshot, supply an independently admitted (and single-use)
/// final-use grant, and fsync the ORIGINAL runtime commit before returning.
/// No in-memory-only, allow-all or digest-only implementation is provided.
pub trait CellSplitCnsKernelWitnessV1 {
    type Error: fmt::Display;

    fn verify_preconditions(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), Self::Error>;

    fn signed_current_route(
        &mut self,
        runtime: &RuntimeTopologySnapshotV1,
        nonce: &str,
    ) -> Result<CellSplitCnsLiveRouteV1, Self::Error>;

    fn take_admitted_successor(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        binding: &CellSplitCnsRouteBindingV1,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(SignedFinalUseGrant, RuntimeTopologyApplyRequestV1), Self::Error>;

    fn persist_actual_runtime_receipt(
        &mut self,
        plan: &CellSplitExecutionPlanV1,
        binding: &CellSplitCnsRouteBindingV1,
        intent: &CellSplitExecutionIntentV1,
        actual: &RuntimeTopologyApplyReceiptV1,
    ) -> Result<(), Self::Error>;

    fn read_original_commit(
        &mut self,
        idempotency_key: &str,
    ) -> Result<Option<CellSplitCnsRuntimeCommitV1>, Self::Error>;

    /// Independently persisted anti-rollback sequence, not the generation of
    /// the process-local CNS host or the highest file in a directory.
    fn current_durable_sequence(&mut self, cns_id: &str) -> Result<u64, Self::Error>;
}

/// A separately administered Observer must read its OWN retained Control
/// high-water, then sign a fresh challenge. Never send it a caller-provided
/// frontier to echo; neither a repository digest nor local WAL marker is an
/// independent rollback witness.
pub trait CellSplitIndependentControlObserverV1 {
    type Error: fmt::Display;

    fn read_signed_highwater(
        &mut self,
        split_id: &str,
        scope_id: &str,
        challenge_nonce: &str,
    ) -> Result<CellSplitSignedControlHighwaterV1, Self::Error>;
}

/// External Observer claim about its separately retained original Control
/// history. No signer, key material or executable effect is present here.
/// This is read-only evidence; it cannot grant CNS mutation or Final-use.
pub const CELL_SPLIT_SIGNED_CONTROL_HIGHWATER_SCHEMA_V1: &str =
    "hepta.runtime.cell-split.control-independent-highwater.v1";

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CellSplitSignedControlHighwaterV1 {
    pub schema: String,
    pub observer_id: String,
    pub plan_digest: String,
    pub split_id: String,
    pub scope_id: String,
    pub ndu_owner_id: String,
    pub ndu_snapshot_digest: String,
    pub generation: u64,
    pub route_fence: u64,
    pub revocation_epoch: u64,
    pub sequence: u64,
    pub wal_head: String,
    pub checkpoint_digest: String,
    pub wal_bytes: u64,
    pub wal_device: u64,
    pub wal_inode: u64,
    pub marker_device: u64,
    pub marker_inode: u64,
    pub original_cns_receipt_binding: Option<String>,
    pub challenge_nonce: String,
    pub observer_signature_bytes: Vec<u8>,
}

/// Deterministic, domain-separated bytes signed ONLY by an independent
/// Observer owner. Producing these bytes does not mint a witness or an effect.
pub fn cell_split_control_highwater_signing_bytes_v1(
    proof: &CellSplitSignedControlHighwaterV1,
) -> Result<Vec<u8>, String> {
    let mut unsigned = proof.clone();
    unsigned.observer_signature_bytes.clear();
    let encoded = serde_json::to_vec(&unsigned).map_err(|error| error.to_string())?;
    let mut bytes = b"hepta.runtime.cell-split.control-independent-highwater.v1\0".to_vec();
    bytes.extend_from_slice(&(encoded.len() as u64).to_be_bytes());
    bytes.extend_from_slice(&encoded);
    Ok(bytes)
}

/// Read-only diagnostic from TWO independent original storage owners.
/// The Control WAL is still orphaned: the presence of an authenticated CNS
/// record and serving child does NOT resolve B, grant Final-use, append C,
/// unlock Neuron CAS, or authorize a second physical cutover.
///
/// These fields are local evidence for a separate recovery authority, NOT
/// a signed cross-owner transaction or a production activation receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellSplitOrphanCnsReadOnlyObservationV1 {
    /// A sealed foundational type that cannot carry execution authority.
    pub posture: NonAuthorizingPosture,
    pub original_pending_begin: NduPublicationPendingBeginV1,
    pub original_cns_commit: CellSplitCnsRuntimeCommitV1,
    pub signed_serving_route: CellSplitCnsLiveRouteV1,
}

/// The runtime itself owns dispatch and generation replacement. This adapter
/// only supplies the exact control boundary and verifies external signatures.
pub struct CellSplitCnsKernelRuntimePortV1<W: CellSplitCnsKernelWitnessV1> {
    runtime: HeptaRuntime,
    authority: Arc<FinalUseAuthority>,
    plan: CellSplitExecutionPlanV1,
    binding: CellSplitCnsRouteBindingV1,
    intent: CellSplitExecutionIntentV1,
    runtime_key: VerifyingKey,
    witness: W,
    // A route observed by the runtime is NOT a Control/CNS cutover transaction.
    // This optional owner is intentionally unconstructable via the current
    // serving builder: until a real two-phase same-owner handoff is wired,
    // the physical CNS mutation entry fails before Final-use or dispatch.
    atomic_control_cutover_owner: Option<Arc<NduPublicationOwnerV1>>,
}

impl<W: CellSplitCnsKernelWitnessV1> CellSplitCnsKernelRuntimePortV1<W> {
    pub fn new(
        runtime: HeptaRuntime,
        authority: Arc<FinalUseAuthority>,
        plan: CellSplitExecutionPlanV1,
        binding: CellSplitCnsRouteBindingV1,
        intent: CellSplitExecutionIntentV1,
        runtime_key: VerifyingKey,
        witness: W,
    ) -> Result<Self, String> {
        let digest = plan.digest().map_err(|error| error.to_string())?;
        let key = format!(
            "{:x}",
            Sha256::digest(
                format!(
                    "hepta.learning.cell-split.execution-owner.v1\0{}\0{}\0{}",
                    digest,
                    CellSplitExecutionStepV1::CnsRouteCutover.index(),
                    intent.previous_receipt_digest,
                )
                .as_bytes(),
            )
        );
        if runtime_key.is_weak()
            || plan.owner_ids[2] != intent.owner_id
            || intent.schema != "hepta.learning.cell-split.execution-owner.v1"
            || intent.step != CellSplitExecutionStepV1::CnsRouteCutover
            || intent.plan_digest != digest
            || intent.idempotency_key != key
            || binding.cns_id.is_empty()
            || binding.authority_epoch == 0
            || binding.predecessor_route_digest == binding.successor_route_digest
            || binding.predecessor_route_digest.len() != 64
            || binding.successor_route_digest.len() != 64
            || plan.parent_generation.checked_add(1) != Some(plan.child_generation)
        {
            return Err("unbound CNS runtime port configuration".into());
        }
        Ok(Self {
            runtime,
            authority,
            plan,
            binding,
            intent,
            runtime_key,
            witness,
            atomic_control_cutover_owner: None,
        })
    }


    /// A valid signed route may race a new durable CNS revision even if
    /// the route digest stays the same. Fence original Commit and sequence
    /// both before and after EACH challenge-bound signed route read.
    /// This read-only check is not a distributed linearization point.
    fn signed_route_with_current_original_commit(
        &mut self,
        original: &CellSplitCnsRuntimeCommitV1,
    ) -> Result<CellSplitCnsLiveRouteV1, String> {
        self.verify_original_commit(original)?;
        let signed = self.signed_route(&secure_cns_nonce()?)?;
        self.verify_original_commit(original)?;
        Ok(signed)
    }

    fn live_runtime(&self) -> Result<RuntimeTopologySnapshotV1, String> {
        let observed = self
            .runtime
            .topology_snapshot()
            .map_err(|e| e.to_string())?;
        if observed.route.cns.as_str() != self.binding.cns_id {
            return Err("CNS runtime identity differs from frozen split".into());
        }
        Ok(observed)
    }

    fn verify_pin(
        &self,
        plan: &CellSplitExecutionPlanV1,
        intent: &CellSplitExecutionIntentV1,
    ) -> Result<(), String> {
        if plan != &self.plan || intent != &self.intent {
            return Err("CNS runtime request does not match admitted split".into());
        }
        Ok(())
    }

    fn signed_route(&mut self, nonce: &str) -> Result<CellSplitCnsLiveRouteV1, String> {
        if nonce.len() != 64
            || !nonce
                .bytes()
                .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
        {
            return Err("invalid CNS live-state challenge".into());
        }
        let actual = self.live_runtime()?;
        let signed = self
            .witness
            .signed_current_route(&actual, nonce)
            .map_err(|e| e.to_string())?;
        if signed.cns_id != self.binding.cns_id
            || signed.scope_digest != self.plan.scope_digest
            || signed.generation != actual.generation().get()
            || signed.route_digest != actual.hierarchy_digest().to_string()
            || signed.authority_epoch != self.binding.authority_epoch
            || signed.challenge_nonce != nonce
            || signed.unknown_effect_count != 0
            || !signed.old_writer_fenced
        {
            return Err("authenticated CNS route does not match actual serving host".into());
        }
        // Cryptographically authenticated metadata alone is insufficient:
        // it must name exactly one of the two frozen Artifact/route states.
        // Old route fences may legitimately differ from the new plan fence.
        let valid_generation = if signed.generation == self.plan.parent_generation {
            signed.artifact_digest == self.plan.parent_artifact_digest
                && signed.route_digest == self.binding.predecessor_route_digest
        } else if signed.generation == self.plan.child_generation {
            signed.artifact_digest == self.plan.child_artifact_digest
                && signed.route_digest == self.binding.successor_route_digest
                && signed.route_fence_digest == self.plan.route_fence_digest
        } else {
            false
        };
        if !valid_generation {
            return Err("signed CNS state does not match frozen Artifact and route".into());
        }
        self.verify_route_signature(&signed)?;
        Ok(signed)
    }

    fn verify_route_signature(&self, route: &CellSplitCnsLiveRouteV1) -> Result<(), String> {
        let signature =
            Signature::from_slice(&route.live_runtime_proof_bytes).map_err(|e| e.to_string())?;
        self.runtime_key
            .verify_strict(&signed_route_payload(route)?, &signature)
            .map_err(|_| "CNS runtime live-state signature is invalid".into())
    }
}

/// A generic Update candidate can contain Add/Replace/Rewire operations.
/// CellSplit must bind the *typed* Split mutation before invoking the live
/// generation replacement, not infer a split from a successor generation.
fn is_typed_cell_split_candidate_v1(candidate: &TopologyCandidateV2) -> bool {
    candidate.kind == TopologyCandidateKindV2::Update
        && candidate.changes.len() == 1
        && candidate.changes[0].operation == TopologyOperationV2::Split
}


fn secure_cns_nonce() -> Result<String, String> {
    // This feature is Unix-only; read the host CSPRNG and never derive
    // freshness from a timestamp, generation, PID or cached effect digest.
    let mut bytes = [0_u8; 32];
    std::fs::File::open("/dev/urandom")
        .and_then(|mut source| source.read_exact(&mut bytes))
        .map_err(|e| format!("CNS challenge entropy unavailable: {e}"))?;
    Ok(bytes.iter().map(|value| format!("{value:02x}")).collect())
}

/// Canonical, versioned evidence bytes to link an original *already signed*
/// CNS runtime commit with the independent durable Control C record. A caller
/// must first verify the exact original runtime signature and fresh owner
/// readback; producing these bytes does NOT authorize a physical cutover.
pub fn cell_split_cns_control_original_receipt_bytes_v1(
    original: &CellSplitCnsRuntimeCommitV1,
) -> Result<Vec<u8>, String> {
    let serialized = serde_json::to_vec(original).map_err(|error| error.to_string())?;
    let mut bound = b"hepta.runtime.cns-control-original-commit.v1\0".to_vec();
    bound.extend_from_slice(&(serialized.len() as u64).to_be_bytes());
    bound.extend_from_slice(&serialized);
    Ok(bound)
}

/// Domain-separated signing payload for a fresh, runtime-bound route
/// observation. The signature field is empty while signing; all other
/// fields, including the nonce, are authenticated.
pub fn cell_split_cns_live_route_signing_bytes_v1(
    observed: &CellSplitCnsLiveRouteV1,
) -> Result<Vec<u8>, String> {
    signed_route_payload(observed)
}

fn signed_route_payload(route: &CellSplitCnsLiveRouteV1) -> Result<Vec<u8>, String> {
    let mut unsigned = route.clone();
    unsigned.live_runtime_proof_bytes.clear();
    let encoded = serde_json::to_vec(&unsigned).map_err(|e| e.to_string())?;
    let mut output = b"hepta.runtime.cell-split.actual-cns-live.v1\0".to_vec();
    output.extend_from_slice(&(encoded.len() as u64).to_be_bytes());
    output.extend_from_slice(&encoded);
    Ok(output)
}

#[cfg(test)]
#[path = "cell_split_cns_runtime_port_tests.rs"]
mod tests;
