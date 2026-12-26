//! Revocation publication through the original owner fence and signed CURRENT.
//! The installed source frontier is host-authenticated input, not a credential.

use super::revocation_records::Checkpoint;
use super::revocation_records::Phase;
use super::*;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;

impl LearningArtifactOwnerHost {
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

    // Original direct Host controls use the same real O lock. Production
    // Service keeps its existing guard across every unresolved outcome below.
    #[cfg(test)]
    pub(crate) fn publish_dataset_revocation(
        &mut self,
        request: &DatasetRevocationRequest,
        head: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(DatasetRevocationPublicationReceiptV1, bool), ArtifactOwnerHostError> {
        let observation = self.acquire_current_observation_exclusive()?;
        self.publish_dataset_revocation_with_observation(
            request,
            head,
            withdrawals,
            now,
            &observation,
        )
    }

    pub(crate) fn publish_dataset_revocation_with_observation(
        &mut self,
        request: &DatasetRevocationRequest,
        head: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
        observation: &super::owner_observation::CurrentObservationGuardV1,
    ) -> Result<(DatasetRevocationPublicationReceiptV1, bool), ArtifactOwnerHostError> {
        observation.require_owner_root(&self.root)?;
        let (mut checkpoint, prepared) =
            self.begin_dataset_revocation(request, head, withdrawals, now)?;
        let replayed = checkpoint.phase == Phase::Acknowledged;
        if checkpoint.phase == Phase::Prepared {
            self.require_current_writer(now)?;
            self.persist_dataset_revocation_registry(&mut checkpoint, &prepared)?;
            observation.require_owner_root(&self.root)?;
        }
        self.check_revocation_registry(&checkpoint, &prepared)?;
        if checkpoint.phase == Phase::RegistryDurable {
            self.persist_revocation_witness(&mut checkpoint, now)?;
            observation.require_owner_root(&self.root)?;
        }
        if checkpoint.phase == Phase::WitnessDurable {
            self.require_current_writer(now)?;
            self.require_dataset_revocation_identity(&checkpoint.request.operation_id)?;
            let current = self
                .discover_current_head(now)?
                .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
            if current.signed != checkpoint.head {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
            self.check_revocation_witness(&checkpoint, now)?;
            checkpoint.phase = Phase::Acknowledged;
            checkpoint.acknowledged_at = Some(now);
            checkpoint.persist(&self.root)?;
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
        super::revocation_records::sync_acknowledgement(&self.root, &checkpoint)?;
        observation.require_owner_root(&self.root)?;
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
        &mut self,
        request: &DatasetRevocationRequest,
        head: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        now: u64,
    ) -> Result<(Checkpoint, PreparedDatasetRevocation), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_dataset_revocation_identity(&request.operation_id)?;
        let pending = self.recovery_required_operations()?;
        let pending = self.reconcile_retired_operations(
            pending,
            withdrawals,
            head.binding,
            now,
        )?;
        let pending = self.reconcile_current_closures(
            pending,
            withdrawals,
            head.binding,
            now,
        )?;
        let pending = self.reconcile_withdrawn_current_closures(
            pending,
            withdrawals,
            head.binding,
            now,
        )?;
        if let Some(pending) = pending.first() {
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
        let registry = self.recover_registry_by_head(predecessor)?;
        let prepared = self.prepare_registry_dataset_revocation(&registry, predecessor, request)?;
        if prepared.summary().appended == 0 || prepared.summary().after_head == predecessor {
            return Err(ArtifactOwnerHostError::DatasetRevocationNoChange);
        }
        if prepared.summary().after_head != head.witness.head_digest {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        if checkpoint.phase != Phase::Acknowledged {
            checkpoint.persist(&self.root)?;
        }
        Ok((checkpoint, prepared))
    }

    // This namespace never aliases a Current publication, retirement or
    // closure. In particular an old dataset request cannot revive that intent.
    pub(super) fn require_dataset_revocation_identity(
        &self,
        operation: &StableId,
    ) -> Result<(), ArtifactOwnerHostError> {
        if self.retirement_record(operation)?.is_some() {
            return Err(ArtifactOwnerHostError::PublicationRetired);
        }
        self.require_unclosed_operation(operation)?;
        if self.recover_publication(operation)?.is_some() {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        Ok(())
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

    fn persist_dataset_revocation_registry(
        &self,
        checkpoint: &mut Checkpoint,
        prepared: &PreparedDatasetRevocation,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_dataset_revocation_identity(&checkpoint.request.operation_id)?;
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
                    let path = self.root.join(&relative);
                    let file = open_owner_file(&path)?;
                    if read_registry_snapshot(file.try_clone()?, expected)?.snapshot()
                        != registry.snapshot()
                    {
                        return Err(ArtifactOwnerHostError::CheckpointMismatch);
                    }
                    verify_owner_file(&file, &path)?;
                    sync_recovered_owner_file(&file, &path)?;
                    expected
                }
                Err(error) => return Err(error.into()),
            };
        sync_owner_directory(&self.root.join("registries"))?;
        checkpoint.registry_receipt = Some(receipt);
        checkpoint.phase = Phase::RegistryDurable;
        checkpoint.persist(&self.root)
    }

    fn persist_revocation_witness(
        &self,
        checkpoint: &mut Checkpoint,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.require_dataset_revocation_identity(&checkpoint.request.operation_id)?;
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
                let path = self.root.join(&relative);
                let file = open_owner_file(&path)?;
                if read_registry_head_witness(file.try_clone()?, expected, &requirement)?
                    != head.witness
                {
                    return Err(ArtifactOwnerHostError::CheckpointMismatch);
                }
                verify_owner_file(&file, &path)?;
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
        checkpoint.persist(&self.root)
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
        let file = open_owner_file(&path)?;
        if read_registry_head_witness(file.try_clone()?, receipt, &requirement)? != head.witness {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        verify_owner_file(&file, &path)?;
        Ok(())
    }
}

#[cfg(test)]
#[path = "owner_dataset_revocation_tests.rs"]
mod tests;
