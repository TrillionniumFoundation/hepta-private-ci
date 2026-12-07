//! Each original domain separately grants one exact derived-model Evaluation phase.
//! This does not grant Evaluation access to new input/label source bodies.
use super::*;
use crate::CellHeadSourceAuthorityOriginV1;
use crate::CellHeadSourceAuthorityPreviewV1;

/// A distinct purpose for each complete owner re-entry. Neither phase proves
/// that a Chain prepare/grade occurred; that requires the actual joining owner.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub enum CellHeadEvaluationPhaseV1 {
    PreparePanel,
    ExecutePanel,
}
impl CellHeadEvaluationPhaseV1 {
    pub(crate) fn operation(self) -> &'static str {
        match self {
            Self::PreparePanel => "cell.head.derived-evaluation.prepare.v1",
            Self::ExecutePanel => "cell.head.derived-evaluation.execute.v1",
        }
    }
}

/// Numeric metadata bounds only; this type is not a Replay or Evaluation grant.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct CellHeadEvaluationBudgetV1 {
    pub maximum_content_bytes: u64,
    pub maximum_elapsed_micros: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadEvaluationUseRequestV1 {
    pub consumer_agent: AgentId,
    pub consumer_workspace: Sha256Digest,
    /// Full predeclared slot plan, not the later random panel/cluster identities.
    pub evaluation_attempt_digest: Digest32,
    pub phase: CellHeadEvaluationPhaseV1,
    /// Execute binds all actual prepared commitments and the final whole cluster.
    pub phase_work_digest: Digest32,
    pub required_current_head: Digest32,
    /// The enforced whole-entry budget is part of both original lease bindings.
    pub budget: CellHeadEvaluationBudgetV1,
}

/// Lease selectors only; the selected actual source owner supplies the verifier.
pub struct CellHeadEvaluationLeaseV1 {
    lease_id: StableId,
    revision: u64,
}
impl CellHeadEvaluationLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        if revision == 0 {
            return Err(E::Invalid("derived Evaluation lease revision"));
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
            return Err(E::Invalid("derived Evaluation original registry verifier"));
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
pub fn cell_head_evaluation_use_bindings_v1(
    preview: &CellHeadSourceAuthorityPreviewV1,
    request: &CellHeadEvaluationUseRequestV1,
) -> Result<[AuthorityLeaseBinding; 2]> {
    evaluation_bindings(preview.origin(), request)
}

fn evaluation_bindings(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadEvaluationUseRequestV1,
) -> Result<[AuthorityLeaseBinding; 2]> {
    origin
        .require_shape()
        .map_err(|_| E::Invalid("derived Evaluation complete origin"))?;
    if request.evaluation_attempt_digest.is_zero()
        || request.phase_work_digest.is_zero()
        || request.required_current_head.is_zero()
    {
        return Err(E::Invalid("derived Evaluation exact work/current"));
    }
    let domains = origin.domains();
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let payload = sha2::Sha256::digest(serde_json::to_vec(&(
        "hepta.cell-head.derived-evaluation.origin.v1",
        origin,
    ))?)
    .into();
    let make = |i: usize| -> Result<AuthorityLeaseBinding> {
        let (owner, sources) = domains[i];
        if request.consumer_agent != owner.owner_agent
            || request.consumer_workspace != owner.consumer_workspace
        {
            return Err(E::Invalid("derived Evaluation exact original consumer"));
        }
        sources.require_owner_consumer(&owner.owner_agent, &consumer)?;
        Ok(AuthorityLeaseBinding {
            principal_id: owner.principal.clone(),
            operation_class: request.phase.operation().into(),
            destination_id: "hepta.neuron.derived-cell-evaluation.v1".into(),
            scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
                "hepta.cell-head.derived-evaluation.scope.v1",
                i,
                owner,
                &request.consumer_agent,
                &request.consumer_workspace,
                request.evaluation_attempt_digest.into_array(),
                request.phase,
                request.phase_work_digest.into_array(),
                request.required_current_head.into_array(),
                request.budget,
            ))?)
            .into(),
            payload_sha256: payload,
        })
    };
    Ok([make(0)?, make(1)?])
}

pub struct CellHeadEvaluationOwnerV1<'a> {
    pub owner: &'a HostCurrentCutMemoryV1,
    pub lease: &'a CellHeadEvaluationLeaseV1,
}

/// No public construction/Clone/Deserialize. Both real metadata writers and
/// original Current owners remain borrowed throughout this synchronous entry.
pub struct CellHeadEvaluationEntryV1<'a> {
    metadata: &'a [CurrentSharedOriginMetadataV1<'a>],
    origin: &'a CellHeadSourceAuthorityOriginV1,
    request: &'a CellHeadEvaluationUseRequestV1,
    leases: [&'a CellHeadEvaluationLeaseV1; 2],
    verifiers: &'a [AuthorityLeaseVerifier; 2],
    bindings: &'a [AuthorityLeaseBinding; 2],
    lease_digests: [Digest32; 2],
    current: &'a dyn Fn() -> [Result<()>; 2],
    additional_purpose: &'a dyn Fn() -> Result<()>,
}
impl CellHeadEvaluationEntryV1<'_> {
    pub fn check_current(&self) -> Result<()> {
        (self.additional_purpose)()?;
        for metadata in self.metadata {
            metadata.check_current()?;
        }
        for check in (self.current)() {
            check?;
        }
        let domains = self.origin.domains();
        for (i, (owner, sources)) in domains.into_iter().enumerate() {
            if self.metadata[i].origin() != sources {
                return Err(E::Invalid("derived Evaluation actual metadata identity"));
            }
            self.leases[i].check(&self.verifiers[i], owner, &self.bindings[i])?;
        }
        (self.additional_purpose)()?;
        for metadata in self.metadata {
            metadata.check_current()?;
        }
        for check in (self.current)() {
            check?;
        }
        Ok(())
    }
    pub(crate) fn origin(&self) -> &CellHeadSourceAuthorityOriginV1 {
        self.origin
    }
    pub(crate) fn current_head(&self) -> Digest32 {
        self.request.required_current_head
    }
    pub(crate) fn request(&self) -> &CellHeadEvaluationUseRequestV1 {
        self.request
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
            return Err(E::Invalid("derived Evaluation exact acknowledged child"));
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
            return Err(E::Invalid("derived Evaluation exact original completion"));
        }
        Ok(())
    }
}

pub struct CellHeadEvaluationOutcomeV1<T> {
    pub outcome: Result<T>,
    pub callback_entered: bool,
    pub elapsed_nanos: u128,
    pub authority_postchecks: [Result<()>; 2],
    pub current_postchecks: [Result<()>; 2],
    pub metadata_postchecks: Vec<std::result::Result<(), CognitiveStoreError>>,
    pub release_postcheck: std::result::Result<(), CognitiveStoreError>,
}

#[path = "cognitive_current_cut_evaluation_entry.rs"]
mod entry;
pub use entry::with_current_cell_head_evaluation_v1;

#[path = "cognitive_current_cut_evaluation_pair.rs"]
mod pair;
pub use pair::CellHeadBaselineEvaluationLeaseV1;
pub use pair::CellHeadPairedEvaluationBindingsV1;
pub use pair::CellHeadPairedEvaluationEntryV1;
pub use pair::CellHeadPairedEvaluationOutcomeV1;
pub use pair::cell_head_paired_evaluation_bindings_v1;
pub use pair::with_current_cell_head_paired_evaluation_v1;
