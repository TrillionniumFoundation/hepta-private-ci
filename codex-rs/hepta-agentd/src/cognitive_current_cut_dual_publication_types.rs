//! Private source preview and separately issued exact publication purpose.
use super::*;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseVerifier;
use codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_memory::SharedReplayOriginV1;
use codex_hepta_neuron::CellHeadDualCompletedEntryV1;
use codex_hepta_neuron::CellHeadDualUpdateRequestV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct DualPublicationOwnerIdentity {
    pub(super) registry_owner: String,
    pub(super) owner_agent: AgentId,
    pub(super) current_cut_owner: String,
    pub(super) recovery_binding: Sha256Digest,
    pub(super) principal: String,
    pub(super) consumer_workspace: Sha256Digest,
}
/// Historical exact original source metadata. This record itself grants nothing.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct DualPublicationSourceIdentity {
    pub(super) owner: DualPublicationOwnerIdentity,
    pub(super) sources: SharedReplayOriginV1,
    pub(super) completion_identity: [u8; 32],
}
impl DualPublicationSourceIdentity {
    pub(crate) fn digest(&self) -> PResult<Digest32> {
        let bytes =
            serde_json::to_vec(&("hepta.cell-head.dual-publication.original-sources.v1", self))
                .map_err(|_| PError::Binding("dual original source identity encoding"))?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Produced only after the original strict completion, Replay and Current
/// postchecks have all succeeded. It is an issuer-facing proposal, not a lease.
pub struct CellHeadDualPublicationPreviewV1 {
    pub(crate) source: DualPublicationSourceIdentity,
    pub(crate) candidate: crate::CompletedCellHeadDualPublicationV1,
}
impl CellHeadDualPublicationPreviewV1 {
    pub fn manifest(
        &self,
        created_at: u64,
        expires_at: u64,
    ) -> PResult<codex_hepta_learning_artifacts::LearningArtifactManifestV2> {
        self.candidate.manifest(created_at, expires_at)
    }
    pub fn payload(&self) -> &[u8] {
        self.candidate.payload()
    }
    pub fn binding(&self) -> &codex_hepta_neuron::CellHeadDualFeatureBindingV1 {
        self.candidate.binding()
    }
    pub fn training_request(&self) -> &CellHeadDualUpdateRequestV1 {
        self.candidate.training_request()
    }
}

/// An existing original-registry lease selector, with no issuer or token data.
pub struct CellHeadDualPublicationLeaseV1 {
    lease_id: StableId,
    revision: u64,
}
impl CellHeadDualPublicationLeaseV1 {
    pub fn new(lease_id: StableId, revision: u64) -> PResult<Self> {
        if revision == 0 {
            return Err(PError::Binding("dual publication revision"));
        }
        Ok(Self { lease_id, revision })
    }
    pub(super) fn token(
        &self,
        verifier: &AuthorityLeaseVerifier,
        preview: &CellHeadDualPublicationPreviewV1,
        binding: &AuthorityLeaseBinding,
    ) -> PResult<LeaseVerifiedUseToken> {
        if verifier.owner_id() != preview.source.owner.registry_owner {
            return Err(PError::Binding(
                "publication is not from original source registry",
            ));
        }
        verifier
            .verify_use(self.lease_id.as_str(), self.revision, binding)
            .map_err(|e| PError::Authority(e.to_string()))
    }
}

/// Exact selected Artifact operation. Host wall-clock request.now is deliberately
/// refreshed at use; every immutable manifest/payload/head byte remains bound.
pub(crate) fn publication_operation_digest(
    request: &LearningArtifactPublishRequestV1,
) -> PResult<Digest32> {
    let bytes = serde_json::to_vec(&(
        "hepta.cell-head.dual-publication.artifact-operation.v1",
        request.operation_id.as_str(),
        request
            .admission
            .validated_manifest
            .manifest_digest
            .into_array(),
        Digest32::of_bytes(&request.payload).into_array(),
        request.payload.len() as u64,
        request.signed_current_head.signing_bytes(),
        request.signed_current_head.signature.to_vec(),
        request.expected_registry_predecessor_head.into_array(),
    ))
    .map_err(|_| PError::Binding("dual publication operation encoding"))?;
    Ok(Digest32::of_bytes(&bytes))
}

/// Descriptive exact request for the original administrator; decoded source
/// JSON cannot enter this function as a private live-observed preview.
pub fn cell_head_dual_publication_binding_v1(
    preview: &CellHeadDualPublicationPreviewV1,
    request: &LearningArtifactPublishRequestV1,
) -> PResult<AuthorityLeaseBinding> {
    preview.candidate.require_request(request)?;
    if preview.source.completion_identity != preview.candidate.completion_identity()?.into_array()
        || preview.source.digest()? != preview.candidate.source_root
        || request.expected_registry_predecessor_head.is_zero()
    {
        return Err(PError::Binding(
            "exact dual publication source and predecessor",
        ));
    }
    let bytes = serde_json::to_vec(&(
        "hepta.cell-head.strict-dual-publication.scope.v1",
        &preview.source,
        publication_operation_digest(request)?.into_array(),
    ))
    .map_err(|_| PError::Binding("dual publication purpose encoding"))?;
    Ok(AuthorityLeaseBinding {
        principal_id: preview.source.owner.principal.clone(),
        operation_class: "cell.head.publish.strict-dual-source.action-only.v1".into(),
        destination_id: "hepta.neuron.cell-head-dual-publication".into(),
        scope_sha256: Digest32::of_bytes(&bytes).into_array(),
        payload_sha256: preview.candidate.source_root.into_array(),
    })
}

/// Live original source and distinct publication token, confined to the host
/// callback. It cannot be cloned, decoded, or detached into another purpose.
pub struct CellHeadDualPublicationEntryV1<'a, 'source> {
    pub(crate) preview: &'a CellHeadDualPublicationPreviewV1,
    pub(super) replay: &'a crate::CellHeadDualMemoryReplayEntryV1<'source>,
    pub(super) verifier: &'a AuthorityLeaseVerifier,
    pub(super) lease: &'a CellHeadDualPublicationLeaseV1,
    pub(super) binding: &'a AuthorityLeaseBinding,
    pub(super) operation: Digest32,
}
impl CellHeadDualPublicationEntryV1<'_, '_> {
    pub fn replay(&self) -> &crate::CellHeadDualMemoryReplayEntryV1<'_> {
        self.replay
    }
    pub fn check_current(&self) -> PResult<()> {
        self.replay.check_current()?;
        let token = self
            .lease
            .token(self.verifier, self.preview, self.binding)?;
        self.verifier
            .with_verified_use(token, self.binding, || ())
            .map_err(|e| PError::Authority(e.to_string()))?;
        self.replay.check_current()?;
        Ok(())
    }
    pub(crate) fn require_completed(
        &self,
        completed: &CellHeadDualCompletedEntryV1<'_>,
        model: &crate::CellHeadDualModelUpdateLeaseV1,
    ) -> PResult<()> {
        self.check_current()?;
        self.preview.candidate.require_completed(completed)?;
        self.replay.require_training_use(completed.usage())?;
        let observed = model.read_model_update(completed.usage())?;
        if completed.outcome().model_entry.as_ref().ok() != Some(&observed) {
            return Err(PError::Source(
                CellHeadTrainingErrorV1::AuthorizationChanged,
            ));
        }
        self.check_current()
    }
    pub(crate) fn require_operation(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> PResult<()> {
        if publication_operation_digest(request)? != self.operation {
            return Err(PError::Binding("different actual Artifact operation"));
        }
        Ok(())
    }
}

/// An entered consumer remains visible if the scope wrapper or final check
/// refuses. These independent results never turn an ACK into a permission.
pub struct CellHeadDualPublicationScopeOutcomeV1<T> {
    pub consumer: Option<T>,
    pub scope_exit: PResult<()>,
    pub publication_postcheck: PResult<()>,
}
