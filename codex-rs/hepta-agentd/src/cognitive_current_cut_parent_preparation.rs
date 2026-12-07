//! A separately issued bounded preparation purpose; never a training work grant.
use super::*;

pub struct CellHeadParentReauthorizationPreviewV1 {
    origin: CellHeadParentUseOriginV1,
}
impl CellHeadParentReauthorizationPreviewV1 {
    pub fn origin(&self) -> &CellHeadParentUseOriginV1 {
        &self.origin
    }
}

/// The intent is an explicitly authorized preparation task, not a journal work.
/// Bounds cover the old metadata and, for the pair entry, the new Replay too.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadParentPreparationRequestV1 {
    pub consumer_agent: AgentId,
    pub consumer_workspace: Sha256Digest,
    pub preparation_digest: Digest32,
    pub required_current_head: Digest32,
    pub budget: SharedReplayConsumerBudgetV1,
}

pub struct CellHeadParentPreparationLeaseV1 {
    lease_id: StableId,
    revision: u64,
}
impl CellHeadParentPreparationLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        if revision == 0 {
            return Err(E::Invalid("Prepare lease revision"));
        }
        Ok(Self { lease_id, revision })
    }
    fn token(
        &self,
        verifier: &AuthorityLeaseVerifier,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentPreparationRequestV1,
    ) -> Result<codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken> {
        if verifier.owner_id() != origin.owner.registry_owner {
            return Err(E::Invalid("Prepare original source registry"));
        }
        verifier
            .verify_use(
                self.lease_id.as_str(),
                self.revision,
                &preparation_binding(origin, request)?,
            )
            .map_err(|error| E::Authority(error.to_string()))
    }
    fn check_current(
        &self,
        verifier: &AuthorityLeaseVerifier,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentPreparationRequestV1,
    ) -> Result<()> {
        verifier
            .with_verified_use(
                self.token(verifier, origin, request)?,
                &preparation_binding(origin, request)?,
                || (),
            )
            .map_err(|error| E::Authority(error.to_string()))
    }
}

/// A current, actually observed original parent produces this proposal. The
/// independent original administrator still issues outside all borrowed locks.
pub fn cell_head_parent_preparation_binding_v1(
    preview: &CellHeadParentReauthorizationPreviewV1,
    request: &CellHeadParentPreparationRequestV1,
) -> Result<AuthorityLeaseBinding> {
    preparation_binding(&preview.origin, request)
}

fn preparation_binding(
    origin: &CellHeadParentUseOriginV1,
    request: &CellHeadParentPreparationRequestV1,
) -> Result<AuthorityLeaseBinding> {
    if request.preparation_digest.is_zero()
        || request.required_current_head.is_zero()
        || request.consumer_agent != origin.owner.owner_agent
        || request.consumer_workspace != origin.owner.consumer_workspace
        || !(1..=16 * 1024 * 1024).contains(&request.budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&request.budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("exact Prepare consumer/intent/current/bounds"));
    }
    origin.sources.require_owner_consumer(
        &origin.owner.owner_agent,
        &FederationConsumerAccess::new(
            request.consumer_agent.clone(),
            request.consumer_workspace.clone(),
        ),
    )?;
    Ok(AuthorityLeaseBinding {
        principal_id: origin.owner.principal.clone(),
        operation_class: "cell.head.prepare-successor.v1".into(),
        destination_id: "hepta.neuron.published-cell-preparation.v1".into(),
        scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
            "hepta.cell-head.prepare-successor.scope.v1",
            &origin.owner,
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
        payload_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
            "hepta.cell-head.prepare-successor.origin.v1",
            origin,
        ))?)
        .into(),
    })
}

/// A distinct private live borrow: it cannot be passed to ParentUse or
/// ModelUpdate. There is no Deserialize/Clone/public authority constructor.
pub struct CellHeadParentPreparationEntryV1<'a> {
    metadata: &'a CurrentSharedOriginMetadataV1<'a>,
    origin: &'a CellHeadParentUseOriginV1,
    request: &'a CellHeadParentPreparationRequestV1,
    lease: &'a CellHeadParentPreparationLeaseV1,
    verifier: &'a AuthorityLeaseVerifier,
    lease_digest: Digest32,
    current: &'a dyn Fn() -> Result<()>,
}
impl CellHeadParentPreparationEntryV1<'_> {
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
        intent: Digest32,
    ) -> Result<()> {
        self.check_current()?;
        if publication != &self.origin.publication
            || intent != self.request.preparation_digest
            || self.metadata.origin() != &self.origin.sources
        {
            return Err(E::Invalid("Prepare publication/intent identity"));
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
        if !self
            .origin
            .publication
            .matches_completion(artifact, binding, usage)
        {
            return Err(E::Invalid("Prepare original completed identity"));
        }
        Ok(())
    }
    pub(crate) fn require_recovered_publication(
        &self,
        publication: &crate::CellHeadParentUsePublicationIdentityV1,
    ) -> Result<()> {
        self.require_publication(publication, self.request.preparation_digest)
    }
    pub(crate) fn current_head(&self) -> Digest32 {
        self.request.required_current_head
    }
    pub(crate) fn intent(&self) -> Digest32 {
        self.request.preparation_digest
    }
    pub(crate) fn lease_digest(&self) -> Digest32 {
        self.lease_digest
    }
    pub(crate) fn origin_digest(&self) -> Result<Digest32> {
        Ok(Digest32::of_bytes(&serde_json::to_vec(self.origin)?))
    }
    pub(crate) fn successor_origin(&self) -> Result<CellHeadParentUseOriginV1> {
        self.check_current()?;
        Ok(self.origin.clone())
    }
    pub(crate) fn successor_request(&self, work: Digest32) -> Result<CellHeadParentUseRequestV1> {
        self.check_current()?;
        let request = CellHeadParentUseRequestV1 {
            consumer_agent: self.request.consumer_agent.clone(),
            consumer_workspace: self.request.consumer_workspace.clone(),
            successor_work_digest: work,
            required_current_head: self.request.required_current_head,
        };
        binding(self.origin, &request)?;
        Ok(request)
    }
}

