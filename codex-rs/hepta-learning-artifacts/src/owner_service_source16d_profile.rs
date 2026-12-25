//! Explicit compatibility profile for the original source16d owner protocol.
//!
//! The default owner keeps its current drain rules. This profile separates an
//! exact historical ACK from an admitted pending publication and from a fresh
//! publication. All of them retain the same exclusive writer and current
//! admission, payload, signature, withdrawal, retirement and phase checks.

use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum OwnerPublicationProfile {
    Current,
    Source16dV1,
}

impl LearningArtifactOwnerService {
    /// Open the original source16d physical-frontier and continuation profile.
    /// This does not change any default constructor or create a second writer.
    /// A retained frontier can only extend the supplied authenticated prefix;
    /// it cannot create a grant or renew a writer, signer or publication clock.
    pub fn open_source16d_v1(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_profile(config, false, false, OwnerPublicationProfile::Source16dV1)
    }

    /// Keep the current complete-provenance checks with the explicit original
    /// continuation profile. Existing stores still need the signed CURRENT cut.
    pub fn open_source16d_v1_with_complete_provenance(
        config: LearningArtifactOwnerServiceConfigV1,
    ) -> Result<Self, LearningArtifactOwnerServiceError> {
        Self::open_with_profile(config, true, false, OwnerPublicationProfile::Source16dV1)
    }

    pub(super) fn is_source16d_profile(&self) -> bool {
        self.publication_profile == OwnerPublicationProfile::Source16dV1
    }

    pub(super) fn source16d_publication_preflight(
        &mut self,
        request: &LearningArtifactPublishRequestV1,
        payload: &PublicationPayloadV1<'_>,
        state_changes: Option<&[ArtifactEvent]>,
    ) -> Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError> {
        // A transient or uncertain stop never permits ordinary reconciliation.
        // A fresh split continuation has its separate same-instance entrance.
        if self.draining && !self.durable_drain_requested() {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        self.require_original_withdrawal()?;
        if let Some(operation) = &self.original_preparation_active {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                operation.clone(),
            ));
        }
        if let Some(blocked) = &self.recovery_required
            && blocked != &request.operation_id
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                blocked.clone(),
            ));
        }
        if request.signed_current_head.binding != self.storage_binding
            || request.signed_current_head.witness.predecessor_head_digest
                != request.expected_registry_predecessor_head
            || request.signed_current_head.withdrawal_scope_digest
                != request.admission.withdrawal_scope_digest
        {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }

        let checkpoint = self.host.recover_publication(&request.operation_id)?;
        if self.draining && checkpoint.is_none() {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if let Some(recovery) = &checkpoint {
            validate_request_against_checkpoint(request, &recovery.checkpoint)?;
            validate_source16d_request_material(
                request,
                recovery.checkpoint.withdrawal_head_digest,
            )?;
            if recovery.checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged {
                // Retain the original InvalidSignature rejection before the
                // current, stronger exact ACK/suffix/payload pairing checks.
                self.host
                    .check_acknowledged_head(&recovery.checkpoint, &request.signed_current_head)?;
                let receipt = match payload {
                    PublicationPayloadV1::Ordinary => self.acknowledged_receipt(
                        request,
                        PublicationPayloadV1::Ordinary,
                        state_changes,
                    )?,
                    PublicationPayloadV1::PftShards { verified, .. } => self.acknowledged_receipt(
                        request,
                        PublicationPayloadV1::PftShards {
                            verified,
                            payloads: &[],
                        },
                        state_changes,
                    )?,
                }
                .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
                if self.recovery_required.is_some() {
                    self.registry = self.host.recover_current_registry(self.last_now)?;
                }
                self.recovery_required = None;
                self.release_settled_observation()?;
                return Ok(Some(receipt));
            }
        } else {
            validate_source16d_request_material(request, request.admission.withdrawal_head_digest)?;
        }

        // An old timestamp is accepted only for the historical read above. A
        // pending/new publication still enters every current live phase check.
        if request.now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.host
            .require_unretired_operation(&request.operation_id)?;
        self.host.check_current_writer(request.now)?;
        self.host.verify_live_publication_head(
            &request.signed_current_head,
            request.expected_registry_predecessor_head,
            request.now,
        )?;
        if checkpoint.is_some() {
            // The old reconciliation entrance must not consume an original
            // split-protocol checkpoint after a cold reopen. Preserve the
            // exact source Prepared identity check before the common preview.
            let predecessor = self
                .host
                .recover_registry_by_head(request.expected_registry_predecessor_head)?;
            let prepared = ArtifactPublicationTransactionV1::begin(
                request.operation_id.clone(),
                request.admission.clone(),
                &self.withdrawal_registry,
                &predecessor,
                request.expected_registry_predecessor_head,
                request.now,
            )?;
            self.host.require_recovery_prepared_checkpoint(&prepared)?;
        }
        Ok(None)
    }

    pub(super) fn source16d_preflight_rejected(
        &mut self,
        operation: &StableId,
        error: LearningArtifactOwnerServiceError,
    ) -> LearningArtifactOwnerServiceError {
        self.rejected_requests = self.rejected_requests.saturating_add(1);
        if matches!(
            &error,
            LearningArtifactOwnerServiceError::ShuttingDown
                | LearningArtifactOwnerServiceError::RecoveryRequired(_)
                | LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::PublicationRetired
                        | ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
                )
        ) || self
            .recovery_required
            .as_ref()
            .is_some_and(|blocked| blocked != operation)
        {
            // An unrelated rejected request cannot replace the already active
            // operation's recovery fence or bypass its private continuation.
            return error;
        }
        match self.host.recover_publication(operation) {
            Err(recovery_error) => {
                self.recovery_required = Some(operation.clone());
                recovery_error.into()
            }
            Ok(Some(recovery))
                if recovery.checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged =>
            {
                self.recovery_required = Some(operation.clone());
                error
            }
            Ok(_)
                if matches!(
                    &error,
                    LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::Indeterminate)
                        | LearningArtifactOwnerServiceError::Host(ArtifactOwnerHostError::Storage(
                            crate::ArtifactStorageError::Indeterminate
                        ))
                ) =>
            {
                self.recovery_required = Some(operation.clone());
                error
            }
            Ok(_) => error,
        }
    }
}

fn validate_source16d_request_material(
    request: &LearningArtifactPublishRequestV1,
    original_withdrawal_head: Digest32,
) -> Result<(), LearningArtifactOwnerServiceError> {
    // Preserve the original full-material negative cases. This is additional to
    // the unchanged current live/ACK validators, never a replacement for them.
    crate::verify_artifact_admission_v3(
        &request.admission,
        original_withdrawal_head,
        request.admission.admitted_at,
    )
    .map_err(|_| LearningArtifactOwnerServiceError::RequestMismatch)?;
    let manifest = &request.admission.validated_manifest.manifest;
    if u64::try_from(request.payload.len()).ok() != Some(manifest.encoded_size_bytes)
        || Digest32::of_bytes(&request.payload) != manifest.bytes_digest
    {
        return Err(LearningArtifactOwnerServiceError::RequestMismatch);
    }
    Ok(())
}
