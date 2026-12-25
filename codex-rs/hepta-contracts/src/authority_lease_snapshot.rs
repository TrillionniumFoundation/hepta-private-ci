//! One coherent, non-authorizing read of the existing authority owner.

use super::AuthorityLeaseError;
use super::AuthorityLeaseFrontier;
use super::AuthorityLeaseReadV1;
use super::AuthorityLeaseVerifier;
use super::CapabilityRevocationReadV1;
use super::frontier_for_state;
use super::identifier;
use serde::Serialize;

/// Lease and revocation observations from one owner-lock acquisition.
///
/// This is read evidence, not a verified-use token or a portable grant. It does
/// not check expiry or keep the owner fence after returning. Consumers must
/// still use the live verifier at their original final-use boundary. An absent
/// lease can be unknown or pruned; its revision lineage remains in the frontier.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AuthorityLeaseSnapshotV1 {
    pub owner_id: String,
    pub lease_id: String,
    pub frontier: AuthorityLeaseFrontier,
    pub lease: Option<AuthorityLeaseReadV1>,
    pub revocation: Option<CapabilityRevocationReadV1>,
}

impl AuthorityLeaseVerifier {
    /// Read this lease, its revocation and the whole-store frontier at one cut.
    /// No clock, external callback, store mutation or authority issuance occurs.
    pub fn read_snapshot(
        &self,
        lease_id: &str,
    ) -> Result<AuthorityLeaseSnapshotV1, AuthorityLeaseError> {
        if !identifier(lease_id) {
            return Err(AuthorityLeaseError::InvalidLease);
        }
        let state = self.lock_state()?;
        Ok(AuthorityLeaseSnapshotV1 {
            owner_id: self.0.owner_id.clone(),
            lease_id: lease_id.to_owned(),
            frontier: frontier_for_state(&state),
            lease: state
                .leases
                .get(lease_id)
                .cloned()
                .map(|lease| AuthorityLeaseReadV1 {
                    lease,
                    store_revision: state.store_revision,
                }),
            revocation: state
                .revocations
                .get(lease_id)
                .cloned()
                .map(|revocation| CapabilityRevocationReadV1 { revocation }),
        })
    }
}
