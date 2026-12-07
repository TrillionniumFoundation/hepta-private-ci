//! A separately issued, derived-only source right. Historical Replay never
//! becomes current permission, and this operation grants no Evaluation.

use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_memory::CurrentSharedOriginMetadataV1;
use codex_hepta_memory::SharedReplayOriginV1;
use codex_hepta_memory::with_current_shared_origin_metadata_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use sha2::Digest;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ParentUseSourceOwner {
    registry_owner: String,
    owner_agent: AgentId,
    current_cut_owner: String,
    recovery_binding: Sha256Digest,
    principal: String,
    consumer_workspace: Sha256Digest,
}

/// Descriptive identity of a privately observed actual completion and ACK.
/// The public decoder grants no historical proof or current source capability.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadParentUseOriginV1 {
    pub(crate) owner: ParentUseSourceOwner,
    pub(crate) sources: SharedReplayOriginV1,
    pub(crate) publication: crate::CellHeadParentUsePublicationIdentityV1,
}

/// Constructed only by this original Current owner around its actual Replay
/// callback and an Artifact-origin value privately produced at the live ACK.
pub struct CellHeadParentUseOriginPreviewV1 {
    origin: CellHeadParentUseOriginV1,
}

impl CellHeadParentUseOriginPreviewV1 {
    pub fn origin(&self) -> &CellHeadParentUseOriginV1 {
        &self.origin
    }
}

/// Explicit selection, not a model election. Same-user consumer in this profile.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParentUseRequestV1 {
    pub consumer_agent: AgentId,
    pub consumer_workspace: Sha256Digest,
    pub successor_work_digest: Digest32,
    pub required_current_head: Digest32,
}

/// Descriptive lease selection. The host always uses its original recovery
/// authority's actual registry verifier; callers cannot substitute an issuer.
pub struct CellHeadParentUseLeaseV1 {
    lease_id: StableId,
    revision: u64,
}

impl CellHeadParentUseLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        if revision == 0 {
            return Err(E::Invalid("derived ParentUse lease revision"));
        }
        Ok(Self { lease_id, revision })
    }

    fn token(
        &self,
        verifier: &AuthorityLeaseVerifier,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentUseRequestV1,
    ) -> Result<codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken> {
        if verifier.owner_id() != origin.owner.registry_owner {
            return Err(E::Invalid(
                "ParentUse is not issued by the original source registry",
            ));
        }
        verifier
            .verify_use(
                self.lease_id.as_str(),
                self.revision,
                &binding(origin, request)?,
            )
            .map_err(|e| E::Authority(e.to_string()))
    }

    fn check_current(
        &self,
        verifier: &AuthorityLeaseVerifier,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentUseRequestV1,
    ) -> Result<()> {
        let token = self.token(verifier, origin, request)?;
        verifier
            .with_verified_use(token, &binding(origin, request)?, || ())
            .map_err(|e| E::Authority(e.to_string()))
    }
}

/// Exact proposal for an explicit original-source administrator. Decoded origin
/// JSON cannot enter this issuer-facing function; it is not a permission.
pub fn cell_head_parent_use_binding_v1(
    preview: &CellHeadParentUseOriginPreviewV1,
    request: &CellHeadParentUseRequestV1,
) -> Result<AuthorityLeaseBinding> {
    binding(&preview.origin, request)
}

pub(crate) fn binding(
    origin: &CellHeadParentUseOriginV1,
    request: &CellHeadParentUseRequestV1,
) -> Result<AuthorityLeaseBinding> {
    if request.successor_work_digest.is_zero()
        || request.required_current_head.is_zero()
        || request.consumer_agent != origin.owner.owner_agent
        || request.consumer_workspace != origin.owner.consumer_workspace
    {
        return Err(E::Invalid("exact derived ParentUse consumer/work/current"));
    }
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    origin
        .sources
        .require_owner_consumer(&origin.owner.owner_agent, &consumer)?;
    Ok(AuthorityLeaseBinding {
        principal_id: origin.owner.principal.clone(),
        operation_class: "cell.head.derived-parent-use.v1".into(),
        destination_id: "hepta.neuron.published-cell-parent.v1".into(),
        scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
            "hepta.cell-head.derived-parent-use.scope.v1",
            &origin.owner,
            &request.consumer_agent,
            &request.consumer_workspace,
            request.successor_work_digest.into_array(),
            request.required_current_head.into_array(),
        ))?)
        .into(),
        payload_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
            "hepta.cell-head.derived-parent-use.origin.v1",
            origin,
        ))?)
        .into(),
    })
}

/// A short, non-Clone live borrow. No public constructor/decoder is available.
/// Metadata identity is current under SQL exclusion; this separate new lease
/// supplies the only derived-purpose permission, checked at every nested use.
pub struct CellHeadParentUseEntryV1<'a> {
    metadata: &'a CurrentSharedOriginMetadataV1<'a>,
    origin: &'a CellHeadParentUseOriginV1,
    request: &'a CellHeadParentUseRequestV1,
    lease: &'a CellHeadParentUseLeaseV1,
    verifier: &'a AuthorityLeaseVerifier,
    lease_digest: Digest32,
    current: &'a dyn Fn() -> Result<()>,
}

