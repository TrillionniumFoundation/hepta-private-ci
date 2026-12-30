//! Descriptor publication reuses the original owner and its exclusive writer fence.
use super::*;
/// Prepared from the original opaque head publication, before descriptor ACK.
pub struct TerminalHeadProvenanceDraftV1 {
    descriptor: TerminalHeadDescriptorV1,
    payload: Vec<u8>,
    head_payload: Vec<u8>,
}
/// Exact descriptor content bound to a host-authorized original owner request.
pub struct PreparedTerminalHeadProvenancePublicationV1 {
    draft: TerminalHeadProvenanceDraftV1,
    request: LearningArtifactPublishRequestV1,
}
impl TerminalHeadProvenanceDraftV1 {
    /// Preserve actual original provenance; this never reconstructs a Cell fence.
    pub fn from_published(
        published: &PublishedTerminalHeadV1,
        head_request: &LearningArtifactPublishRequestV1,
        owner: &LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<Self, TerminalHeadColdErrorV1> {
        let now = current_host_time(now)?;
        let prepared = published.prepared_update();
        if head_request.admission.validated_manifest != published.manifest
            || head_request.payload != prepared.payload()
            || head_request.signed_current_head.binding != published.storage_binding
            || owner.trust_digest() != published.trust_digest
        {
            return Err(TerminalHeadColdErrorV1::Binding("original published head"));
        }
        require_ack(owner, head_request, &published.receipt)?;
        let current = owner
            .current_registry_view(now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        if current.receipt().binding != published.storage_binding
            || current.registry().manifest(prepared.artifact_id())
                != Some(&registry_manifest(&published.manifest))
            || !current.registry().is_eligible(prepared.artifact_id())
        {
            return Err(TerminalHeadColdErrorV1::Binding("current head provenance"));
        }
        let descriptor = TerminalHeadDescriptorV1 {
            head: ColdPublicationHeaderV1::from_request(head_request),
            head_ack: published.receipt.clone(),
            dataset: prepared.dataset().clone(),
            storage_binding: published.storage_binding,
            artifact_trust_digest: published.trust_digest,
            ledger_trust_digest: ledger.verifier().trust_digest(),
            ledger_distribution_digest: ledger.trust_distribution_digest(),
            ledger_scope_digest: ledger.verifier().scope_digest(),
            ledger_trust_generation: ledger.trust_generation(),
            source_bindings: required_lineage(prepared),
            credit_profile_bytes: prepared.credit_profile_bytes().to_vec(),
        };
        let now = current_host_time(now)?;
        validate_descriptor(&descriptor, owner, ledger, now)?;
        owner
            .revalidate_current_registry_view(&current, now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        let payload = codec::encode_descriptor(&descriptor)?;
        Ok(Self {
            descriptor,
            payload,
            head_payload: head_request.payload.clone(),
        })
    }
    pub fn payload(&self) -> &[u8] {
        &self.payload
    }
    /// These identities bind content; they grant no selection authority.
    pub fn required_lineage(&self) -> Vec<Digest32> {
        descriptor_lineage(&self.descriptor)
    }
    pub fn prepare(
        self,
        expected_descriptor_code_digest: Digest32,
        request: LearningArtifactPublishRequestV1,
    ) -> Result<PreparedTerminalHeadProvenancePublicationV1, TerminalHeadColdErrorV1> {
        if expected_descriptor_code_digest.is_zero()
            || request
                .admission
                .validated_manifest
                .manifest
                .training_code_digest
                != expected_descriptor_code_digest
            || request.payload != self.payload
        {
            return Err(TerminalHeadColdErrorV1::Binding(
                "descriptor deployment/payload",
            ));
        }
        validate_descriptor_manifest(
            &self.descriptor,
            &request.admission,
            &self.payload,
            request.admission.admitted_at,
        )?;
        if request.signed_current_head.binding != self.descriptor.storage_binding
            || request.operation_id == self.descriptor.head.operation_id
        {
            return Err(TerminalHeadColdErrorV1::Binding(
                "descriptor owner/operation",
            ));
        }
        Ok(PreparedTerminalHeadProvenancePublicationV1 {
            draft: self,
            request,
        })
    }
}
impl PreparedTerminalHeadProvenancePublicationV1 {
    pub fn publish(
        mut self,
        owner: &mut LearningArtifactOwnerService,
        ledger: &LedgerWriter,
        now: u64,
    ) -> Result<RetainedTerminalHeadColdPinV1, TerminalHeadColdErrorV1> {
        require_ack(
            owner,
            &self.draft.descriptor.head.request(&self.draft.head_payload),
            &self.draft.descriptor.head_ack,
        )?;
        let now = current_host_time(now)?;
        validate_descriptor(&self.draft.descriptor, owner, ledger, now)?;
        let current = owner
            .current_registry_view(now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        let manifest = registry_manifest(&self.draft.descriptor.head.admission.validated_manifest);
        if current.receipt().binding != self.draft.descriptor.storage_binding
            || current.registry().manifest(&manifest.artifact_id) != Some(&manifest)
            || !current.registry().is_eligible(&manifest.artifact_id)
        {
            return Err(TerminalHeadColdErrorV1::Binding(
                "head no longer current eligible",
            ));
        }
        let now = current_host_time(now)?;
        validate_descriptor(&self.draft.descriptor, owner, ledger, now)?;
        owner
            .revalidate_current_registry_view(&current, now)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        self.request.now = now;
        let descriptor = ColdPublicationHeaderV1::from_request(&self.request);
        let descriptor_ack = owner
            .publish(self.request)
            .map_err(TerminalHeadPublicationErrorV1::from)?;
        Ok(RetainedTerminalHeadColdPinV1 {
            descriptor,
            descriptor_ack,
        })
    }
}
