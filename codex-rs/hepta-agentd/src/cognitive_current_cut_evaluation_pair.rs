//! An independently granted gen2 comparator inside the existing A/B live borrow.
use super::*;
use std::time::Instant;

/// A separate selector. Candidate Evaluation, ParentUse and ModelUpdate cannot
/// satisfy this binding even when their registry and revision are the same.
pub struct CellHeadBaselineEvaluationLeaseV1 {
    selected: CellHeadEvaluationLeaseV1,
}
impl CellHeadBaselineEvaluationLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> Result<Self> {
        Ok(Self {
            selected: CellHeadEvaluationLeaseV1::new(lease_id, revision)?,
        })
    }
}

pub struct CellHeadPairedEvaluationBindingsV1 {
    pub candidate: [AuthorityLeaseBinding; 2],
    pub baseline: AuthorityLeaseBinding,
}

pub fn cell_head_paired_evaluation_bindings_v1(
    preview: &CellHeadSourceAuthorityPreviewV1,
    request: &CellHeadEvaluationUseRequestV1,
) -> Result<CellHeadPairedEvaluationBindingsV1> {
    Ok(CellHeadPairedEvaluationBindingsV1 {
        candidate: evaluation_bindings(preview.origin(), request)?,
        baseline: baseline_binding(preview.origin(), request)?,
    })
}

fn baseline_operation(phase: CellHeadEvaluationPhaseV1) -> &'static str {
    match phase {
        CellHeadEvaluationPhaseV1::PreparePanel => "cell.head.baseline-evaluation.prepare.v1",
        CellHeadEvaluationPhaseV1::ExecutePanel => "cell.head.baseline-evaluation.execute.v1",
    }
}

fn baseline_binding(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadEvaluationUseRequestV1,
) -> Result<AuthorityLeaseBinding> {
    // Validate complete original domains and their exact consumer with the same
    // constraints as the two candidate grants. This creates no grant itself.
    evaluation_bindings(origin, request)?;
    let baseline = origin.inherited_parent();
    Ok(AuthorityLeaseBinding {
        principal_id: baseline.owner.principal.clone(),
        operation_class: baseline_operation(request.phase).into(),
        destination_id: "hepta.neuron.baseline-cell-evaluation.v1".into(),
        scope_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
            "hepta.cell-head.baseline-evaluation.scope.v1",
            &baseline.owner,
            &request.consumer_agent,
            &request.consumer_workspace,
            request.evaluation_attempt_digest.into_array(),
            request.phase,
            request.phase_work_digest.into_array(),
            request.required_current_head.into_array(),
            request.budget,
        ))?)
        .into(),
        payload_sha256: sha2::Sha256::digest(serde_json::to_vec(&(
            "hepta.cell-head.baseline-evaluation.complete-pair.v1",
            origin,
            baseline,
        ))?)
        .into(),
    })
}

/// Only the private paired entry constructs this borrow. Its candidate entry
/// also checks the additional baseline grant at every nested current check.
pub struct CellHeadPairedEvaluationEntryV1<'entry, 'owners> {
    candidate: &'entry CellHeadEvaluationEntryV1<'owners>,
    baseline_lease_digest: Digest32,
}
impl<'entry, 'owners> CellHeadPairedEvaluationEntryV1<'entry, 'owners> {
    pub fn check_current(&self) -> Result<()> {
        self.candidate.check_current()
    }
    pub fn candidate(&self) -> &CellHeadEvaluationEntryV1<'owners> {
        self.candidate
    }
    pub(crate) fn origin(&self) -> &CellHeadSourceAuthorityOriginV1 {
        self.candidate.origin()
    }
    pub(crate) fn current_head(&self) -> Digest32 {
        self.candidate.current_head()
    }
    pub(crate) fn request(&self) -> &CellHeadEvaluationUseRequestV1 {
        self.candidate.request()
    }
    pub(crate) fn lease_digests(&self) -> [Digest32; 3] {
        let [a, b] = self.candidate.lease_digests();
        [a, b, self.baseline_lease_digest]
    }
    pub(crate) fn require_baseline_completed(
        &self,
        artifact: Digest32,
        binding: Digest32,
        usage: Digest32,
    ) -> Result<()> {
        self.check_current()?;
        if !self
            .origin()
            .inherited_parent()
            .publication
            .matches_completion(artifact, binding, usage)
        {
            return Err(E::Invalid(
                "paired Evaluation exact baseline strict completion",
            ));
        }
        Ok(())
    }
    pub(crate) fn require_baseline_publication(
        &self,
        identity: &crate::CellHeadParentUsePublicationIdentityV1,
    ) -> Result<()> {
        self.check_current()?;
        if identity != &self.origin().inherited_parent().publication {
            return Err(E::Invalid(
                "paired Evaluation full baseline original ACK identity",
            ));
        }
        Ok(())
    }
}

pub struct CellHeadPairedEvaluationOutcomeV1<T> {
    pub candidate: CellHeadEvaluationOutcomeV1<T>,
    /// Independent A comparator grant, checked before and after SQL release
    /// while both Current owners are still borrowed. Does not overwrite T.
    pub baseline_postcheck: Result<()>,
}

pub async fn with_current_cell_head_paired_evaluation_v1<T>(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadEvaluationUseRequestV1,
    owners: [CellHeadEvaluationOwnerV1<'_>; 2],
    baseline: &CellHeadBaselineEvaluationLeaseV1,
    consume: impl FnOnce(&CellHeadPairedEvaluationEntryV1<'_, '_>) -> T,
) -> Result<CellHeadPairedEvaluationOutcomeV1<T>> {
    let started = Instant::now();
    let binding = baseline_binding(origin, request)?;
    let verifier = owners[0].owner.authority.original_registry_verifier();
    let original = &origin.inherited_parent().owner;
    if owners[0].owner.parent_use_owner()? != *original {
        return Err(E::Invalid("paired Evaluation original baseline owner"));
    }
    let token = baseline.selected.token(&verifier, original, &binding)?;
    let baseline_lease_digest = Digest32::of_bytes(&serde_json::to_vec(&(
        "hepta.cell-head.baseline-evaluation.actual-lease.v1",
        original,
        verifier.owner_id(),
        token.lease(),
    ))?);
    verifier
        .with_verified_use(token, &binding, || ())
        .map_err(|error| E::Authority(error.to_string()))?;
    let additional = || baseline.selected.check(&verifier, original, &binding);
    let (candidate, baseline_postcheck) = super::entry::with_current_evaluation_guarded(
        origin,
        request,
        owners,
        started,
        &additional,
        |candidate| {
            consume(&CellHeadPairedEvaluationEntryV1 {
                candidate,
                baseline_lease_digest,
            })
        },
    )
    .await?;
    Ok(CellHeadPairedEvaluationOutcomeV1 {
        candidate,
        baseline_postcheck,
    })
}
