//! Original bounded registry suffix through the existing exclusive owner.
//! The current lease, retirement fence and exact checkpoint remain mandatory.
use super::*;

impl LearningArtifactOwnerHost {
    /// Stage only against this live owner's exact persisted transaction.
    /// The actual publication and signed CURRENT still commit the full suffix.
    pub fn stage_publication_state_changes(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        registry: &mut ArtifactRegistry,
        changes: &[ArtifactEvent],
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_state_change_transaction(transaction, now)?;
        Self::require_suffix_registry_binding(transaction, registry)?;
        crate::publication_registry_suffix::stage_state_changes(
            transaction.intent(),
            registry,
            changes,
        )
    }

    pub(super) fn require_state_change_transaction(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        let writer = self.require_current_writer(now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_settled_revocations()?;
        let intent = transaction.intent();
        self.require_unretired_operation(&intent.operation_id)?;
        if intent
            .admission
            .validated_manifest
            .manifest
            .predecessor_ids
            .len()
            > 1
        {
            return Err(ArtifactPublicationError::UnsupportedMultiPredecessorLineage.into());
        }
        if intent.admission.validated_manifest.manifest.producer_id != writer.producer_id
            || intent.admission.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        let recovered = self
            .recover_publication(&intent.operation_id)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        let expected = checkpoint_from_snapshot(
            &transaction.snapshot(),
            recovered.checkpoint.original_writer_lease_digest,
        );
        if recovered.checkpoint != expected {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(())
    }

    pub(super) fn require_suffix_registry_binding(
        transaction: &ArtifactPublicationTransactionV1,
        registry: &ArtifactRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        let intent = transaction.intent();
        let start = crate::publication_registry_suffix::validate_registry_suffix(intent, registry)?;
        let ArtifactEvent::Register { event_id, .. } = &registry.records()[start].event else {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        };
        if event_id.as_str() != format!("artifact-publication:{}", intent.intent_digest) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(())
    }

    // Preserve the current live-head policy here. Extending expired historical
    // predecessors is a separate owner path, not authority supplied by this lookup.
    pub(crate) fn original_head_for_registry(
        &self,
        head_digest: Digest32,
        now: u64,
    ) -> Result<Option<SignedCurrentArtifactHeadV1>, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.discover_current_head(now)?;
        let mut matched = None;
        for (index, entry) in fs::read_dir(self.root.join("heads"))?.enumerate() {
            if index >= MAX_HEAD_RECORDS * 2 {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            let path = entry?.path();
            let metadata = fs::symlink_metadata(&path)?;
            if metadata.file_type().is_symlink() || !metadata.is_file() {
                return Err(ArtifactOwnerHostError::CurrentHeadContext);
            }
            if path.extension().and_then(|value| value.to_str()) != Some("head") {
                continue;
            }
            let head = decode_signed_head(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
            if path != self.signed_head_record_path(&head) {
                return Err(ArtifactOwnerHostError::CurrentHeadContext);
            }
            if head.witness.head_digest == head_digest {
                if matched.is_some() {
                    return Err(ArtifactOwnerHostError::CurrentHeadFork);
                }
                matched = Some(head);
            }
        }
        self.discover_current_head(now)?;
        Ok(matched)
    }

    pub(crate) fn first_registry_generation(&self) -> Generation {
        self.verifier.trust.minimum_registry_generation
    }
}
