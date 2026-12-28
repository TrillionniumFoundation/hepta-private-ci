//! Separate bounded preparation by both original domains; never a fit grant.
use super::*;
use crate::CellHeadParentPreparationRequestV1;

pub struct CellHeadSourceAuthorityPreparationLeaseV1 {
    inner: CellHeadSourceAuthorityLeaseV1,
}
impl CellHeadSourceAuthorityPreparationLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        Ok(Self {
            inner: CellHeadSourceAuthorityLeaseV1::new(lease_id, revision)?,
        })
    }
    fn token(
        &self,
        verifier: &AuthorityLeaseVerifier,
        owner: &ParentUseSourceOwner,
        binding: &AuthorityLeaseBinding,
    ) -> Result<codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken> {
        self.inner.token(verifier, owner, binding)
    }
    fn check(
        &self,
        verifier: &AuthorityLeaseVerifier,
        owner: &ParentUseSourceOwner,
        binding: &AuthorityLeaseBinding,
    ) -> Result<()> {
        self.inner.check(verifier, owner, binding)
    }
}

/// Proposals only: each original administrator separately issues its new grant.
pub fn cell_head_source_authority_preparation_bindings_v1(
    preview: &CellHeadSourceAuthorityPreviewV1,
    request: &CellHeadParentPreparationRequestV1,
) -> Result<[AuthorityLeaseBinding; 2]> {
    aggregate_preparation_bindings(preview.origin(), request)
}
fn aggregate_preparation_bindings(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadParentPreparationRequestV1,
) -> Result<[AuthorityLeaseBinding; 2]> {
    origin
        .require_shape()
        .map_err(|_| E::Invalid("aggregate Prepare complete origin"))?;
    if request.preparation_digest.is_zero()
        || request.required_current_head.is_zero()
        || !(1..=16 * 1024 * 1024).contains(&request.budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&request.budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("aggregate Prepare exact intent/current/bounds"));
    }
    let domains = origin.domains();
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let payload = sha2::Sha256::digest(serde_json::to_vec(&(
        "hepta.cell-head.aggregate-prepare-successor.origin.v1",
        origin,
    ))?)
    .into();
    let make = |i: usize| -> Result<AuthorityLeaseBinding> {
        let (owner, sources) = domains[i];
        if request.consumer_agent != owner.owner_agent
            || request.consumer_workspace != owner.consumer_workspace
        {
            return Err(E::Invalid("aggregate Prepare exact original consumer"));
        }
        sources.require_owner_consumer(&owner.owner_agent, &consumer)?;
        Ok(AuthorityLeaseBinding {
            principal_id: owner.principal.clone(),
            operation_class: "cell.head.aggregate-prepare-successor.v1".into(),
            destination_id: "hepta.neuron.inherited-published-cell-preparation.v1".into(),
            scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
                "hepta.cell-head.aggregate-prepare-successor.scope.v1",
                i,
                owner,
                &request.consumer_agent,
                &request.consumer_workspace,
                request.preparation_digest.into_array(),
                request.required_current_head.into_array(),
                [
                    request.budget.maximum_content_bytes,
                    request.budget.maximum_elapsed_micros,
                ],
            ))?)
            .into(),
            payload_sha256: payload,
        })
    };
    Ok([make(0)?, make(1)?])
}
pub struct CellHeadSourceAuthorityPreparationOwnerV1<'a> {
    pub owner: &'a HostCurrentCutMemoryV1,
    pub lease: &'a CellHeadSourceAuthorityPreparationLeaseV1,
}
/// Actual borrowed owners/metadata. Not Clone, Deserialize, or publicly constructible.
pub struct CellHeadSourceAuthorityPreparationEntryV1<'a> {
    metadata: &'a [CurrentSharedOriginMetadataV1<'a>],
    origin: &'a CellHeadSourceAuthorityOriginV1,
    request: &'a CellHeadParentPreparationRequestV1,
    leases: [&'a CellHeadSourceAuthorityPreparationLeaseV1; 2],
    verifiers: &'a [AuthorityLeaseVerifier; 2],
    bindings: &'a [AuthorityLeaseBinding; 2],
    lease_digests: [Digest32; 2],
    current: &'a dyn Fn() -> [Result<()>; 2],
}
impl CellHeadSourceAuthorityPreparationEntryV1<'_> {
    pub fn check_current(&self) -> Result<()> {
        for metadata in self.metadata {
            metadata.check_current()?;
        }
        for check in (self.current)() {
            check?;
        }
        for (i, (owner, sources)) in self.origin.domains().into_iter().enumerate() {
            if self.metadata[i].origin() != sources {
                return Err(E::Invalid("aggregate Prepare actual metadata identity"));
            }
            self.leases[i].check(&self.verifiers[i], owner, &self.bindings[i])?;
        }
        for metadata in self.metadata {
            metadata.check_current()?;
        }
        Ok(())
    }
    pub(crate) fn origin(&self) -> &CellHeadSourceAuthorityOriginV1 {
        self.origin
    }
    pub(crate) fn current_head(&self) -> Digest32 {
        self.request.required_current_head
    }
    pub(crate) fn intent(&self) -> Digest32 {
        self.request.preparation_digest
    }
    pub(crate) fn lease_digests(&self) -> [Digest32; 2] {
        self.lease_digests
    }
    pub(crate) fn require_publication(
        &self,
        identity: &crate::CellHeadParentUsePublicationIdentityV1,
    ) -> Result<()> {
        self.check_current()?;
        if !self.origin.matches_publication(identity) {
            return Err(E::Invalid("aggregate Prepare acknowledged child"));
        }
        Ok(())
    }
    pub(crate) fn require_completed(
        &self,
        artifact: Digest32,
        binding: Digest32,
        usage: Digest32,
    ) -> Result<()> {
        self.check_current()?;
        if !self.origin.matches_completion(artifact, binding, usage) {
            return Err(E::Invalid("aggregate Prepare original completion"));
        }
        Ok(())
    }
    pub(crate) fn successor_request(
        &self,
        work: Digest32,
    ) -> Result<CellHeadSourceAuthorityUseRequestV1> {
        self.check_current()?;
        let request = CellHeadSourceAuthorityUseRequestV1 {
            consumer_agent: self.request.consumer_agent.clone(),
            consumer_workspace: self.request.consumer_workspace.clone(),
            successor_work_digest: work,
            required_current_head: self.current_head(),
        };
        aggregate_bindings(self.origin, &request)?;
        Ok(request)
    }
}
#[path = "cognitive_current_cut_aggregate_preparation_entry.rs"]
mod entry;
pub use entry::with_current_cell_head_source_authority_preparation_v1;

#[path = "cognitive_current_cut_aggregate_replay.rs"]
mod replay;
pub use replay::CellHeadSourceAuthorityParentReplayEntryV1;
pub use replay::CellHeadSourceAuthorityPreparationReplayEntryV1;
pub use replay::CellHeadSourceAuthorityReplayOutcomeV1;
pub use replay::with_current_cell_head_source_authority_parent_replay_v1;
pub use replay::with_current_cell_head_source_authority_preparation_replay_v1;
