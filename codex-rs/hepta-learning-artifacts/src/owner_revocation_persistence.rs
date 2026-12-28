//! Revocation persistence preserves the current held-file retry checks and
//! independently rereads the actual witness before its denial acknowledgement.
use super::*;

impl LearningArtifactOwnerHost {
    pub(super) fn persist_registry_snapshot(
        &self,
        registry: &ArtifactRegistry,
        binding: Digest32,
    ) -> Result<RegistrySnapshotReceipt, ArtifactOwnerHostError> {
        let encoded = encode_snapshot(registry, binding)?;
        let expected = RegistrySnapshotReceipt {
            binding,
            head_digest: registry.snapshot().head_digest,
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
                    let file = File::open(&path)?;
                    let reopened = read_registry_snapshot(file.try_clone()?, expected)?;
                    if reopened.snapshot().head_digest != expected.head_digest {
                        return Err(ArtifactOwnerHostError::CheckpointMismatch);
                    }
                    sync_recovered_owner_file(&file, &path)?;
                    expected
                }
                Err(error) => return Err(error.into()),
            };
        durability::sync_file_and_parent(&self.root.join(&relative))?;
        Ok(receipt)
    }

    pub(super) fn persist_authenticated_head(
        &self,
        expected_predecessor: Digest32,
        signed: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<(RegistryHeadWitnessReceipt, RegistryHeadRequirementV1), ArtifactOwnerHostError>
    {
        self.require_current_writer(now)?;
        let requirement = self.current_head_requirement(expected_predecessor, signed, now)?;
        let verified = self.verifier.verify_signed_head(
            signed,
            &requirement,
            /*require_current_signer*/ true,
        )?;
        let encoded = encode_head_witness(&signed.witness, signed.binding)?;

        let expected_receipt = RegistryHeadWitnessReceipt {
            binding: signed.binding,
            witness_digest: verified.witness_digest,
            file_digest: Digest32::of_bytes(&encoded),
            encoded_bytes: encoded.len(),
        };
        let relative = PathBuf::from("witnesses").join(format!(
            "{}-{}.witness",
            signed.witness.generation.get(),
            verified.witness_digest
        ));
        let receipt = match write_registry_head_witness_beneath(
            &self.root,
            &relative,
            &signed.witness,
            &requirement,
            signed.binding,
        ) {
            Ok(receipt) => receipt,
            Err(crate::ArtifactStorageError::AlreadyExists) => {
                let path = self.root.join(&relative);
                let file = File::open(&path)?;
                let reopened =
                    read_registry_head_witness(file.try_clone()?, expected_receipt, &requirement)?;
                if reopened != signed.witness {
                    return Err(ArtifactOwnerHostError::CurrentHeadConflict);
                }
                sync_recovered_owner_file(&file, &path)?;
                expected_receipt
            }
            Err(error) => return Err(error.into()),
        };
        durability::sync_file_and_parent(&self.root.join(&relative))?;
        self.persist_signed_head_record(signed)?;
        let discovered = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
        if discovered.signed != *signed {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        Ok((receipt, requirement))
    }

    pub(super) fn current_head_requirement(
        &self,
        expected_predecessor: Digest32,
        signed: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<RegistryHeadRequirementV1, ArtifactOwnerHostError> {
        let current = self.discover_current_head(now)?;
        Ok(match current.as_ref() {
            Some(current) if current.signed.witness.head_digest == signed.witness.head_digest => {
                RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: signed.witness.generation,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
                    now,
                }
            }
            Some(current) if current.signed.witness.head_digest == expected_predecessor => {
                RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: current
                        .signed
                        .witness
                        .generation
                        .next()
                        .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: current.signed.witness.authority_epoch,
                    now,
                }
            }
            None if expected_predecessor == self.verifier.trust.genesis_predecessor_head_digest => {
                RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: self.verifier.trust.minimum_registry_generation,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
                    now,
                }
            }
            Some(_) | None => return Err(ArtifactOwnerHostError::CurrentHeadConflict),
        })
    }

    pub(super) fn require_revocation_witness(
        &self,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
        current: &VerifiedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        let witness = &current.signed.witness;
        let registry = checkpoint
            .registry_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        let receipt = checkpoint
            .witness_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        if registry.head_digest != witness.head_digest
            || registry.binding != current.signed.binding
            || receipt.witness_digest != current.witness_digest
            || receipt.binding != current.signed.binding
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        let requirement = RegistryHeadRequirementV1 {
            registry_id: witness.registry_id.clone(),
            minimum_generation: witness.generation,
            expected_predecessor_head_digest: checkpoint.expected_registry_predecessor_head,
            minimum_authority_epoch: witness.authority_epoch,
            now,
        };
        let path = self.root.join(Self::witness_path(
            witness.generation,
            receipt.witness_digest,
        ));
        if read_registry_head_witness(open_owner_file(&path)?, receipt, &requirement)? != *witness {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        Ok(())
    }
}
