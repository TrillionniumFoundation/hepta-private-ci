//! Kernel-owned final-use admission. Trust and revocation heads come from the
//! host, never from request metadata. This verifier contains no signing key.

use std::collections::BTreeSet;
use std::fmt;
use std::future::Future;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use crate::AuthorityClock;
use crate::AuthorityFrontierStore;
use crate::AuthorityTrustError;
use crate::FinalUseAuthenticationProfile;
use crate::SystemAuthorityClock;
use crate::VerifiedUseBoundaryV1;
use crate::VerifiedUseTokenWitnessV1;
use crate::authority_authentication::PinnedAuthorityKey;
use ed25519_dalek::VerifyingKey;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

#[path = "final_use_claim.rs"]
mod claim;
#[path = "final_use_controlled.rs"]
mod controlled;
#[path = "final_use_live_owner.rs"]
mod live_owner;
#[path = "final_use_pq.rs"]
mod pq;
#[path = "final_use_retained.rs"]
mod retained;
#[path = "final_use_store.rs"]
mod store;
#[cfg(target_os = "linux")]
pub use store::RootFinalUseObserverV1;

pub use controlled::FinalUseControlEnvelopeV1;
pub use controlled::FinalUseControlProfileV1;
use controlled::VerifiedControlV1;

const MAX_CLAIMS: usize = 1_048_576;
const MAX_REVOKED_GRANTS: usize = 16_384;
const MAX_LIFETIME_MS: u64 = 300_000;
const MAX_ISSUER_TRUST_KEYS: usize = 8;

/// Source-visible markers consumed by the closed-world B4 caller proof.
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_CLAIM: &str = "claim_final_use";
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DELIVERY: &str = "deliver_final_use";
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DELIVERY_WITNESS: &str =
    "deliver_final_use_with_witness";
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DISPATCH: &str = "dispatch_final_use";
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DISPATCH_WITNESS: &str =
    "dispatch_final_use_with_witness";
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_EFFECT_WITNESS: &str =
    "effect_final_use_with_witness";

/// Exact operation identity signed by the authority owner. Digests must bind
/// destination instance, resource, operation, payload and consumer identity.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FinalUseBinding {
    pub subject_id: String,
    pub destination_id: String,
    pub request_sha256: [u8; 32],
    pub scope_sha256: [u8; 32],
    pub payload_sha256: [u8; 32],
}

/// Unsigned proposal. Possessing or editing this value grants no authority.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FinalUseGrant {
    pub schema_version: u32,
    pub signer_id: String,
    pub authority_epoch: u64,
    pub grant_id: String,
    pub nonce: [u8; 32],
    pub binding: FinalUseBinding,
    pub not_before_unix_ms: u64,
    pub expires_at_unix_ms: u64,
}

impl FinalUseGrant {
    /// Canonical profile-bound signing input for an independently operated issuer.
    pub fn signing_bytes(&self) -> Result<Vec<u8>, FinalUseError> {
        if !matches!(self.schema_version, 1 | 2)
            || self.authority_epoch == 0
            || !identifier(&self.signer_id)
            || !identifier(&self.grant_id)
            || !identifier(&self.binding.subject_id)
            || !identifier(&self.binding.destination_id)
            || self.nonce == [0; 32]
            || self.binding.request_sha256 == [0; 32]
            || self.binding.scope_sha256 == [0; 32]
            || self.binding.payload_sha256 == [0; 32]
            || self.expires_at_unix_ms <= self.not_before_unix_ms
            || self.expires_at_unix_ms - self.not_before_unix_ms > MAX_LIFETIME_MS
        {
            return Err(FinalUseError::InvalidGrant);
        }
        let mut bytes = match self.schema_version {
            1 => b"hepta.kernel.authority.final-use.v1\0".to_vec(),
            2 => b"hepta.kernel.authority.final-use.pq.v2\0".to_vec(),
            _ => return Err(FinalUseError::InvalidGrant),
        };
        bytes.extend(serde_json::to_vec(self).map_err(|_| FinalUseError::InvalidGrant)?);
        Ok(bytes)
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SignedFinalUseGrant {
    pub grant: FinalUseGrant,
    pub signature: Vec<u8>,
}

/// One issuer key generation accepted only in its inclusive authority-epoch
/// window. Key ids are configuration/audit identities and are not request
/// authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct FinalUseIssuerTrustKey {
    pub key_id: String,
    pub verifying_key: [u8; 32],
    pub not_before_authority_epoch: u64,
    pub not_after_authority_epoch: u64,
}

#[derive(Clone)]
struct PinnedIssuerKey {
    key_id: String,
    key: PinnedAuthorityKey,
    not_before_authority_epoch: u64,
    not_after_authority_epoch: u64,
}

fn pin_issuer_keys(
    mut keys: Vec<FinalUseIssuerTrustKey>,
) -> Result<(Vec<PinnedIssuerKey>, [u8; 32]), FinalUseError> {
    if keys.is_empty() || keys.len() > MAX_ISSUER_TRUST_KEYS {
        return Err(FinalUseError::InvalidTrust);
    }
    keys.sort_by(|left, right| left.key_id.cmp(&right.key_id));
    let mut ids = BTreeSet::new();
    let mut public_keys = BTreeSet::new();
    let mut digest = Sha256::new();
    digest.update(b"hepta.kernel.authority.final-use-issuer-trust.v1\0");
    let mut pinned = Vec::with_capacity(keys.len());
    for candidate in keys {
        let key = VerifyingKey::from_bytes(&candidate.verifying_key)
            .map_err(|_| FinalUseError::InvalidTrust)?;
        if !identifier(&candidate.key_id)
            || key.is_weak()
            || candidate.not_before_authority_epoch == 0
            || candidate.not_after_authority_epoch < candidate.not_before_authority_epoch
            || !ids.insert(candidate.key_id.clone())
            || !public_keys.insert(candidate.verifying_key)
        {
            return Err(FinalUseError::InvalidTrust);
        }
        digest.update((candidate.key_id.len() as u64).to_le_bytes());
        digest.update(candidate.key_id.as_bytes());
        digest.update(candidate.verifying_key);
        digest.update(candidate.not_before_authority_epoch.to_le_bytes());
        digest.update(candidate.not_after_authority_epoch.to_le_bytes());
        pinned.push(PinnedIssuerKey {
            key_id: candidate.key_id,
            key: PinnedAuthorityKey::Classical(key),
            not_before_authority_epoch: candidate.not_before_authority_epoch,
            not_after_authority_epoch: candidate.not_after_authority_epoch,
        });
    }
    Ok((pinned, digest.finalize().into()))
}

/// Trusted host update. Increasing revision is mandatory; epoch changes fence
/// every earlier grant. The authority persists the head and claimed nonces.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FinalUseRevocations {
    pub authority_epoch: u64,
    pub revision: u64,
    pub revoked_grant_ids: BTreeSet<String>,
}