impl CellHeadParentUseEntryV1<'_> {
    pub fn check_current(&self) -> Result<()> {
        self.metadata.check_current()?;
        (self.current)()?;
        self.lease
            .check_current(self.verifier, self.origin, self.request)?;
        self.metadata.check_current()?;
        Ok(())
    }

    pub(crate) fn require_publication(
        &self,
        publication: &crate::CellHeadParentUsePublicationIdentityV1,
        work: Digest32,
    ) -> Result<()> {
        self.check_current()?;
        if publication != &self.origin.publication
            || work != self.request.successor_work_digest
            || self.metadata.origin() != &self.origin.sources
        {
            return Err(E::Invalid("derived ParentUse publication/work identity"));
        }
        Ok(())
    }

    pub(crate) fn require_completed(
        &self,
        artifact: Digest32,
        binding: Digest32,
        completed_use: Digest32,
    ) -> Result<()> {
        self.check_current()?;
        if !self
            .origin
            .publication
            .matches_completion(artifact, binding, completed_use)
        {
            return Err(E::Invalid("derived ParentUse original completed identity"));
        }
        Ok(())
    }

    pub(crate) fn require_recovered_publication(
        &self,
        publication: &crate::CellHeadParentUsePublicationIdentityV1,
    ) -> Result<()> {
        self.require_publication(publication, self.request.successor_work_digest)
    }

    pub(crate) fn observed_publication_origin(
        &self,
        identity: crate::CellHeadParentUsePublicationIdentityV1,
    ) -> Result<crate::CellHeadParentUsePublicationOriginV1> {
        self.require_recovered_publication(&identity)?;
        Ok(crate::CellHeadParentUsePublicationOriginV1 {
            identity,
            sources: self.origin.sources.clone(),
        })
    }

    pub(crate) fn inherited_origin(&self) -> Result<&CellHeadParentUseOriginV1> {
        self.check_current()?;
        Ok(self.origin)
    }

    pub(crate) fn current_head(&self) -> Digest32 {
        self.request.required_current_head
    }
    pub(crate) fn lease_digest(&self) -> Digest32 {
        self.lease_digest
    }
    pub(crate) fn origin_digest(&self) -> Result<Digest32> {
        Ok(Digest32::of_bytes(&serde_json::to_vec(self.origin)?))
    }
}

pub struct CellHeadParentUseOutcomeV1<T> {
    pub outcome: T,
    pub authority_postcheck: Result<()>,
    pub current_postcheck: Result<()>,
    pub metadata_postcheck: std::result::Result<(), CognitiveStoreError>,
}

impl HostCurrentCutMemoryV1 {
    fn parent_use_owner(&self) -> Result<ParentUseSourceOwner> {
        let scope = self.authority.scope();
        Ok(ParentUseSourceOwner {
            registry_owner: scope.registry_owner_id.clone(),
            owner_agent: self.owner_agent_id().clone(),
            current_cut_owner: scope.cut_owner_id.clone(),
            recovery_binding: self.authority.binding_digest()?,
            principal: scope.principal_id.clone(),
            consumer_workspace: scope.consumer_workspace_sha256.clone(),
        })
    }

    /// Run an origin observation inside this exact real Replay owner. The
    /// private publication-origin result must contain those same actual sources.
    pub async fn preview_parent_use_origin(
        &self,
        consumer: &FederationConsumerAccess,
        target: &CellHeadMemoryReplayTargetV1,
        rows: &CellHeadSourceRowsViewV1,
        expected: &[SharedExperienceUseV1],
        budget: SharedReplayConsumerBudgetV1,
        observe: impl FnOnce(
            &CellHeadMemoryReplayEntryV1<'_>,
        ) -> std::result::Result<
            crate::CellHeadParentUsePublicationOriginV1,
            CellHeadTrainingErrorV1,
        >,
    ) -> Result<
        SharedReplayConsumerOutcomeV1<
            std::result::Result<CellHeadParentUseOriginPreviewV1, CellHeadTrainingErrorV1>,
        >,
    > {
        let owner = self.parent_use_owner()?;
        self.with_replay(consumer, target, rows, expected, budget, |entry| {
            let publication = observe(entry)?;
            let sources = entry.parent_use_origin()?;
            if sources != publication.sources {
                return Err(CellHeadTrainingErrorV1::SourceUseDenied);
            }
            entry.check_current()?;
            Ok(CellHeadParentUseOriginPreviewV1 {
                origin: CellHeadParentUseOriginV1 {
                    owner,
                    sources,
                    publication: publication.identity,
                },
            })
        })
        .await
    }

