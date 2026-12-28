//! Replay checks for the same journal's complete immutable registry suffix.
use super::*;
use crate::ArtifactPublicationIntentV1;

pub(super) fn replay_acknowledged_suffix(
    host: &LearningArtifactOwnerHost,
    request: &LearningArtifactPublishRequestV1,
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    state_changes: &[ArtifactEvent],
) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
    crate::verify_artifact_admission_v3(
        &request.admission,
        request.admission.withdrawal_head_digest,
        request.admission.admitted_at,
    )
    .map_err(ArtifactPublicationError::from)?;
    let receipt = checkpoint
        .registry_receipt
        .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
    let registry = host.recover_registry_by_head(receipt.head_digest)?;
    let intent = ArtifactPublicationIntentV1 {
        operation_id: request.operation_id.clone(),
        admission: request.admission.clone(),
        expected_registry_predecessor_head: request.expected_registry_predecessor_head,
        intent_digest: checkpoint.intent_digest,
    };
    let start = crate::publication_registry_suffix::validate_registry_suffix(&intent, &registry)?;
    let ArtifactEvent::Register { event_id, .. } = &registry.records()[start].event else {
        return Err(ArtifactOwnerHostError::CheckpointMismatch.into());
    };
    if event_id.as_str() != format!("artifact-publication:{}", intent.intent_digest) {
        return Err(ArtifactOwnerHostError::CheckpointMismatch.into());
    }
    if registry.records()[start + 1..]
        .iter()
        .map(|record| &record.event)
        .ne(state_changes.iter())
        || request.signed_current_head.witness.head_digest != receipt.head_digest
    {
        return Err(LearningArtifactOwnerServiceError::RequestMismatch);
    }
    receipt_from_checkpoint(checkpoint)
}

/// Exact registration proposal under this owner's existing fence.
/// It is public state, with no signing, selection or publication authority.
pub struct ArtifactPublicationHeadPreviewV1 {
    pub predecessor: Digest32,
    pub head_digest: Digest32,
    pub generation: codex_hepta_types::Generation,
    pub original_signed_head: Option<SignedCurrentArtifactHeadV1>,
}

impl LearningArtifactOwnerService {
    /// Preview the original bounded publication before the independent signer acts.
    pub fn preview_registered_head(
        &self,
        operation_id: StableId,
        admission: WithdrawalBoundArtifactAdmissionV3,
        now: u64,
    ) -> Result<ArtifactPublicationHeadPreviewV1, LearningArtifactOwnerServiceError> {
        self.preview_publication_with_state_changes(operation_id, admission, &[], now)
    }

    /// Preview only; this creates no checkpoint or current authority.
    pub fn preview_publication_with_state_changes(
        &self,
        operation_id: StableId,
        admission: WithdrawalBoundArtifactAdmissionV3,
        state_changes: &[ArtifactEvent],
        now: u64,
    ) -> Result<ArtifactPublicationHeadPreviewV1, LearningArtifactOwnerServiceError> {
        self.require_settled_withdrawals()?;
        if self.draining {
            return Err(LearningArtifactOwnerServiceError::ShuttingDown);
        }
        if self.original_preparation_fenced.load(Ordering::Acquire) {
            return Err(ArtifactOwnerHostError::Indeterminate.into());
        }
        if self.original_preparation_active {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                self.recovery_required
                    .clone()
                    .unwrap_or_else(|| operation_id.clone()),
            ));
        }
        self.host.require_settled_revocations()?;
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        self.host.require_unretired_operation(&operation_id)?;
        require_supported_suffix(&admission, state_changes)?;
        if let Some(blocked) = &self.recovery_required
            && blocked != &operation_id
        {
            return Err(LearningArtifactOwnerServiceError::RecoveryRequired(
                blocked.clone(),
            ));
        }
        let existing = self.host.recover_publication(&operation_id)?;
        let predecessor = existing
            .as_ref()
            .map_or(self.registry.head_digest(), |recovery| {
                recovery.checkpoint.expected_registry_predecessor_head
            });
        let mut registry = self.host.recover_registry_by_head(predecessor)?;
        let transaction = ArtifactPublicationTransactionV1::begin(
            operation_id,
            admission,
            &self.withdrawal_registry,
            &registry,
            predecessor,
            now,
        )?;
        if existing.is_some_and(|recovery| {
            recovery.checkpoint.intent_digest != transaction.intent().intent_digest
        }) {
            return Err(LearningArtifactOwnerServiceError::RequestMismatch);
        }
        self.host
            .stage_compatibility_registration(&transaction, &mut registry, now)?;
        crate::publication_registry_suffix::stage_state_changes(
            transaction.intent(),
            &mut registry,
            state_changes,
        )?;
        let original_signed_head = self
            .host
            .original_head_for_registry(registry.head_digest(), now)?;
        let generation = if let Some(original) = &original_signed_head {
            original.witness.generation
        } else if predecessor.is_zero() {
            self.host.first_registry_generation()
        } else {
            self.host
                .original_head_for_registry(predecessor, now)?
                .ok_or(LearningArtifactOwnerServiceError::RequestMismatch)?
                .witness
                .generation
                .next()
                .map_err(|_| LearningArtifactOwnerServiceError::InvalidConfiguration)?
        };
        Ok(ArtifactPublicationHeadPreviewV1 {
            predecessor,
            head_digest: registry.head_digest(),
            generation,
            original_signed_head,
        })
    }

    /// Publish an exact bounded state suffix through the current guarded owner.
    pub fn publish_with_state_changes(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        state_changes: &[ArtifactEvent],
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        let now = request.now;
        self.publish_with_state_changes_and_clock(request, state_changes, &mut || Ok(now))
    }

    /// The host's real fallible clock remains sampled at all current phase boundaries.
    pub fn publish_with_state_changes_and_clock(
        &mut self,
        request: LearningArtifactPublishRequestV1,
        state_changes: &[ArtifactEvent],
        clock: &mut dyn FnMut() -> Result<u64, LearningArtifactOwnerServiceError>,
    ) -> Result<ArtifactPublicationReceiptV1, LearningArtifactOwnerServiceError> {
        require_supported_suffix(&request.admission, state_changes)?;
        self.publish_payload_with_state_changes_and_clock(
            request,
            PublicationPayloadV1::Ordinary,
            Some(state_changes),
            clock,
        )
    }

    /// Read an existing exact suffix ACK. This does not resume a phase or renew authority.
    pub fn acknowledged_publication_receipt_with_state_changes(
        &self,
        request: &LearningArtifactPublishRequestV1,
        state_changes: &[ArtifactEvent],
    ) -> Result<Option<ArtifactPublicationReceiptV1>, LearningArtifactOwnerServiceError> {
        require_supported_suffix(&request.admission, state_changes)?;
        self.acknowledged_receipt(request, PublicationPayloadV1::Ordinary, Some(state_changes))
    }
}

fn require_supported_suffix(
    admission: &WithdrawalBoundArtifactAdmissionV3,
    state_changes: &[ArtifactEvent],
) -> Result<(), LearningArtifactOwnerServiceError> {
    // Preserve the original bounded route's single-predecessor restriction.
    // Current ordinary and PFT APIs keep their existing multiparent support.
    if admission.validated_manifest.manifest.predecessor_ids.len() > 1 {
        return Err(ArtifactPublicationError::UnsupportedMultiPredecessorLineage.into());
    }
    if state_changes.len() > crate::publication_registry_suffix::MAX_PUBLICATION_STATE_CHANGES {
        return Err(ArtifactOwnerHostError::Capacity.into());
    }
    Ok(())
}
