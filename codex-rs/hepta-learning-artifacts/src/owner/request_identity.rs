//! Full current admission and signer policy, preserved rather than replaced by
//! the historical weaker RequestIdentityVerifier facade.

use super::*;

impl LearningArtifactOwnerService {
    pub(super) fn validate_request(
        &self,
        request: &LearningArtifactPublishRequestV1,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let manifest = &request.admission.validated_manifest.manifest;
        if request.signed_current_head.binding != self.storage_binding
            || request.signed_current_head.witness.predecessor_head_digest
                != request.expected_registry_predecessor_head
            || request.signed_current_head.withdrawal_scope_digest
                != self.trust.withdrawal_scope_digest
            || request.admission.withdrawal_scope_digest != self.trust.withdrawal_scope_digest
            || request.payload.len() as u64 != manifest.encoded_size_bytes
            || request.payload.len() > 64 * 1024 * 1024
            || Digest32::of_bytes(&request.payload) != manifest.bytes_digest
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        // Validate the whole admission, not only caller-writable digest fields,
        // including for terminal receipt lookups after credential expiry.
        verify_artifact_admission_v3(
            &request.admission,
            request.admission.withdrawal_head_digest,
            request.admission.admitted_at,
        )
        .map_err(ArtifactPublicationError::from)?;

        Ok(())
    }

    pub(super) fn authenticated_receipt(
        &self,
        request: &LearningArtifactPublishRequestV1,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        let at = checkpoint
            .acknowledged_at
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        let witness_digest = self.authenticate_head(request, at, /*historical*/ true)?;
        if checkpoint
            .witness_receipt
            .is_none_or(|receipt| receipt.witness_digest != witness_digest)
            || checkpoint.registry_receipt.is_none_or(|receipt| {
                receipt.head_digest != request.signed_current_head.witness.head_digest
                    || receipt.binding != self.storage_binding
            })
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        receipt_from_checkpoint(checkpoint)
    }

    pub(super) fn authenticate_head(
        &self,
        request: &LearningArtifactPublishRequestV1,
        now: u64,
        historical: bool,
    ) -> Result<Digest32, LearningArtifactOwnerServiceError> {
        let signed = &request.signed_current_head;
        let witness = &signed.witness;
        let signer = self
            .trust
            .head_signers
            .iter()
            .find(|signer| signer.signer_id == witness.signer_id)
            .ok_or(LearningArtifactOwnerServiceError::RequestMismatch)?;
        if witness.registry_id != self.trust.registry_id
            || witness.signing_key_digest != Digest32::of_bytes(&signer.verifying_key)
            || witness.authority_epoch < signer.minimum_authority_epoch
            || witness.authority_epoch > signer.maximum_authority_epoch
            || witness.issued_at < signer.valid_from
            || witness.issued_at > signer.expires_at
            || signer.revoked_at.is_some_and(|at| witness.issued_at >= at)
            || (!historical
                && (now > signer.expires_at || signer.revoked_at.is_some_and(|at| now >= at)))
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        VerifyingKey::from_bytes(&signer.verifying_key)
            .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?
            .verify_strict(
                &signed.signing_bytes(),
                &Signature::from_bytes(&signed.signature),
            )
            .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?;
        let requirement = RegistryHeadRequirementV1 {
            registry_id: self.trust.registry_id.clone(),
            minimum_generation: self.trust.minimum_registry_generation,
            expected_predecessor_head_digest: request.expected_registry_predecessor_head,
            minimum_authority_epoch: self.trust.minimum_authority_epoch,
            now,
        };
        Ok(validate_registry_head_witness(witness, &requirement)
            .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?
            .witness_digest)
    }
}
