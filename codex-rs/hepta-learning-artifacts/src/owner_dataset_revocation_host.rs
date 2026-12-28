//! Revocation publication through the original owner fence and signed CURRENT.
//! The installed source frontier is host-authenticated input, not a credential.

use super::dataset_revocation_records::Checkpoint;
use super::dataset_revocation_records::Phase;
use super::*;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;

impl LearningArtifactOwnerHost {
    pub(crate) fn pending_dataset_revocations(
        &self,
    ) -> Result<Vec<StableId>, ArtifactOwnerHostError> {
        Ok(super::dataset_revocation_records::latest(&self.root)?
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
        Ok(super::dataset_revocation_records::latest(&self.root)?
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
        // An acknowledged retry must reconcile the exact existing bytes and
        // validate their relation to actual CURRENT without republishing history.
        super::dataset_revocation_records::reconcile_acknowledged(&self.root, &checkpoint)?;
        super::revocation_current::inspect(
            &self.store_reader(),
            /*request*/ None,
            /*dataset_operation*/ None,
            now,
        )?;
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
        let writer = self.require_current_writer(now)?;
        if self.recover_publication(&request.operation_id)?.is_some() {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        if let Some(pending) = self.recovery_required_operations()?.first() {
            return Err(ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(
                pending.operation_id.clone(),
            ));
        }
        let mut existing = None;
        for checkpoint in super::dataset_revocation_records::latest(&self.root)? {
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
        let checkpoint = existing.unwrap_or_else(|| Checkpoint {
            phase: Phase::Prepared,
            request: request.clone(),
            head: head.clone(),
            original_writer_lease_digest: writer.lease_digest,
            registry_receipt: None,
            witness_receipt: None,
            acknowledged_at: None,
        });
        let store = self.store_reader();
        let proof = super::revocation_current::inspect(
            &store,
            /*request*/ None,
            Some(&request.operation_id),
            now,
        )?;
        if checkpoint.phase == Phase::Prepared
            && proof.current.signed.witness.head_digest != head.witness.predecessor_head_digest
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        if checkpoint.phase != Phase::Acknowledged
            && (withdrawals.scope_digest() != Some(self.verifier.trust.withdrawal_scope_digest)
                || !withdrawals.snapshot().records().iter().any(|record| {
                    record.notice.dataset_digest == request.dataset_digest
                        && record.event_digest == request.source_revocation_digest
                        && record.notice.issued_at <= now
                }))
        {
            return Err(ArtifactOwnerHostError::DatasetRevocationNoticeMismatch);
        }
        // The same original-file derivation is used by the strict reader. It
        // authenticates the exact adjacent head, original notice and every V2
        // manifest before this operation creates its first checkpoint.
        let prepared =
            super::dataset_revocation_current::validate_chain(&store, &proof, &checkpoint, now)?;
        if prepared.summary().direct_artifacts.iter().any(|artifact| {
            prepared
                .registry()
                .manifest(artifact)
                .is_none_or(|manifest| {
                    manifest.producer_id != writer.producer_id
                        || manifest.producer_id == request.evaluator_id
                })
        }) {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        self.require_current_writer(now)?;
        if checkpoint.phase != Phase::Acknowledged {
            checkpoint.persist(&self.root)?;
        }
        Ok((checkpoint, prepared))
    }

    fn verify_revocation_successor(
        &self,
        head: &SignedCurrentArtifactHeadV1,
        operation: &StableId,
        now: u64,
    ) -> Result<(VerifiedCurrentArtifactHeadV1, RegistryHeadRequirementV1), ArtifactOwnerHostError>
    {
        let store = self.store_reader();
        let proof = super::revocation_current::inspect(
            &store,
            /*request*/ None,
            Some(operation),
            now,
        )?;
        let requirement = super::revocation_current::exact_requirement(&store, &proof, head, now)?;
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
                    let file = open_owner_file(&self.root.join(relative))?;
                    if read_registry_snapshot(file.try_clone()?, expected)?.snapshot()
                        != registry.snapshot()
                    {
                        return Err(ArtifactOwnerHostError::CheckpointMismatch);
                    }
                    sync_recovered_owner_file(&file)?;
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
        if checkpoint.phase != Phase::RegistryDurable {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let (verified, requirement) = self.verify_revocation_successor(
            &checkpoint.head,
            &checkpoint.request.operation_id,
            now,
        )?;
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
                let file = open_owner_file(&self.root.join(relative))?;
                if read_registry_head_witness(file.try_clone()?, expected, &requirement)?
                    != head.witness
                {
                    return Err(ArtifactOwnerHostError::CheckpointMismatch);
                }
                sync_recovered_owner_file(&file)?;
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
        if read_registry_head_witness(open_owner_file(&path)?, receipt, &requirement)?
            != head.witness
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "owner_dataset_revocation_tests.rs"]
mod tests;
