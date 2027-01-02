//! Typed historical-material port of the existing artifact writer service.
//! A retained package is not a publication phase, receipt or current authority.

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError as Error;
use super::LearningArtifactPublishRequestV1;
use super::validate_request_against_checkpoint;
use crate::ArtifactOwnerHostError;
use crate::ArtifactPublicationHistoryBindingV1;
use crate::ArtifactPublicationHistoryV1;
use crate::ArtifactPublicationTransactionV1;
use codex_hepta_types::StableId;
use std::sync::atomic::Ordering;

impl LearningArtifactOwnerService {
    /// Read original material, including pending material. Only the original
    /// acknowledged_publication_receipt and consumer checks can authenticate it.
    pub fn publication_history(
        &self,
        operation_id: &StableId,
    ) -> Result<Option<ArtifactPublicationHistoryV1>, Error> {
        Ok(self.host.publication_history(operation_id)?)
    }

    /// Retain exact caller-encoded historical claims under the original fence.
    /// This does not create a Prepared checkpoint, ACK, CURRENT or activation.
    /// The same operation/binding accepts only the same complete bytes.
    pub fn retain_publication_history(
        &mut self,
        request: &LearningArtifactPublishRequestV1,
        binding: &ArtifactPublicationHistoryBindingV1,
        bytes: &[u8],
        now: u64,
    ) -> Result<(), Error> {
        self.with_live_read_excluded(|service| {
            service.require_durable_withdrawal_floor()?;
            service.require_settled_withdrawals()?;
            if service.original_preparation_fenced.load(Ordering::Acquire) {
                return Err(ArtifactOwnerHostError::CurrentObservationUnsettled.into());
            }
            if let Some(operation) = &service.original_preparation_active {
                return Err(Error::RecoveryRequired(operation.clone()));
            }
            if service.draining {
                return Err(Error::ShuttingDown);
            }
            if now < service.last_now {
                return Err(Error::NonMonotonicTime);
            }
            service.last_now = now;
            if binding.operation_id != request.operation_id {
                return Err(Error::RequestMismatch);
            }
            if let Some(blocked) = &service.recovery_required
                && blocked != &request.operation_id
            {
                return Err(Error::RecoveryRequired(blocked.clone()));
            }
            service.validate_request(request)?;
            if let Some(recovery) = service.host.recover_publication(&request.operation_id)? {
                validate_request_against_checkpoint(request, &recovery.checkpoint)?;
            }
            service.authenticate_head(request, now, /*historical*/ false)?;
            // The original pure preview authenticates current admission, withdrawal
            // and writer lease before any history namespace is created.
            let predecessor = service.host.recover_registry_from_current_chain(
                request.expected_registry_predecessor_head,
                now,
            )?;
            let preview = ArtifactPublicationTransactionV1::begin(
                request.operation_id.clone(),
                request.admission.clone(),
                &service.withdrawal_registry,
                &predecessor,
                request.expected_registry_predecessor_head,
                now,
            )?;
            let mut staged = predecessor;
            service
                .host
                .stage_compatibility_registration(&preview, &mut staged, now)?;
            if staged.snapshot().head_digest != request.signed_current_head.witness.head_digest {
                return Err(Error::RequestMismatch);
            }
            service
                .host
                .require_publication_capacity(&service.registry, Some(&request.operation_id))?;
            service.ensure_observation_guard()?;
            let result = service
                .host
                .retain_publication_history(binding, bytes)
                .map_err(Error::from);
            service.release_settled_observation()?;
            result
        })
    }
}
