//! Typed historical-material port of the existing artifact writer service.
//! A retained package is not a publication phase, receipt or current authority.

use super::LearningArtifactOwnerService;
use super::LearningArtifactOwnerServiceError as Error;
use super::LearningArtifactPublishRequestV1;
use super::validate_request_against_checkpoint;
use crate::ArtifactPublicationHistoryBindingV1;
use crate::ArtifactPublicationHistoryV1;
use crate::ArtifactPublicationTransactionV1;
use codex_hepta_types::StableId;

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
        if self.draining {
            return Err(Error::ShuttingDown);
        }
        if now < self.last_now {
            return Err(Error::NonMonotonicTime);
        }
        self.last_now = now;
        if binding.operation_id != request.operation_id {
            return Err(Error::RequestMismatch);
        }
        if let Some(blocked) = &self.recovery_required
            && blocked != &request.operation_id
        {
            return Err(Error::RecoveryRequired(blocked.clone()));
        }
        self.validate_request(request)?;
        if let Some(recovery) = self.host.recover_publication(&request.operation_id)? {
            validate_request_against_checkpoint(request, &recovery.checkpoint)?;
        }
        self.authenticate_head(request, now, /*historical*/ false)?;
        // The original pure preview authenticates current admission, withdrawal
        // and writer lease before any history namespace is created.
        let predecessor = self
            .host
            .recover_registry_by_head(request.expected_registry_predecessor_head)?;
        let preview = ArtifactPublicationTransactionV1::begin(
            request.operation_id.clone(),
            request.admission.clone(),
            &self.withdrawal_registry,
            &predecessor,
            request.expected_registry_predecessor_head,
            now,
        )?;
        let mut staged = predecessor;
        self.host
            .stage_compatibility_registration(&preview, &mut staged, now)?;
        if staged.snapshot().head_digest != request.signed_current_head.witness.head_digest {
            return Err(Error::RequestMismatch);
        }
        self.host
            .require_publication_capacity(&self.registry, Some(&request.operation_id))?;
        self.host
            .retain_publication_history(binding, bytes)
            .map_err(Error::from)
    }
}
