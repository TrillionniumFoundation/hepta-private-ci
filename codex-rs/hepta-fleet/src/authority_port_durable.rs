//! Durable allocation dispatch, composed with the existing live authority owner.
//!
//! The public legacy ledger and v1 allocation binding remain unchanged. New
//! ResourceVector allocations use the distinct v2 binding. A witness alone
//! cannot construct the private authorization below or enter the durable core.

use super::FleetAuthorityError;
use super::FleetAuthorityPort;
use super::hash_text;
use super::hash_u64;
use super::parse_sha256;
use crate::AllocationGrant;
use crate::DurableFleetError;
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::dispatch_authority_lease_with_witness;
use sha2::Digest;
use sha2::Sha256;

/// Borrowed proof usable only inside the live authority dispatch callback.
pub(crate) struct AuthorizedFleetIssue<'a> {
    grant: &'a AllocationGrant,
    lease_id: &'a str,
    lease_revision: u64,
    witness: &'a VerifiedUseTokenWitnessV1,
}

impl AuthorizedFleetIssue<'_> {
    pub(crate) fn grant(&self) -> &AllocationGrant {
        self.grant
    }
    pub(crate) fn lease_id(&self) -> &str {
        self.lease_id
    }
    pub(crate) fn lease_revision(&self) -> u64 {
        self.lease_revision
    }
    pub(crate) fn witness(&self) -> &VerifiedUseTokenWitnessV1 {
        self.witness
    }
}

impl FleetAuthorityPort {
    /// Compute the v2 binding for a durable ResourceVector allocation. Existing
    /// v1 leases are not reinterpreted as v2 authorization.
    pub fn binding_for_durable_issue(
        grant: &AllocationGrant,
    ) -> Result<AuthorityLeaseBinding, FleetAuthorityError> {
        let payload_sha256 = parse_sha256(&grant.semantic_digest)?;
        let resource_digest = grant
            .resources
            .semantic_digest()
            .map_err(|_| FleetAuthorityError::InvalidResourceVector)?;
        let mut scope = Sha256::new();
        scope.update(b"hepta.kernel.authority.runtime-fleet.issue.v2\0");
        hash_text(&mut scope, &grant.allocation_id);
        hash_text(&mut scope, &grant.request_id);
        hash_text(&mut scope, &grant.host_id);
        hash_text(&mut scope, &grant.failure_domain_id);
        hash_u64(&mut scope, grant.host_generation);
        hash_u64(&mut scope, grant.authority_epoch);
        hash_u64(&mut scope, grant.lease_generation);
        hash_u64(&mut scope, grant.expires_at_ms);
        hash_text(&mut scope, &resource_digest);
        Ok(AuthorityLeaseBinding {
            principal_id: grant.principal_id.clone(),
            operation_class: "fleet.allocate".into(),
            destination_id: "runtime.fleet".into(),
            scope_sha256: scope.finalize().into(),
            payload_sha256,
        })
    }

    pub(crate) fn dispatch_durable_issue<T>(
        &self,
        lease_id: &str,
        lease_revision: u64,
        grant: &AllocationGrant,
        commit: impl FnOnce(&AuthorizedFleetIssue<'_>) -> Result<T, DurableFleetError>,
    ) -> Result<T, DurableFleetError> {
        let binding = Self::binding_for_durable_issue(grant)?;
        let token = self
            .verifier
            .verify_use(lease_id, lease_revision, &binding)
            .map_err(FleetAuthorityError::Authority)?;
        let (result, _) =
            dispatch_authority_lease_with_witness(&self.verifier, token, &binding, |witness| {
                if witness.authority_epoch != grant.authority_epoch {
                    return Err(DurableFleetError::InvalidAuthorityWitness);
                }
                let authorization = AuthorizedFleetIssue {
                    grant,
                    lease_id,
                    lease_revision,
                    witness,
                };
                commit(&authorization)
            })
            .map_err(FleetAuthorityError::Authority)?;
        result
    }
}
