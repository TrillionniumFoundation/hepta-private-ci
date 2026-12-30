//! Exact replacement of one still-present administrative lease.

use super::AuthorityLease;
use super::AuthorityLeaseError;
use super::AuthorityLeaseReadV1;
use super::AuthorityLeaseRegistry;
use super::next_revision;

impl AuthorityLeaseRegistry {
    /// Replace one exact predecessor, or read back its exact committed successor.
    ///
    /// The original owner lock covers presence, complete-record equality,
    /// epoch/revocation checks and durable publication. A pruned predecessor
    /// is never recreated by this operation. The general put APIs retain their
    /// separate retired-revision behavior.
    pub fn replace_existing_lease(
        &self,
        expected: &AuthorityLease,
        replacement: AuthorityLease,
    ) -> Result<AuthorityLeaseReadV1, AuthorityLeaseError> {
        expected.validate()?;
        replacement.validate()?;
        if replacement.lease_id != expected.lease_id {
            return Err(AuthorityLeaseError::InvalidLease);
        }
        if replacement.authority_epoch != expected.authority_epoch {
            return Err(AuthorityLeaseError::EpochMismatch);
        }
        if replacement.revision != next_revision(expected.revision)? {
            return Err(AuthorityLeaseError::RevisionMismatch);
        }
        let mut state = self.lock_state()?;
        if state.authority_epoch != expected.authority_epoch {
            return Err(AuthorityLeaseError::EpochMismatch);
        }
        if state.revocations.contains_key(&expected.lease_id) {
            return Err(AuthorityLeaseError::Revoked);
        }
        let current = state
            .leases
            .get(&expected.lease_id)
            .ok_or(AuthorityLeaseError::LeaseNotFound)?;
        if current == &replacement {
            return Ok(AuthorityLeaseReadV1 {
                lease: replacement,
                store_revision: state.store_revision,
            });
        }
        if current != expected {
            return Err(AuthorityLeaseError::RevisionMismatch);
        }
        let mut next = state.clone();
        next.store_revision = next_revision(next.store_revision)?;
        next.retired_revisions.remove(&replacement.lease_id);
        next.leases
            .insert(replacement.lease_id.clone(), replacement.clone());
        self.persist_or_fence(&mut state, next)?;
        Ok(AuthorityLeaseReadV1 {
            lease: replacement,
            store_revision: state.store_revision,
        })
    }
}
