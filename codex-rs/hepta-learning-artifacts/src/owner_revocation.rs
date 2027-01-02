//! Revocation publication through the original owner fence and signed CURRENT.
//! The installed source frontier is host-authenticated input, not a credential.

use super::revocation_records::Checkpoint;
use super::revocation_records::Phase;
use super::*;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;

impl LearningArtifactOwnerHost {
    pub(super) fn revocation_registry_receipt(
        &self,
        current: &VerifiedCurrentArtifactHeadV1,
    ) -> Result<Option<RegistrySnapshotReceipt>, ArtifactOwnerHostError> {
        verify_owner_file(
            &self.writer_fence.file,
            &self.root.join("writer").join("owner.lock"),
        )?;
        if current.trust_digest != self.verifier.trust_digest() {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        super::revocation_records::registry_receipt(&self.root, current)
    }

    fn persist_revocation_checkpoint(
        &self,
        checkpoint: &Checkpoint,
    ) -> Result<(), ArtifactOwnerHostError> {
        verify_owner_file(
            &self.writer_fence.file,
            &self.root.join("writer").join("owner.lock"),
        )?;
        let bytes = checkpoint.encode();
        if bytes.len() > MAX_SMALL_RECORD_BYTES {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        ensure_real_directory(&self.root, super::revocation_records::DIRECTORY)?;
        let path = checkpoint.path(&self.root);
        let relative = path
            .strip_prefix(&self.root)
            .map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
        match crate::CreateOnlyArtifactFile::create_beneath_trusted_root(&self.root, relative) {
            Ok(mut file) => {
                verify_owner_file(&file.0, &path)?;
                file.0
                    .write_all(&bytes)
                    .and_then(|()| file.0.sync_all())
                    .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
                verify_owner_file(&file.0, &path)?;
            }
            Err(crate::ArtifactStorageError::AlreadyExists) => {
                let (file, existing) = open_small_record(&path, MAX_SMALL_RECORD_BYTES)?;
                if existing != bytes {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                sync_recovered_owner_file(&file, &path)?;
            }
            Err(error) => return Err(error.into()),
        }
        sync_owner_directory(&self.root.join(super::revocation_records::DIRECTORY))
    }

    pub(crate) fn pending_dataset_revocations(
        &self,
    ) -> Result<Vec<StableId>, ArtifactOwnerHostError> {
        Ok(super::revocation_records::latest(&self.root)?
            .into_iter()
            .filter(|value| value.phase != Phase::Acknowledged)
            .map(|value| value.request.operation_id)
            .collect())
    }

    pub(crate) fn require_no_pending_dataset_revocation(
        &self,
    ) -> Result<(), ArtifactOwnerHostError> {
        if let Some(operation) = self.pending_dataset_revocations()?.into_iter().next() {
            return Err(ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(
                operation,
            ));
        }
        Ok(())
    }

    pub(crate) fn dataset_revocation_checkpoint_exists(
        &self,
        operation_id: &StableId,
    ) -> Result<bool, ArtifactOwnerHostError> {
        Ok(super::revocation_records::latest(&self.root)?
            .iter()
            .any(|value| &value.request.operation_id == operation_id))
    }

    pub(crate) fn publish_dataset_revocation(
        &mut self,
        request: &DatasetRevocationRequest,
        head: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(DatasetRevocationPublicationReceiptV1, bool), ArtifactOwnerHostError> {
        let (mut checkpoint, prepared) =
            self.begin_dataset_revocation(request, head, withdrawals, now)?;
        let replayed = checkpoint.phase == Phase::Acknowledged;
        if checkpoint.phase == Phase::Prepared {
            self.persist_revocation_registry(&mut checkpoint, &prepared)?;
        }
        self.check_revocation_registry(&checkpoint, &prepared)?;
        if checkpoint.phase == Phase::RegistryDurable {
            self.persist_revocation_witness(&mut checkpoint, now)?;
        }
        if checkpoint.phase == Phase::WitnessDurable {
            let current = self
                .discover_current_head(now)?
                .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
            if current.signed != checkpoint.head {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
            self.check_revocation_witness(&checkpoint, now)?;
            checkpoint.phase = Phase::Acknowledged;
            checkpoint.acknowledged_at = Some(now);
            self.persist_revocation_checkpoint(&checkpoint)?;
        }
        let acknowledged_at = checkpoint
            .acknowledged_at
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        self.check_revocation_witness(&checkpoint, acknowledged_at)?;
        // An ACK lookup also requires the immutable signed head record to remain
        // in the original owner's valid chain. It never republishes an old head.
        if read_small_record(&self.signed_head_record_path(head), MAX_SMALL_RECORD_BYTES)?
            != encode_signed_head(head)
            || self.discover_current_head(now)?.is_none()
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        Ok((
            DatasetRevocationPublicationReceiptV1 {
                operation_id: request.operation_id.clone(),
                summary: prepared.summary().clone(),
                registry_receipt: checkpoint
                    .registry_receipt
                    .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?,
                witness_receipt: checkpoint
                    .witness_receipt
                    .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?,
                acknowledged_at,
                authority: AuthorityPosture::DENY_ALL,
            },
            replayed,
        ))
    }

    fn begin_dataset_revocation(
        &self,
        request: &DatasetRevocationRequest,
        head: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(Checkpoint, PreparedDatasetRevocation), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        if let Some(pending) = self.recovery_required_operations()?.first() {
            return Err(ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(
                pending.operation_id.clone(),
            ));
        }
        let mut existing = None;
        for checkpoint in super::revocation_records::latest(&self.root)? {
            if checkpoint.request.operation_id == request.operation_id {
                if checkpoint.request != *request || checkpoint.head != *head {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                existing = Some(checkpoint);
            } else if checkpoint.phase != Phase::Acknowledged {
                return Err(ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(
                    checkpoint.request.operation_id,
                ));
            }
        }
        let predecessor = head.witness.predecessor_head_digest;
        if request.evaluator_id != head.witness.signer_id {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let checkpoint = existing.unwrap_or_else(|| Checkpoint {
            phase: Phase::Prepared,
            request: request.clone(),
            head: head.clone(),
            original_writer_lease_digest: self.verified_lease.lease_digest,
            registry_receipt: None,
            witness_receipt: None,
            acknowledged_at: None,
        });
        if checkpoint.phase == Phase::Acknowledged {
            // Historical ACKs remain a receipt lookup. Source frontier delivery
            // and future-admission protection are separate host obligations.
            let at = checkpoint
                .acknowledged_at
                .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
            self.check_revocation_witness(&checkpoint, at)?;
        } else {
            if checkpoint.phase == Phase::Prepared
                && self
                    .discover_current_head(now)?
                    .is_none_or(|current| current.signed.witness.head_digest != predecessor)
            {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
            if withdrawals.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest)
                || !withdrawals.snapshot().records().iter().any(|record| {
                    record.notice.dataset_digest == request.dataset_digest
                        && record.event_digest == request.source_revocation_digest
                        && record.notice.issued_at <= now
                })
            {
                return Err(ArtifactOwnerHostError::DatasetRevocationNoticeMismatch);
            }
            self.verify_revocation_successor(head, now)?;
        }
        // Authenticate the requested head and notice before reading every
        // committed manifest. The computed successor must still match exactly.
        let registry = self.recover_registry_from_current_chain(predecessor, now)?;
        let prepared = self.prepare_registry_dataset_revocation(&registry, predecessor, request)?;
        if prepared.summary().appended == 0 || prepared.summary().after_head == predecessor {
            return Err(ArtifactOwnerHostError::DatasetRevocationNoChange);
        }
        if prepared.summary().after_head != head.witness.head_digest {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        if checkpoint.phase != Phase::Acknowledged {
            self.persist_revocation_checkpoint(&checkpoint)?;
        }
        Ok((checkpoint, prepared))
    }

    fn verify_revocation_successor(
        &self,
        head: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<(VerifiedCurrentArtifactHeadV1, RegistryHeadRequirementV1), ArtifactOwnerHostError>
    {
        let current = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
        let minimum_generation = if current.signed == *head {
            head.witness.generation
        } else if current.signed.witness.head_digest == head.witness.predecessor_head_digest {
            current
                .signed
                .witness
                .generation
                .next()
                .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?
        } else {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        };
        let requirement = RegistryHeadRequirementV1 {
            registry_id: self.verifier.trust.registry_id.clone(),
            minimum_generation,
            expected_predecessor_head_digest: head.witness.predecessor_head_digest,
            minimum_authority_epoch: current.signed.witness.authority_epoch,
            now,
        };
        let verified = self.verifier.verify_signed_head(
            head,
            &requirement,
            /*require_current_signer*/ true,
        )?;
        Ok((verified, requirement))
    }

    fn check_revocation_registry(
        &self,
        checkpoint: &Checkpoint,
        prepared: &PreparedDatasetRevocation,
    ) -> Result<(), ArtifactOwnerHostError> {
        let receipt = checkpoint
            .registry_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        if receipt.binding != checkpoint.head.binding
            || receipt.head_digest != prepared.summary().after_head
            || self.read_durable_registry(receipt)?.snapshot() != prepared.registry().snapshot()
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(())
    }

    fn persist_revocation_registry(
        &self,
        checkpoint: &mut Checkpoint,
        prepared: &PreparedDatasetRevocation,
    ) -> Result<(), ArtifactOwnerHostError> {
        if checkpoint.phase != Phase::Prepared {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let registry = prepared.registry();
        let binding = checkpoint.head.binding;
        let encoded = encode_snapshot(registry, binding)?;
        let expected = RegistrySnapshotReceipt {
            binding,
            head_digest: prepared.summary().after_head,
            file_digest: Digest32::of_bytes(&encoded),
            records: registry.records().len(),
            encoded_bytes: encoded.len(),
        };
        let relative = PathBuf::from("registries").join(format!(
            "{}-{}.snapshot",
            expected.head_digest, expected.file_digest
        ));
        let receipt =
            match write_registry_snapshot_beneath(&self.root, &relative, registry, binding) {
                Ok(receipt) => receipt,
                Err(crate::ArtifactStorageError::AlreadyExists) => {
                    let path = self.root.join(relative);
                    let file = open_owner_file(&path)?;
                    if read_registry_snapshot(file.try_clone()?, expected)?.snapshot()
                        != registry.snapshot()
                    {
                        return Err(ArtifactOwnerHostError::CheckpointMismatch);
                    }
                    sync_recovered_owner_file(&file, &path)?;
                    expected
                }
                Err(error) => return Err(error.into()),
            };
        sync_owner_directory(&self.root.join("registries"))?;
        checkpoint.registry_receipt = Some(receipt);
        checkpoint.phase = Phase::RegistryDurable;
        self.persist_revocation_checkpoint(checkpoint)
    }

    fn persist_revocation_witness(
        &self,
        checkpoint: &mut Checkpoint,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        if checkpoint.phase != Phase::RegistryDurable {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let (verified, requirement) = self.verify_revocation_successor(&checkpoint.head, now)?;
        let head = &checkpoint.head;
        let encoded = encode_head_witness(&head.witness, head.binding)?;
        let expected = RegistryHeadWitnessReceipt {
            binding: head.binding,
            witness_digest: verified.witness_digest,
            file_digest: Digest32::of_bytes(&encoded),
            encoded_bytes: encoded.len(),
        };
        let relative = Self::witness_path(head.witness.generation, verified.witness_digest);
        let receipt = match write_registry_head_witness_beneath(
            &self.root,
            &relative,
            &head.witness,
            &requirement,
            head.binding,
        ) {
            Ok(receipt) => receipt,
            Err(crate::ArtifactStorageError::AlreadyExists) => {
                let path = self.root.join(relative);
                let file = open_owner_file(&path)?;
                if read_registry_head_witness(file.try_clone()?, expected, &requirement)?
                    != head.witness
                {
                    return Err(ArtifactOwnerHostError::CheckpointMismatch);
                }
                sync_recovered_owner_file(&file, &path)?;
                expected
            }
            Err(error) => return Err(error.into()),
        };
        sync_owner_directory(&self.root.join("witnesses"))?;
        self.persist_signed_head_record(head)?;
        if self
            .discover_current_head(now)?
            .is_none_or(|current| current.signed != *head)
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        checkpoint.witness_receipt = Some(receipt);
        checkpoint.phase = Phase::WitnessDurable;
        self.persist_revocation_checkpoint(checkpoint)
    }

    fn check_revocation_witness(
        &self,
        checkpoint: &Checkpoint,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        let head = &checkpoint.head;
        let requirement = RegistryHeadRequirementV1 {
            registry_id: self.verifier.trust.registry_id.clone(),
            minimum_generation: head.witness.generation,
            expected_predecessor_head_digest: head.witness.predecessor_head_digest,
            minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
            now,
        };
        let verified = self.verifier.verify_signed_head(
            head,
            &requirement,
            /*require_current_signer*/ false,
        )?;
        let receipt = checkpoint
            .witness_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        if receipt.binding != head.binding || receipt.witness_digest != verified.witness_digest {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let path = self.root.join(Self::witness_path(
            head.witness.generation,
            receipt.witness_digest,
        ));
        if read_registry_head_witness(open_owner_file(&path)?, receipt, &requirement)?
            != head.witness
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "owner_revocation_tests.rs"]
mod tests;