/// Externally durable anti-rollback frontier for one exact local authority
/// state. The digest covers the complete revocation head and claimed nonce set.
#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct FinalUseFrontier {
    pub authority_epoch: u64,
    pub revocation_revision: u64,
    pub state_sha256: [u8; 32],
}

impl FinalUseFrontier {
    pub fn for_initial_head(head: &FinalUseRevocations) -> Result<Self, FinalUseError> {
        Self::for_initial_head_with_profile(head, FinalUseAuthenticationProfile::ClassicalV1)
    }

    pub fn for_initial_head_with_profile(
        head: &FinalUseRevocations,
        profile: FinalUseAuthenticationProfile,
    ) -> Result<Self, FinalUseError> {
        if !valid_head_with_profile(head, profile) {
            return Err(FinalUseError::InvalidTrust);
        }
        Ok(frontier_for_state_with_profile(
            &State {
                head: head.clone(),
                used_nonces: BTreeSet::new(),
                failed: false,
            },
            profile,
        ))
    }
}

/// Read-only capacity/frontier snapshot for host alerting and epoch rollover.
/// This is observability only: it grants no authority and does not mutate state.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FinalUseCapacity {
    pub authority_epoch: u64,
    pub revision: u64,
    pub used_nonces: usize,
    pub revoked_grants: usize,
    pub max_claims: usize,
    pub max_revocations: usize,
}

impl FinalUseCapacity {
    pub fn remaining_claims(self) -> usize {
        self.max_claims.saturating_sub(self.used_nonces)
    }

    pub fn remaining_revocations(self) -> usize {
        self.max_revocations.saturating_sub(self.revoked_grants)
    }

    /// Hosts can reserve a bounded safety margin before requesting a signed
    /// epoch-transition head. The caller chooses the reserve according to its
    /// deployment/fanout SLA; this method itself is not rollover authority.
    pub fn rollover_required_with_reserve(self, reserve: usize) -> bool {
        self.remaining_claims() <= reserve || self.remaining_revocations() <= reserve
    }
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct State {
    head: FinalUseRevocations,
    used_nonces: BTreeSet<[u8; 32]>,
    #[serde(skip)]
    failed: bool,
}

struct Inner {
    signer_id: String,
    issuer_keys: Vec<PinnedIssuerKey>,
    profile: FinalUseAuthenticationProfile,
    state: Mutex<State>,
    active_dispatches: AtomicUsize,
    store: store::Store,
    clock: Arc<dyn AuthorityClock>,
    frontier_store: Option<Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>>,
    control_profile: Option<FinalUseControlProfileV1>,
}

/// Host-configured authority owner. Clone shares the same revocation and
/// single-use registry; there is deliberately no permissive default.
#[derive(Clone)]
pub struct FinalUseAuthority(Arc<Inner>);

impl fmt::Debug for FinalUseAuthority {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("FinalUseAuthority([PINNED TRUST])")
    }
}

