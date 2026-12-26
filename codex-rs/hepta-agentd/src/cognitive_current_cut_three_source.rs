//! Every original domain separately grants the exact three-source ParentUse.
use super::*;
use crate::CellHeadSourceAuthorityUseRequestV1;
use crate::CellHeadThreeSourceAuthorityOriginV1;
use crate::CellHeadThreeSourceAuthorityPreviewV1;

/// Lease selectors only; the selected actual source owner supplies the verifier.
pub struct CellHeadThreeSourceAuthorityLeaseV1 {
    lease_id: StableId,
    revision: u64,
}
impl CellHeadThreeSourceAuthorityLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        if revision == 0 {
            return Err(E::Invalid("three-source ParentUse lease revision"));
        }
        Ok(Self { lease_id, revision })
    }
    fn token(
        &self,
        verifier: &AuthorityLeaseVerifier,
        owner: &ParentUseSourceOwner,
        binding: &AuthorityLeaseBinding,
    ) -> Result<codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken> {
        if verifier.owner_id() != owner.registry_owner {
            return Err(E::Invalid("three-source original registry verifier"));
        }
        verifier
            .verify_use(self.lease_id.as_str(), self.revision, binding)
            .map_err(|error| E::Authority(error.to_string()))
    }
    fn check(
        &self,
        verifier: &AuthorityLeaseVerifier,
        owner: &ParentUseSourceOwner,
        binding: &AuthorityLeaseBinding,
    ) -> Result<()> {
        let token = self.token(verifier, owner, binding)?;
        verifier
            .with_verified_use(token, binding, || ())
            .map_err(|error| E::Authority(error.to_string()))
    }
}

/// Ordered A/B proposals, each for that original domain's independent admin.
/// Only an actual acknowledged joint-source preview reaches this issuer API.
pub fn cell_head_three_source_authority_use_bindings_v1(
    preview: &CellHeadThreeSourceAuthorityPreviewV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
) -> Result<[AuthorityLeaseBinding; 3]> {
    three_source_bindings(preview.origin(), request)
}

fn three_source_bindings(
    origin: &CellHeadThreeSourceAuthorityOriginV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
) -> Result<[AuthorityLeaseBinding; 3]> {
    origin
        .require_shape()
        .map_err(|_| E::Invalid("three-source complete origin"))?;
    if request.successor_work_digest.is_zero() || request.required_current_head.is_zero() {
        return Err(E::Invalid("three-source exact work/current"));
    }
    let domains = origin.domains();
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let payload = sha2::Sha256::digest(serde_json::to_vec(&(
        "hepta.cell-head.three-source-parent-use.origin.v1",
        origin,
    ))?)
    .into();
    let make = |i: usize| -> Result<AuthorityLeaseBinding> {
        let (owner, sources) = domains[i];
        if request.consumer_agent != owner.owner_agent
            || request.consumer_workspace != owner.consumer_workspace
        {
            return Err(E::Invalid("three-source exact original consumer"));
        }
        sources.require_owner_consumer(&owner.owner_agent, &consumer)?;
        Ok(AuthorityLeaseBinding {
            principal_id: owner.principal.clone(),
            operation_class: "cell.head.three-source-parent-use.v1".into(),
            destination_id: "hepta.neuron.three-source-published-cell-parent.v1".into(),
            scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
                "hepta.cell-head.three-source-parent-use.scope.v1",
                i,
                owner,
                &request.consumer_agent,
                &request.consumer_workspace,
                request.successor_work_digest.into_array(),
                request.required_current_head.into_array(),
            ))?)
            .into(),
            payload_sha256: payload,
        })
    };
    Ok([make(0)?, make(1)?, make(2)?])
}

pub struct CellHeadThreeSourceAuthorityOwnerV1<'a> {
    pub owner: &'a HostCurrentCutMemoryV1,
    pub lease: &'a CellHeadThreeSourceAuthorityLeaseV1,
}

/// No public construction/Clone/Deserialize. Both real metadata writers and
/// original Current owners remain borrowed throughout this synchronous entry.
pub struct CellHeadThreeSourceAuthorityEntryV1<'a> {
    metadata: &'a [CurrentSharedOriginMetadataV1<'a>],
    origin: &'a CellHeadThreeSourceAuthorityOriginV1,
    request: &'a CellHeadSourceAuthorityUseRequestV1,
    leases: [&'a CellHeadThreeSourceAuthorityLeaseV1; 3],
    verifiers: &'a [AuthorityLeaseVerifier; 3],
    bindings: &'a [AuthorityLeaseBinding; 3],
    lease_digests: [Digest32; 3],
    current: &'a dyn Fn() -> [Result<()>; 3],
}
impl CellHeadThreeSourceAuthorityEntryV1<'_> {
    pub fn check_current(&self) -> Result<()> {
        for metadata in self.metadata {
            metadata.check_current()?;
        }
        for check in (self.current)() {
            check?;
        }
        let domains = self.origin.domains();
        for (i, (owner, sources)) in domains.into_iter().enumerate() {
            if self.metadata[i].origin() != sources {
                return Err(E::Invalid("three-source actual metadata identity"));
            }
            self.leases[i].check(&self.verifiers[i], owner, &self.bindings[i])?;
        }
        for metadata in self.metadata {
            metadata.check_current()?;
        }
        Ok(())
    }
    pub(crate) fn origin(&self) -> &CellHeadThreeSourceAuthorityOriginV1 {
        self.origin
    }
    pub(crate) fn current_head(&self) -> Digest32 {
        self.request.required_current_head
    }
    pub(crate) fn work(&self) -> Digest32 {
        self.request.successor_work_digest
    }
    pub(crate) fn lease_digests(&self) -> [Digest32; 3] {
        self.lease_digests
    }
    pub(crate) fn require_publication(
        &self,
        identity: &crate::CellHeadParentUsePublicationIdentityV1,
    ) -> Result<()> {
        self.check_current()?;
        if !self.origin.matches_publication(identity) {
            return Err(E::Invalid("three-source exact acknowledged child"));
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
            return Err(E::Invalid("three-source exact original completion"));
        }
        Ok(())
    }
}

pub struct CellHeadThreeSourceAuthorityOutcomeV1<T> {
    pub outcome: Result<T>,
    pub callback_entered: bool,
    pub authority_postchecks: [Result<()>; 3],
    pub current_postchecks: [Result<()>; 3],
    pub metadata_postchecks: Vec<std::result::Result<(), CognitiveStoreError>>,
    pub release_postcheck: std::result::Result<(), CognitiveStoreError>,
}

#[path = "cognitive_current_cut_three_source_entry.rs"]
mod entry;
pub use entry::with_current_cell_head_three_source_authority_v1;
