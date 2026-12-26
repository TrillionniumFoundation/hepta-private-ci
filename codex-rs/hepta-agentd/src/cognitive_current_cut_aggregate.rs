//! Every original domain separately grants the exact aggregate ParentUse.
use super::*;
use crate::CellHeadSourceAuthorityOriginV1;
use crate::CellHeadSourceAuthorityPreviewV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceAuthorityUseRequestV1 {
    pub consumer_agent: AgentId,
    pub consumer_workspace: Sha256Digest,
    pub successor_work_digest: Digest32,
    pub required_current_head: Digest32,
}

/// Lease selectors only; the selected actual source owner supplies the verifier.
pub struct CellHeadSourceAuthorityLeaseV1 {
    lease_id: StableId,
    revision: u64,
}
impl CellHeadSourceAuthorityLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        if revision == 0 {
            return Err(E::Invalid("aggregate ParentUse lease revision"));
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
            return Err(E::Invalid("aggregate original registry verifier"));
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
pub fn cell_head_source_authority_use_bindings_v1(
    preview: &CellHeadSourceAuthorityPreviewV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
) -> Result<[AuthorityLeaseBinding; 2]> {
    aggregate_bindings(preview.origin(), request)
}

fn aggregate_bindings(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
) -> Result<[AuthorityLeaseBinding; 2]> {
    origin
        .require_shape()
        .map_err(|_| E::Invalid("aggregate complete origin"))?;
    if request.successor_work_digest.is_zero() || request.required_current_head.is_zero() {
        return Err(E::Invalid("aggregate exact work/current"));
    }
    let domains = origin.domains();
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let payload = sha2::Sha256::digest(serde_json::to_vec(&(
        "hepta.cell-head.aggregate-parent-use.origin.v1",
        origin,
    ))?)
    .into();
    let make = |i: usize| -> Result<AuthorityLeaseBinding> {
        let (owner, sources) = domains[i];
        if request.consumer_agent != owner.owner_agent
            || request.consumer_workspace != owner.consumer_workspace
        {
            return Err(E::Invalid("aggregate exact original consumer"));
        }
        sources.require_owner_consumer(&owner.owner_agent, &consumer)?;
        Ok(AuthorityLeaseBinding {
            principal_id: owner.principal.clone(),
            operation_class: "cell.head.aggregate-parent-use.v1".into(),
            destination_id: "hepta.neuron.inherited-published-cell-parent.v1".into(),
            scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
                "hepta.cell-head.aggregate-parent-use.scope.v1",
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
    Ok([make(0)?, make(1)?])
}

pub struct CellHeadSourceAuthorityOwnerV1<'a> {
    pub owner: &'a HostCurrentCutMemoryV1,
    pub lease: &'a CellHeadSourceAuthorityLeaseV1,
}

/// No public construction/Clone/Deserialize. Both real metadata writers and
/// original Current owners remain borrowed throughout this synchronous entry.
pub struct CellHeadSourceAuthorityEntryV1<'a> {
    metadata: &'a [CurrentSharedOriginMetadataV1<'a>],
    origin: &'a CellHeadSourceAuthorityOriginV1,
    request: &'a CellHeadSourceAuthorityUseRequestV1,
    leases: [&'a CellHeadSourceAuthorityLeaseV1; 2],
    verifiers: &'a [AuthorityLeaseVerifier; 2],
    bindings: &'a [AuthorityLeaseBinding; 2],
    lease_digests: [Digest32; 2],
    current: &'a dyn Fn() -> [Result<()>; 2],
}
impl CellHeadSourceAuthorityEntryV1<'_> {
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
                return Err(E::Invalid("aggregate actual metadata identity"));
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
    pub(crate) fn work(&self) -> Digest32 {
        self.request.successor_work_digest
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
            return Err(E::Invalid("aggregate exact acknowledged child"));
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
            return Err(E::Invalid("aggregate exact original completion"));
        }
        Ok(())
    }
}

pub struct CellHeadSourceAuthorityOutcomeV1<T> {
    pub outcome: Result<T>,
    pub callback_entered: bool,
    pub authority_postchecks: [Result<()>; 2],
    pub current_postchecks: [Result<()>; 2],
    pub metadata_postchecks: Vec<std::result::Result<(), CognitiveStoreError>>,
    pub release_postcheck: std::result::Result<(), CognitiveStoreError>,
}

#[path = "cognitive_current_cut_aggregate_entry.rs"]
mod entry;
pub use entry::with_current_cell_head_source_authority_v1;

#[path = "cognitive_current_cut_aggregate_preparation.rs"]
mod preparation;
pub use preparation::CellHeadSourceAuthorityPreparationEntryV1;
pub use preparation::CellHeadSourceAuthorityPreparationLeaseV1;
pub use preparation::CellHeadSourceAuthorityPreparationOwnerV1;
pub use preparation::cell_head_source_authority_preparation_bindings_v1;
pub use preparation::with_current_cell_head_source_authority_preparation_v1;

pub use preparation::CellHeadSourceAuthorityParentReplayEntryV1;
pub use preparation::CellHeadSourceAuthorityPreparationReplayEntryV1;
pub use preparation::CellHeadSourceAuthorityReplayOutcomeV1;
pub use preparation::with_current_cell_head_source_authority_parent_replay_v1;
pub use preparation::with_current_cell_head_source_authority_preparation_replay_v1;

#[path = "cognitive_current_cut_three_source.rs"]
mod three;
pub use three::CellHeadThreeSourceAuthorityEntryV1;
pub use three::CellHeadThreeSourceAuthorityLeaseV1;
pub use three::CellHeadThreeSourceAuthorityOutcomeV1;
pub use three::CellHeadThreeSourceAuthorityOwnerV1;
pub use three::cell_head_three_source_authority_use_bindings_v1;
pub use three::with_current_cell_head_three_source_authority_v1;