/// An unforgeable, non-cloneable claim issued only after signature verification.
/// Ownership passes to one effect adapter. It is not serializable.
pub struct VerifiedUseToken {
    owner: Arc<Inner>,
    grant: FinalUseGrant,
    claimed_head: FinalUseRevocations,
    claimed_head_sha256: [u8; 32],
    witness_sha256: [u8; 32],
    control: Option<VerifiedControlV1>,
}

impl fmt::Debug for VerifiedUseToken {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("VerifiedUseToken([REDACTED])")
    }
}

/// Non-constructible proof that a verified final-use token crossed its last
/// revocation/expiry check immediately before an asynchronous effect entry.
///
/// The token is deliberately non-cloneable and carries no signing capability.
/// Once this value exists, later revocation applies to future entries; it
/// cannot retroactively prove that an already-entered external effect stopped.
pub struct EnteredUseToken {
    _owner: Arc<Inner>,
    binding: FinalUseBinding,
    witness_sha256: [u8; 32],
}

impl fmt::Debug for EnteredUseToken {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("EnteredUseToken([REDACTED])")
    }
}

impl EnteredUseToken {
    pub fn matches(&self, expected: &FinalUseBinding) -> bool {
        &self.binding == expected
    }

    pub const fn witness_sha256(&self) -> [u8; 32] {
        self.witness_sha256
    }
}

impl VerifiedUseToken {
    pub const fn witness_sha256(&self) -> [u8; 32] {
        self.witness_sha256
    }

    pub const fn claimed_authority_epoch(&self) -> u64 {
        self.claimed_head.authority_epoch
    }

    pub const fn claimed_revocation_revision(&self) -> u64 {
        self.claimed_head.revision
    }

    pub const fn claimed_revocation_head_sha256(&self) -> [u8; 32] {
        self.claimed_head_sha256
    }

    /// Revalidate this claimed grant at the final asynchronous effect entry.
    /// This consumes the token so one claim cannot authorize two entries.
    pub fn enter(self, expected: &FinalUseBinding) -> Result<EnteredUseToken, FinalUseError> {
        if &self.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        let state = self
            .owner
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.owner.ensure_current_effect_state(state)?;
        let now_unix_ms = self.owner.clock.now_unix_ms().map_err(map_trust_error)?;
        self.validate_entry(&state.head, now_unix_ms)?;
        let entered = EnteredUseToken {
            _owner: Arc::clone(&self.owner),
            binding: self.grant.binding,
            witness_sha256: self.witness_sha256,
        };
        drop(state);
        Ok(entered)
    }
}

impl FinalUseAuthority {
    /// Identity of this exact retained owner; this does not grant authority.
    pub fn shares_owner(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }

    /// Compatibility constructor using the process system clock and no
    /// external rollback oracle. It is not a production trust composition. A
    /// production-oriented rotating-issuer host uses
    /// `open_state_dir_with_issuer_keys` with protected time and frontier
    /// implementations.
    pub fn open_state_dir(
        directory: &std::path::Path,
        signer_id: String,
        verifying_key: [u8; 32],
        head: FinalUseRevocations,
    ) -> Result<Self, FinalUseError> {
        Self::open_state_dir_with_clock(
            directory,
            signer_id,
            verifying_key,
            head,
            Arc::new(SystemAuthorityClock),
        )
    }

    /// Clock-injected constructor for qualification and hosts that have an
    /// independently protected time source but no external rollback oracle.
    pub fn open_state_dir_with_clock(
        directory: &std::path::Path,
        signer_id: String,
        verifying_key: [u8; 32],
        head: FinalUseRevocations,
        clock: Arc<dyn AuthorityClock>,
    ) -> Result<Self, FinalUseError> {
        let key =
            VerifyingKey::from_bytes(&verifying_key).map_err(|_| FinalUseError::InvalidTrust)?;
        if !identifier(&signer_id) || key.is_weak() || !valid_head(&head) {
            return Err(FinalUseError::InvalidTrust);
        }
        clock.now_unix_ms().map_err(map_trust_error)?;
        let (store, state) = store::Store::open(directory, &signer_id, verifying_key, head)?;
        Ok(Self(Arc::new(Inner {
            signer_id,
            issuer_keys: vec![PinnedIssuerKey {
                key_id: "single-key".into(),
                key: PinnedAuthorityKey::Classical(key),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: u64::MAX,
            }],
            profile: FinalUseAuthenticationProfile::ClassicalV1,
            state: Mutex::new(state),
            active_dispatches: AtomicUsize::new(0),
            store,
            clock,
            frontier_store: None,
            control_profile: None,
        })))
    }