/// A distinct outcome whose entered result survives independent final failures.
pub struct CellHeadParentPreparationOutcomeV1<T> {
    pub outcome: T,
    pub authority_postcheck: Result<()>,
    pub current_postcheck: Result<()>,
    pub metadata_postcheck: std::result::Result<(), CognitiveStoreError>,
}

impl HostCurrentCutMemoryV1 {
    /// Re-observe the original publication under actual current ParentUse.
    /// This grants no new purpose; the returned preview cannot issue a lease.
    pub async fn preview_parent_reauthorization(
        &self,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentUseRequestV1,
        lease: &CellHeadParentUseLeaseV1,
        budget: SharedReplayConsumerBudgetV1,
        observe: impl FnOnce(
            &CellHeadParentUseEntryV1<'_>,
        ) -> std::result::Result<
            crate::CellHeadParentUsePublicationOriginV1,
            CellHeadTrainingErrorV1,
        >,
    ) -> Result<
        CellHeadParentUseOutcomeV1<
            std::result::Result<CellHeadParentReauthorizationPreviewV1, CellHeadTrainingErrorV1>,
        >,
    > {
        self.with_parent_use(origin, request, lease, budget, |entry| {
            let publication = observe(entry)?;
            entry
                .require_recovered_publication(&publication.identity)
                .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
            if publication.sources != entry.origin.sources {
                return Err(CellHeadTrainingErrorV1::SourceUseDenied);
            }
            entry
                .check_current()
                .map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied)?;
            Ok(CellHeadParentReauthorizationPreviewV1 {
                origin: entry.origin.clone(),
            })
        })
        .await
    }

    pub async fn with_parent_preparation<T>(
        &self,
        origin: &CellHeadParentUseOriginV1,
        request: &CellHeadParentPreparationRequestV1,
        lease: &CellHeadParentPreparationLeaseV1,
        consume: impl FnOnce(&CellHeadParentPreparationEntryV1<'_>) -> T,
    ) -> Result<CellHeadParentPreparationOutcomeV1<T>> {
        if origin.owner != self.parent_use_owner()? {
            return Err(E::Invalid("Prepare original source owner/root/custody"));
        }
        preparation_binding(origin, request)?;
        let mut guard = tokio::time::timeout(
            std::time::Duration::from_micros(request.budget.maximum_elapsed_micros),
            self.current.lock(),
        )
        .await
        .map_err(|_| E::Fenced("Prepare Current mutex acquisition deadline"))?;
        self.require_current(&mut guard)?;
        let verifier = self.authority.original_registry_verifier();
        lease.check_current(&verifier, origin, request)?;
        let access = CognitiveAccess::agent_private(self.owner_agent_id().clone());
        let result = with_current_shared_origin_metadata_v1(
            &self.store,
            &access,
            &origin.sources,
            request.budget,
            |metadata| {
                let current = std::cell::RefCell::new(&mut *guard);
                let check = || self.require_current(&mut current.borrow_mut());
                run_preparation(origin, request, lease, &verifier, metadata, &check, consume)
            },
        )
        .await?;
        let (outcome, authority_postcheck, current_postcheck) = result.outcome?;
        Ok(CellHeadParentPreparationOutcomeV1 {
            outcome,
            authority_postcheck,
            current_postcheck,
            metadata_postcheck: result.metadata_postcheck,
        })
    }
}

fn run_preparation<T>(
    origin: &CellHeadParentUseOriginV1,
    request: &CellHeadParentPreparationRequestV1,
    lease: &CellHeadParentPreparationLeaseV1,
    verifier: &AuthorityLeaseVerifier,
    metadata: &CurrentSharedOriginMetadataV1<'_>,
    current: &dyn Fn() -> Result<()>,
    consume: impl FnOnce(&CellHeadParentPreparationEntryV1<'_>) -> T,
) -> Result<(T, Result<()>, Result<()>)> {
    let token = lease.token(verifier, origin, request)?;
    let lease_digest = Digest32::of_bytes(&serde_json::to_vec(&(
        "hepta.cell-head.prepare-successor.actual-lease.v1",
        verifier.owner_id(),
        token.lease(),
    ))?);
    let entry = CellHeadParentPreparationEntryV1 {
        metadata,
        origin,
        request,
        lease,
        verifier,
        lease_digest,
        current,
    };
    entry.check_current()?;
    let outcome = verifier
        .with_verified_use(token, &preparation_binding(origin, request)?, || {
            consume(&entry)
        })
        .map_err(|error| E::Authority(error.to_string()))?;
    let authority_postcheck = lease.check_current(verifier, origin, request);
    let current_postcheck = current();
    Ok((outcome, authority_postcheck, current_postcheck))
}

#[path = "cognitive_current_cut_derived_pair.rs"]
mod paired;
pub use paired::CellHeadDerivedReplayPairOutcomeV1;
pub use paired::CellHeadParentReplayEntryV1;
pub use paired::CellHeadPreparationReplayEntryV1;
pub use paired::with_current_cell_head_parent_replay_v1;
pub use paired::with_current_cell_head_preparation_replay_v1;
