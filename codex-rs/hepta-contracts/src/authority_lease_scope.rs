//! Complete scoped reads from the existing authority owner and mutation fence.

use super::AuthorityLeaseBinding;
use super::AuthorityLeaseError;
use super::AuthorityLeaseFrontier;
use super::AuthorityLeaseReadV1;
use super::AuthorityLeaseVerifier;
use super::CapabilityRevocationReadV1;
use super::frontier_for_state;
use super::identifier;
use super::map_trust_error;
use super::state_valid;
use serde::Serialize;

/// An explicit owner namespace. Principal and payload are deliberately absent:
/// a complete scope includes every principal and every issued payload in it.
/// A consumer must bind its original authority domain to operation/destination;
/// selecting a namespace does not prove that an opaque payload names a record.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthorityLeaseScopeV1 {
    pub operation_class: String,
    pub destination_id: String,
    pub scope_sha256: [u8; 32],
}

impl AuthorityLeaseScopeV1 {
    pub fn validate(&self) -> Result<(), AuthorityLeaseError> {
        if !identifier(&self.operation_class)
            || !identifier(&self.destination_id)
            || self.scope_sha256 == [0; 32]
        {
            return Err(AuthorityLeaseError::BindingMismatch);
        }
        Ok(())
    }

    fn contains(&self, binding: &AuthorityLeaseBinding) -> bool {
        self.operation_class == binding.operation_class
            && self.destination_id == binding.destination_id
            && self.scope_sha256 == binding.scope_sha256
    }
}

/// Whole selected namespace at one real owner-lock acquisition.
///
/// Both vectors use the owner's canonical lease-ID order. Expired and revoked
/// leases remain observations; all matching tombstones in this authority epoch
/// are retained, including those for other principals and expired leases.
/// Original registry capacities bound this read. There is no pagination or
/// partial-success result. A missing tombstone-to-lease binding fails closed.
///
/// This is not an admission, an expiry check or a verified-use token. The real
/// clock is sampled under the same owner lock, but that fence ends on return.
/// Consumers must retain the original final-use verifier and their own domain
/// record mapping; a batch payload hash cannot supply missing admission IDs.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthorityLeaseScopeSnapshotV1 {
    pub owner_id: String,
    pub scope: AuthorityLeaseScopeV1,
    pub frontier: AuthorityLeaseFrontier,
    pub observed_unix_ms: u64,
    pub leases: Vec<AuthorityLeaseReadV1>,
    pub revocations: Vec<CapabilityRevocationReadV1>,
}

impl AuthorityLeaseVerifier {
    /// Read the full namespace without authorizing, pruning, issuing or writing.
    /// An unclassifiable revocation anywhere in this store prevents a claim of
    /// scoped completeness, because its missing binding could match this scope.
    pub fn read_scope_snapshot(
        &self,
        scope: &AuthorityLeaseScopeV1,
    ) -> Result<AuthorityLeaseScopeSnapshotV1, AuthorityLeaseError> {
        scope.validate()?;
        let state = self.lock_state()?;
        let observed_unix_ms = self.0.clock.now_unix_ms().map_err(map_trust_error)?;
        if observed_unix_ms == 0 || !state_valid(&state) {
            return Err(AuthorityLeaseError::InvalidTrust);
        }
        let mut revocations = Vec::new();
        for (lease_id, revocation) in &state.revocations {
            let lease = state
                .leases
                .get(lease_id)
                .ok_or(AuthorityLeaseError::InvalidTrust)?;
            if lease.authority_epoch != revocation.authority_epoch
                || lease.revision != revocation.lease_revision
            {
                return Err(AuthorityLeaseError::InvalidTrust);
            }
            if scope.contains(&lease.binding) {
                revocations.push(CapabilityRevocationReadV1 {
                    revocation: revocation.clone(),
                });
            }
        }
        let leases = state
            .leases
            .values()
            .filter(|lease| scope.contains(&lease.binding))
            .cloned()
            .map(|lease| AuthorityLeaseReadV1 {
                lease,
                store_revision: state.store_revision,
            })
            .collect();
        Ok(AuthorityLeaseScopeSnapshotV1 {
            owner_id: self.0.owner_id.clone(),
            scope: scope.clone(),
            frontier: frontier_for_state(&state),
            observed_unix_ms,
            leases,
            revocations,
        })
    }
}