    /// Single-issuer external-trust constructor: protected time plus an
    /// externally durable CAS frontier. The external frontier must exactly
    /// match local state on open and every mutation advances it before the
    /// corresponding local fsync/rename. This preserves the V1 one-key trust
    /// model; rotating production issuers use `open_state_dir_with_issuer_keys`.
    pub fn open_state_dir_with_trust(
        directory: &std::path::Path,
        signer_id: String,
        verifying_key: [u8; 32],
        head: FinalUseRevocations,
        clock: Arc<dyn AuthorityClock>,
        frontier_store: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    ) -> Result<Self, FinalUseError> {
        let key =
            VerifyingKey::from_bytes(&verifying_key).map_err(|_| FinalUseError::InvalidTrust)?;
        if !identifier(&signer_id) || key.is_weak() || !valid_head(&head) {
            return Err(FinalUseError::InvalidTrust);
        }
        clock.now_unix_ms().map_err(map_trust_error)?;
        let (store, state) = store::Store::open_exact(directory, &signer_id, verifying_key, head)?;
        let observed = frontier_for_state(&state);
        let trusted = frontier_store.load(&signer_id).map_err(map_trust_error)?;
        if trusted != observed {
            return Err(FinalUseError::AntiRollbackViolation);
        }
        Ok(Self(Arc::new(Inner {
            signer_id,
            issuer_keys: vec![PinnedIssuerKey {
                key_id: "single-key".into(),
                key: PinnedAuthorityKey::Classical(key),
                not_before_authority_epoch: 1,
                not_after_authority_epoch: u64::MAX,
            }],
            profile: FinalUseAuthenticationProfile::ClassicalV1,
            state: Mutex::new(state),
            active_dispatches: AtomicUsize::new(0),
            store,
            clock,
            frontier_store: Some(frontier_store),
            control_profile: None,
        })))
    }

    /// Production-oriented constructor with a bounded issuer key ring,
    /// protected host time and an external anti-rollback frontier. The complete
    /// trust-set digest is pinned in durable store schema V2. V1 single-key
    /// state is not silently migrated into this trust model. Deployment still
    /// must qualify the concrete clock/frontier and private-key custody.
    pub fn open_state_dir_with_issuer_keys(
        directory: &std::path::Path,
        signer_id: String,
        issuer_keys: Vec<FinalUseIssuerTrustKey>,
        head: FinalUseRevocations,
        clock: Arc<dyn AuthorityClock>,
        frontier_store: Arc<dyn AuthorityFrontierStore<FinalUseFrontier>>,
    ) -> Result<Self, FinalUseError> {
        if !identifier(&signer_id) || !valid_head(&head) {
            return Err(FinalUseError::InvalidTrust);
        }
        clock.now_unix_ms().map_err(map_trust_error)?;
        let (issuer_keys, issuer_trust_sha256) = pin_issuer_keys(issuer_keys)?;
        let (store, state) =
            store::Store::open_key_ring_exact(directory, &signer_id, issuer_trust_sha256, head)?;
        let observed = frontier_for_state(&state);
        let trusted = frontier_store.load(&signer_id).map_err(map_trust_error)?;
        if trusted != observed {
            return Err(FinalUseError::AntiRollbackViolation);
        }
        Ok(Self(Arc::new(Inner {
            signer_id,
            issuer_keys,
            profile: FinalUseAuthenticationProfile::ClassicalV1,
            state: Mutex::new(state),
            active_dispatches: AtomicUsize::new(0),
            store,
            clock,
            frontier_store: Some(frontier_store),
            control_profile: None,
        })))
    }

    pub fn issuer_key_ids(&self) -> Vec<&str> {
        self.0
            .issuer_keys
            .iter()
            .map(|candidate| candidate.key_id.as_str())
            .collect()
    }

    pub fn authentication_profile(&self) -> FinalUseAuthenticationProfile {
        self.0.profile
    }

    pub fn frontier(&self) -> Result<FinalUseFrontier, FinalUseError> {
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_live_state(state)?;
        Ok(self.0.frontier_for_state(&state))
    }

    /// Return a coherent read-only snapshot that lets the trusted host alert
    /// before either bounded registry reaches fail-closed capacity. An epoch
    /// transition is still accepted only through `update_revocations` (or the
    /// independently authenticated revocation-feed wrapper).
    pub fn capacity(&self) -> Result<FinalUseCapacity, FinalUseError> {
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_live_state(state)?;
        Ok(FinalUseCapacity {
            authority_epoch: state.head.authority_epoch,
            revision: state.head.revision,
            used_nonces: state.used_nonces.len(),
            revoked_grants: state.head.revoked_grant_ids.len(),
            max_claims: MAX_CLAIMS,
            max_revocations: self.0.profile.max_revocations(),
        })
    }

    /// Read the currently trusted durable head. This is not a fresh feed,
    /// signing authority, or a replacement for the independent CAS frontier.
    pub fn revocation_head(&self) -> Result<FinalUseRevocations, FinalUseError> {
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_live_state(state)?;
        Ok(state.head.clone())
    }