    /// Derived-only metadata access. No SharedExperienceUse is manufactured
    /// after expiry, and all original ordinary Replay paths retain their checks.
    pub async fn with_parent_use<T>(
        &self,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentUseRequestV1,
        lease: &CellHeadParentUseLeaseV1,
        budget: SharedReplayConsumerBudgetV1,
        consume: impl FnOnce(&CellHeadParentUseEntryV1<'_>) -> T,
    ) -> Result<CellHeadParentUseOutcomeV1<T>> {
        if origin.owner != self.parent_use_owner()? {
            return Err(E::Invalid("ParentUse original source owner/root/custody"));
        }
        binding(origin, request)?;
        let mut guard = self.current.lock().await;
        self.require_current(&mut guard)?;
        let verifier = self.authority.original_registry_verifier();
        lease.check_current(&verifier, origin, request)?;
        let access = CognitiveAccess::agent_private(self.owner_agent_id().clone());
        let result = with_current_shared_origin_metadata_v1(
            &self.store,
            &access,
            &origin.sources,
            budget,
            |metadata| {
                let current = std::cell::RefCell::new(&mut *guard);
                let check = || self.require_current(&mut current.borrow_mut());
                let token = lease.token(&verifier, origin, request)?;
                let lease_digest = Digest32::of_bytes(&serde_json::to_vec(&(
                    "hepta.cell-head.derived-parent-use.actual-lease.v1",
                    verifier.owner_id(),
                    token.lease(),
                ))?);
                let entry = CellHeadParentUseEntryV1 {
                    metadata,
                    origin,
                    request,
                    lease,
                    verifier: &verifier,
                    lease_digest,
                    current: &check,
                };
                entry.check_current()?;
                let outcome = verifier
                    .with_verified_use(token, &binding(origin, request)?, || consume(&entry))
                    .map_err(|e| E::Authority(e.to_string()))?;
                let authority_postcheck = lease.check_current(&verifier, origin, request);
                let current_postcheck = check();
                Ok::<_, E>((outcome, authority_postcheck, current_postcheck))
            },
        )
        .await?;
        let (outcome, authority_postcheck, current_postcheck) = result.outcome?;
        Ok(CellHeadParentUseOutcomeV1 {
            outcome,
            authority_postcheck,
            current_postcheck,
            metadata_postcheck: result.metadata_postcheck,
        })
    }
}

#[path = "cognitive_current_cut_parent_preparation.rs"]
mod preparation;
pub use preparation::CellHeadParentPreparationEntryV1;
pub use preparation::CellHeadParentPreparationLeaseV1;
pub use preparation::CellHeadParentPreparationOutcomeV1;
pub use preparation::CellHeadParentPreparationRequestV1;
pub use preparation::CellHeadParentReauthorizationPreviewV1;
pub use preparation::cell_head_parent_preparation_binding_v1;

pub use preparation::CellHeadDerivedReplayPairOutcomeV1;
pub use preparation::CellHeadParentReplayEntryV1;
pub use preparation::CellHeadPreparationReplayEntryV1;
pub use preparation::with_current_cell_head_parent_replay_v1;
pub use preparation::with_current_cell_head_preparation_replay_v1;

#[path = "cognitive_current_cut_aggregate.rs"]
mod aggregate;
pub use aggregate::CellHeadSourceAuthorityEntryV1;
pub use aggregate::CellHeadSourceAuthorityLeaseV1;
pub use aggregate::CellHeadSourceAuthorityOutcomeV1;
pub use aggregate::CellHeadSourceAuthorityOwnerV1;
pub use aggregate::CellHeadSourceAuthorityUseRequestV1;
pub use aggregate::cell_head_source_authority_use_bindings_v1;
pub use aggregate::with_current_cell_head_source_authority_v1;

pub use aggregate::CellHeadSourceAuthorityPreparationEntryV1;
pub use aggregate::CellHeadSourceAuthorityPreparationLeaseV1;
pub use aggregate::CellHeadSourceAuthorityPreparationOwnerV1;
pub use aggregate::cell_head_source_authority_preparation_bindings_v1;
pub use aggregate::with_current_cell_head_source_authority_preparation_v1;

pub use aggregate::CellHeadSourceAuthorityParentReplayEntryV1;
pub use aggregate::CellHeadSourceAuthorityPreparationReplayEntryV1;
pub use aggregate::CellHeadSourceAuthorityReplayOutcomeV1;
pub use aggregate::CellHeadThreeSourceAuthorityEntryV1;
pub use aggregate::CellHeadThreeSourceAuthorityLeaseV1;
pub use aggregate::CellHeadThreeSourceAuthorityOutcomeV1;
pub use aggregate::CellHeadThreeSourceAuthorityOwnerV1;
pub use aggregate::cell_head_three_source_authority_use_bindings_v1;
pub use aggregate::with_current_cell_head_source_authority_parent_replay_v1;
pub use aggregate::with_current_cell_head_source_authority_preparation_replay_v1;
pub use aggregate::with_current_cell_head_three_source_authority_v1;