    /// Digest the currently trusted durable head with the same complete-head
    /// encoding used by claimed tokens. This read-only snapshot grants no
    /// authority and does not replace a fresh feed or the CAS frontier.
    pub fn revocation_head_sha256(&self) -> Result<[u8; 32], FinalUseError> {
        let head = self.revocation_head()?;
        let head_bytes = serde_json::to_vec(&head).map_err(|_| FinalUseError::InvalidTrust)?;
        let mut head_witness = b"hepta.kernel.authority.revocation-head.v1\0".to_vec();
        head_witness.extend_from_slice(&head_bytes);
        Ok(Sha256::digest(&head_witness).into())
    }

    /// Called only by the trusted host, not from a provider response or grant.
    /// Revocations are monotonic within an epoch and are never silently dropped.
    pub fn update_revocations(&self, head: FinalUseRevocations) -> Result<(), FinalUseError> {
        if self.0.control_profile.is_some() {
            return Err(FinalUseError::ControlRequired);
        }
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let mut state = self.0.ensure_live_state(state)?;
        self.update_revocations_locked(&mut state, head)
    }

    fn update_revocations_locked(
        &self,
        state: &mut std::sync::MutexGuard<'_, State>,
        head: FinalUseRevocations,
    ) -> Result<(), FinalUseError> {
        if !valid_head_with_profile(&head, self.0.profile)
            || head.authority_epoch < state.head.authority_epoch
            || head.revision <= state.head.revision
            || (head.authority_epoch == state.head.authority_epoch
                && !head
                    .revoked_grant_ids
                    .is_superset(&state.head.revoked_grant_ids))
        {
            return Err(FinalUseError::StaleRevocationHead);
        }
        // Guarded provider effects and trusted revocation updates share this
        // state lock at entry. Retry the update after effect completion/cancel.
        if self.0.active_dispatches.load(Ordering::Acquire) != 0 {
            return Err(FinalUseError::DispatchInProgress);
        }
        let mut next = state.clone();
        if head.authority_epoch > next.head.authority_epoch {
            next.used_nonces.clear();
        }
        next.head = head;
        self.persist_or_fence(state, next)
    }

    /// Consume a verified token at the final admission point for an
    /// asynchronous external effect. The live authority check happens while
    /// holding the revocation mutex; the mutex is released before the caller
    /// performs network I/O. This models an effect that has already entered:
    /// a later revocation can deny future entries but cannot erase or safely
    /// retry an in-flight effect.
    pub fn enter_verified_use(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
    ) -> Result<EnteredUseToken, FinalUseError> {
        if !Arc::ptr_eq(&self.0, &token.owner) {
            return Err(FinalUseError::BindingMismatch);
        }
        token.enter(expected)
    }

    /// Revalidate live authority after asynchronous work and linearize final
    /// consumer entry. The mutex is released before running user code: a slow,
    /// panicking or re-entrant callback cannot block future revocation updates.
    /// A revocation that commits after this validation is ordered after entry
    /// and cannot retroactively cancel an already-entered synchronous effect.
    pub fn with_verified_use<T>(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
        consumer: impl FnOnce() -> T,
    ) -> Result<T, FinalUseError> {
        let _witness = self.validate_token_live_witness(
            &token,
            expected,
            VerifiedUseBoundaryV1::ConsumerEntry,
        )?;
        Ok(consumer())
    }

    /// Hold an active-effect fence across a bounded synchronous provider call.
    /// Unlike delivery-only `with_verified_use`, trusted revocation commits
    /// return `DispatchInProgress` until this effect completes or unwinds.
    pub fn with_verified_effect<T>(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
        consumer: impl FnOnce() -> T,
    ) -> Result<T, FinalUseError> {
        let guard = self.enter_verified_effect(token, expected)?;
        let result = consumer();
        drop(guard);
        Ok(result)
    }

    /// Enter one native effect only after every independently claimed member
    /// passes the Current exact-owner, binding, head, control and time checks.
    /// The original active-effect fence spans the whole backend call and unwinds
    /// on panic. No nonce is refunded if admission or the backend later fails.
    pub fn with_verified_effect_batch<T>(
        &self,
        claims: Vec<(VerifiedUseToken, FinalUseBinding)>,
        consumer: impl FnOnce() -> T,
    ) -> Result<T, FinalUseError> {
        if claims.is_empty() || claims.len() > 256 {
            return Err(FinalUseError::InvalidGrant);
        }
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_current_effect_state(state)?;
        for (token, expected) in &claims {
            if !Arc::ptr_eq(&self.0, &token.owner) || &token.grant.binding != expected {
                return Err(FinalUseError::BindingMismatch);
            }
            token.validate_entry(&state.head, self.now_unix_ms()?)?;
        }
        // The final member's owner I/O must not leave an earlier member with
        // a stale time check. Use one fresh sample for the pure checks on all.
        let entered_at = self.now_unix_ms()?;
        for (token, _) in &claims {
            self.0.validate_grant_live(
                &token.grant,
                token.control.as_ref(),
                &state.head,
                entered_at,
            )?;
        }
        self.0.active_dispatches.fetch_add(1, Ordering::AcqRel);
        drop(state);
        let guard = ActiveDispatchGuard {
            owner: Arc::clone(&self.0),
        };
        let result = consumer();
        drop(guard);
        Ok(result)
    }

    /// Read this owner's already configured protected clock. This observation
    /// grants no use and neither constructs nor replaces a trust source.
    pub fn observe_authority_time_unix_ms(&self) -> Result<u64, FinalUseError> {
        self.now_unix_ms()
    }

    fn with_verified_effect_witness<T>(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
        consumer: impl FnOnce(&VerifiedUseTokenWitnessV1) -> T,
    ) -> Result<(T, VerifiedUseTokenWitnessV1), FinalUseError> {
        let (guard, witness) = self.enter_verified_effect_witness(token, expected)?;
        let result = consumer(&witness);
        drop(guard);
        Ok((result, witness))
    }

    fn enter_verified_effect_witness(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
    ) -> Result<(ActiveDispatchGuard, VerifiedUseTokenWitnessV1), FinalUseError> {
        if !Arc::ptr_eq(&self.0, &token.owner) || &token.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_current_effect_state(state)?;
        let now_unix_ms = token.validate_entry(&state.head, self.now_unix_ms()?)?;
        // Complete all fallible witness construction before charging the
        // existing active-effect fence. The same mutex protects both values.
        let witness = VerifiedUseTokenWitnessV1::final_use(
            self.0.signer_id.clone(),
            token.grant.grant_id,
            state.head.authority_epoch,
            state.head.revision,
            now_unix_ms,
            VerifiedUseBoundaryV1::DispatchEntry,
            final_use_binding_witness_sha256(expected)?,
        );
        self.0
            .active_dispatches
            .fetch_add(/*val*/ 1, Ordering::AcqRel);
        drop(state);
        Ok((
            ActiveDispatchGuard {
                owner: Arc::clone(&self.0),
            },
            witness,
        ))
    }

    /// Guard an async provider effect without holding the owner mutex over
    /// await. Revocation commits return `DispatchInProgress` while active;
    /// completion, panic or future cancellation releases the fence.
    pub async fn with_verified_use_async<T, F>(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
        consumer: impl FnOnce() -> F,
    ) -> Result<T, FinalUseError>
    where
        F: Future<Output = T>,
    {
        let guard = self.enter_verified_effect(token, expected)?;
        let result = consumer().await;
        drop(guard);
        Ok(result)
    }

    fn enter_verified_effect(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
    ) -> Result<ActiveDispatchGuard, FinalUseError> {
        if !Arc::ptr_eq(&self.0, &token.owner) || &token.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_current_effect_state(state)?;
        token.validate_entry(&state.head, self.now_unix_ms()?)?;
        self.0.active_dispatches.fetch_add(1, Ordering::AcqRel);
        drop(state);
        Ok(ActiveDispatchGuard {
            owner: Arc::clone(&self.0),
        })
    }

    /// Revalidate live authority and hold the revocation linearization fence
    /// only while the caller crosses its local irreversible dispatch boundary.
    ///
    /// The callback must synchronously publish durable intent and/or cross the
    /// already-selected local adapter/worker boundary, then return immediately.
    /// It must not wait for remote execution, provider terminality,
    /// reconciliation, or arbitrary user code. Revocation updates that start
    /// after this validation are ordered after the local dispatch boundary.
    pub fn with_dispatch_boundary<T>(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
        dispatch_boundary: impl FnOnce() -> T,
    ) -> Result<T, FinalUseError> {
        let (result, _witness) =
            self.with_dispatch_boundary_witness(token, expected, |_| dispatch_boundary())?;
        Ok(result)
    }

    fn validate_token_live_witness(
        &self,
        token: &VerifiedUseToken,
        expected: &FinalUseBinding,
        boundary: VerifiedUseBoundaryV1,
    ) -> Result<VerifiedUseTokenWitnessV1, FinalUseError> {
        if !Arc::ptr_eq(&self.0, &token.owner) || &token.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_current_effect_state(state)?;
        let now_unix_ms = token.validate_entry(&state.head, self.now_unix_ms()?)?;
        Ok(VerifiedUseTokenWitnessV1::final_use(
            self.0.signer_id.clone(),
            token.grant.grant_id.clone(),
            state.head.authority_epoch,
            state.head.revision,
            now_unix_ms,
            boundary,
            final_use_binding_witness_sha256(expected)?,
        ))
    }

    fn with_dispatch_boundary_witness<T>(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
        dispatch_boundary: impl FnOnce(&VerifiedUseTokenWitnessV1) -> T,
    ) -> Result<(T, VerifiedUseTokenWitnessV1), FinalUseError> {
        if !Arc::ptr_eq(&self.0, &token.owner) || &token.grant.binding != expected {
            return Err(FinalUseError::BindingMismatch);
        }
        let state = self
            .0
            .state
            .lock()
            .map_err(|_| FinalUseError::Unavailable)?;
        let state = self.0.ensure_current_effect_state(state)?;
        let now_unix_ms = token.validate_entry(&state.head, self.now_unix_ms()?)?;
        let witness = VerifiedUseTokenWitnessV1::final_use(
            self.0.signer_id.clone(),
            token.grant.grant_id,
            state.head.authority_epoch,
            state.head.revision,
            now_unix_ms,
            VerifiedUseBoundaryV1::DispatchEntry,
            final_use_binding_witness_sha256(expected)?,
        );
        let result = dispatch_boundary(&witness);
        drop(state);
        Ok((result, witness))
    }

    fn now_unix_ms(&self) -> Result<u64, FinalUseError> {
        self.0.clock.now_unix_ms().map_err(map_trust_error)
    }

    fn persist_or_fence(
        &self,
        state: &mut std::sync::MutexGuard<'_, State>,
        next: State,
    ) -> Result<(), FinalUseError> {
        if let Some(frontier_store) = &self.0.frontier_store {
            let expected = self.0.frontier_for_state(state);
            let advanced = self.0.frontier_for_state(&next);
            if let Err(error) =
                frontier_store.compare_and_set(&self.0.signer_id, &expected, &advanced)
            {
                state.failed = true;
                return Err(map_trust_error(error));
            }
        }
        if self.0.store.persist(&next).is_err() {
            state.failed = true;
            return Err(FinalUseError::Unavailable);
        }
        **state = next;
        Ok(())
    }
}

struct ActiveDispatchGuard {
    owner: Arc<Inner>,
}

impl Drop for ActiveDispatchGuard {
    fn drop(&mut self) {
        let previous = self.owner.active_dispatches.fetch_sub(1, Ordering::AcqRel);
        debug_assert!(previous != 0, "final-use dispatch fence underflow");
    }
}

/// Closed-world B4 entrypoint for signed final-use admission. Product adapters
/// call this free function rather than inventing alternate admission paths.
pub fn claim_final_use(
    authority: &FinalUseAuthority,
    signed: &SignedFinalUseGrant,
    expected: &FinalUseBinding,
) -> Result<VerifiedUseToken, FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_CLAIM;
    authority.claim(signed, expected)
}

/// Closed-world B4 group admission for one authorized native backend call.
pub fn claim_final_use_batch(
    authority: &FinalUseAuthority,
    entries: &[(&SignedFinalUseGrant, &FinalUseBinding)],
) -> Result<Vec<VerifiedUseToken>, FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_CLAIM;
    authority.claim_batch(entries)
}

/// Closed-world B4 entrypoint for the final synchronous effect boundary.
pub fn deliver_final_use<T>(
    authority: &FinalUseAuthority,
    token: VerifiedUseToken,
    expected: &FinalUseBinding,
    consumer: impl FnOnce() -> T,
) -> Result<T, FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DELIVERY;
    authority.with_verified_use(token, expected, consumer)
}

/// Final synchronous effect boundary plus a non-authorizing audit witness.
/// The witness is emitted only after the same live check that linearizes entry.
pub fn deliver_final_use_with_witness<T>(
    authority: &FinalUseAuthority,
    token: VerifiedUseToken,
    expected: &FinalUseBinding,
    consumer: impl FnOnce() -> T,
) -> Result<(T, VerifiedUseTokenWitnessV1), FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DELIVERY_WITNESS;
    let witness = authority.validate_token_live_witness(
        &token,
        expected,
        VerifiedUseBoundaryV1::ConsumerEntry,
    )?;
    Ok((consumer(), witness))
}

/// Closed-world B4 entrypoint for a bounded local irreversible dispatch fence.
/// Unlike deliver_final_use, this keeps the authority mutex across only the
/// short local boundary supplied by the caller.
pub fn dispatch_final_use<T>(
    authority: &FinalUseAuthority,
    token: VerifiedUseToken,
    expected: &FinalUseBinding,
    dispatch_boundary: impl FnOnce() -> T,
) -> Result<T, FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DISPATCH;
    authority.with_dispatch_boundary(token, expected, dispatch_boundary)
}

/// Bounded local irreversible dispatch fence plus a non-authorizing witness.
pub fn dispatch_final_use_with_witness<T>(
    authority: &FinalUseAuthority,
    token: VerifiedUseToken,
    expected: &FinalUseBinding,
    dispatch_boundary: impl FnOnce(&VerifiedUseTokenWitnessV1) -> T,
) -> Result<(T, VerifiedUseTokenWitnessV1), FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_DISPATCH_WITNESS;
    authority.with_dispatch_boundary_witness(token, expected, dispatch_boundary)
}

/// Actual synchronous effect fence with the witness from the same entry.
/// This consumes the original opaque token and preserves the existing active
/// dispatch guard, live-control validation, revocation refusal and Drop path.
/// The witness is audit evidence; it cannot start another execution.
pub fn effect_final_use_with_witness<T>(
    authority: &FinalUseAuthority,
    token: VerifiedUseToken,
    expected: &FinalUseBinding,
    consumer: impl FnOnce(&VerifiedUseTokenWitnessV1) -> T,
) -> Result<(T, VerifiedUseTokenWitnessV1), FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_EFFECT_WITNESS;
    authority.with_verified_effect_witness(token, expected, consumer)
}

fn final_use_binding_witness_sha256(binding: &FinalUseBinding) -> Result<[u8; 32], FinalUseError> {
    let encoded = serde_json::to_vec(binding).map_err(|_| FinalUseError::InvalidGrant)?;
    let mut hash = Sha256::new();
    hash.update(b"hepta.kernel.authority.verified-use-binding.final-use.v1\0");
    hash.update(encoded);
    Ok(hash.finalize().into())
}

fn valid_head(head: &FinalUseRevocations) -> bool {
    head.authority_epoch > 0
        && head.revision > 0
        && head.revoked_grant_ids.len() <= MAX_REVOKED_GRANTS
        && head.revoked_grant_ids.iter().all(|id| identifier(id))
}

fn valid_head_with_profile(
    head: &FinalUseRevocations,
    profile: FinalUseAuthenticationProfile,
) -> bool {
    head.authority_epoch > 0
        && head.revision > 0
        && head.revoked_grant_ids.len() <= profile.max_revocations()
        && head.revoked_grant_ids.iter().all(|id| identifier(id))
}

fn identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"_-.:/".contains(&b))
}

fn validate_live(
    grant: &FinalUseGrant,
    head: &FinalUseRevocations,
    now_unix_ms: u64,
) -> Result<(), FinalUseError> {
    if grant.authority_epoch != head.authority_epoch {
        return Err(FinalUseError::EpochMismatch);
    }
    if head.revoked_grant_ids.contains(&grant.grant_id) {
        return Err(FinalUseError::Revoked);
    }
    if now_unix_ms < grant.not_before_unix_ms {
        return Err(FinalUseError::NotYetValid);
    }
    if now_unix_ms >= grant.expires_at_unix_ms {
        return Err(FinalUseError::Expired);
    }
    Ok(())
}

fn frontier_for_state(state: &State) -> FinalUseFrontier {
    frontier_for_state_with_profile(state, FinalUseAuthenticationProfile::ClassicalV1)
}

fn frontier_for_state_with_profile(
    state: &State,
    profile: FinalUseAuthenticationProfile,
) -> FinalUseFrontier {
    let mut hash = Sha256::new();
    hash.update(match profile {
        FinalUseAuthenticationProfile::ClassicalV1 => {
            b"hepta.kernel.authority.final-use-frontier.v1\0".as_slice()
        }
        FinalUseAuthenticationProfile::MlDsa65V2 => {
            b"hepta.kernel.authority.final-use-frontier.pq.v2\0".as_slice()
        }
    });
    hash.update(state.head.authority_epoch.to_le_bytes());
    hash.update(state.head.revision.to_le_bytes());
    hash.update((state.head.revoked_grant_ids.len() as u64).to_le_bytes());
    for grant_id in &state.head.revoked_grant_ids {
        hash.update((grant_id.len() as u64).to_le_bytes());
        hash.update(grant_id.as_bytes());
    }
    hash.update((state.used_nonces.len() as u64).to_le_bytes());
    for nonce in &state.used_nonces {
        hash.update(nonce);
    }
    FinalUseFrontier {
        authority_epoch: state.head.authority_epoch,
        revocation_revision: state.head.revision,
        state_sha256: hash.finalize().into(),
    }
}

fn map_trust_error(error: AuthorityTrustError) -> FinalUseError {
    match error {
        AuthorityTrustError::Invalid => FinalUseError::InvalidTrust,
        AuthorityTrustError::Conflict => FinalUseError::AntiRollbackViolation,
        AuthorityTrustError::Unavailable => FinalUseError::Unavailable,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FinalUseError {
    InvalidGrant,
    InvalidTrust,
    AntiRollbackViolation,
    InvalidSignature,
    BindingMismatch,
    EpochMismatch,
    StaleRevocationHead,
    Revoked,
    NotYetValid,
    Expired,
    AlreadyClaimed,
    CapacityExceeded,
    DispatchInProgress,
    Unavailable,
    UnsafeStateDirectory,
    StateLocked,
    ControlRequired,
    ControlProfileMismatch,
    InvalidControlEvidence,
    StaleControlEvidence,
    ControlNotYetValid,
}

impl fmt::Display for FinalUseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for FinalUseError {}

#[cfg(all(test, unix))]
#[path = "final_use_tests.rs"]
mod tests;

#[cfg(windows)]
#[path = "final_use_windows.rs"]
mod windows;
