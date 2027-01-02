//! Explicit v2 revocation in the original owner checkpoint journal. No
//! publication admission or payload receipt is synthesized for a denial.
use super::*;
use crate::LearningArtifactRevokeRequestV1;
use crate::StateChange;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactRevocationBindingV2 {
    pub change: StateChange,
    pub signed_head_digest: Digest32,
}

impl ArtifactRevocationBindingV2 {
    pub(super) fn encode_suffix(&self) -> String {
        format!(
            "{}\n{}\n{}\n{}\n{}\n",
            self.change.event_id,
            self.change.artifact_id,
            self.change.evaluator_id,
            self.change.reason_digest,
            self.signed_head_digest
        )
    }
}

pub(super) fn decode_binding(
    fields: &[&str],
) -> Result<ArtifactRevocationBindingV2, ArtifactOwnerHostError> {
    let id = |value: &str| {
        StableId::new(value.to_owned()).map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)
    };
    Ok(ArtifactRevocationBindingV2 {
        change: StateChange {
            event_id: id(fields[0])?,
            artifact_id: id(fields[1])?,
            evaluator_id: id(fields[2])?,
            reason_digest: parse_digest(fields[3])?,
        },
        signed_head_digest: parse_digest(fields[4])?,
    })
}

fn state_digest(checkpoint: &ArtifactOwnerPublicationCheckpointV1) -> Digest32 {
    let mut unsigned = checkpoint.clone();
    unsigned.state_digest = Digest32::ZERO;
    Digest32::of_bytes(
        &[
            b"hepta.learning-artifacts.revocation-state.v2".as_slice(),
            &encode_checkpoint(&unsigned),
        ]
        .concat(),
    )
}

pub(super) fn validate_checkpoint(
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<(), ArtifactOwnerHostError> {
    let binding = checkpoint
        .revocation
        .as_ref()
        .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
    let mut intent = b"hepta.learning-artifacts.revocation-intent.v2".to_vec();
    push_id(&mut intent, &checkpoint.operation_id);
    intent.extend_from_slice(binding.encode_suffix().as_bytes());
    intent.extend_from_slice(checkpoint.withdrawal_scope_digest.as_array());
    intent.extend_from_slice(checkpoint.withdrawal_head_digest.as_array());
    intent.extend_from_slice(checkpoint.expected_registry_predecessor_head.as_array());
    if checkpoint.intent_digest != Digest32::of_bytes(&intent)
        || checkpoint.operation_id != binding.change.event_id
        || checkpoint.original_writer_lease_digest.is_zero()
        || checkpoint.withdrawal_scope_digest.is_zero()
        || !checkpoint.admission_digest.is_zero()
        || binding.change.reason_digest.is_zero()
        || binding.signed_head_digest.is_zero()
        || checkpoint.intent_digest.is_zero()
        || checkpoint.phase == ArtifactPublicationPhaseV1::PayloadDurable
        || checkpoint.state_digest != state_digest(checkpoint)
        || (phase_code(checkpoint.phase) >= phase_code(ArtifactPublicationPhaseV1::RegistryDurable))
            != checkpoint.registry_receipt.is_some()
        || (phase_code(checkpoint.phase) >= phase_code(ArtifactPublicationPhaseV1::WitnessDurable))
            != checkpoint.witness_receipt.is_some()
        || (checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged)
            != checkpoint.acknowledged_at.is_some()
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(())
}

impl LearningArtifactOwnerHost {
    pub(crate) fn apply_revocation(
        &self,
        request: &LearningArtifactRevokeRequestV1,
        predecessor: &ArtifactRegistry,
        withdrawal_head_digest: Digest32,
    ) -> Result<(ArtifactOwnerPublicationCheckpointV1, ArtifactRegistry), ArtifactOwnerHostError>
    {
        let writer = self.require_current_writer(request.now)?;
        self.require_no_pending_dataset_revocation()?;
        self.require_unretired_operation(&request.operation_id)?;
        let signed = &request.signed_current_head;
        let prior = self.recover_publication(&request.operation_id)?;
        let mut staged = predecessor.clone();
        let manifest = predecessor
            .manifest(&request.change.artifact_id)
            .ok_or(ArtifactOwnerHostError::RegistryPredecessorMismatch)?;
        if request.operation_id != request.change.event_id
            || predecessor.snapshot().head_digest != request.expected_registry_predecessor_head
            || manifest.producer_id != writer.producer_id
            || request.change.evaluator_id != signed.witness.signer_id
            || request.change.evaluator_id == manifest.producer_id
            || signed.withdrawal_scope_digest != self.verifier.trust.withdrawal_scope_digest
            || signed.witness.predecessor_head_digest != request.expected_registry_predecessor_head
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        staged.append(ArtifactEvent::Revoke(request.change.clone()))?;
        if signed.witness.head_digest != staged.snapshot().head_digest {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let signed_head_digest =
            Digest32::of_bytes(&[signed.signing_bytes(), signed.signature.to_vec()].concat());
        let binding = ArtifactRevocationBindingV2 {
            change: request.change.clone(),
            signed_head_digest,
        };
        let withdrawal_head = prior.as_ref().map_or(withdrawal_head_digest, |value| {
            value.checkpoint.withdrawal_head_digest
        });
        let mut intent_bytes = b"hepta.learning-artifacts.revocation-intent.v2".to_vec();
        push_id(&mut intent_bytes, &request.operation_id);
        intent_bytes.extend_from_slice(binding.encode_suffix().as_bytes());
        intent_bytes.extend_from_slice(signed.withdrawal_scope_digest.as_array());
        intent_bytes.extend_from_slice(withdrawal_head.as_array());
        intent_bytes.extend_from_slice(request.expected_registry_predecessor_head.as_array());
        let intent_digest = Digest32::of_bytes(&intent_bytes);
        let mut checkpoint = if let Some(prior) = prior {
            if prior.checkpoint.revocation.as_ref() != Some(&binding)
                || prior.checkpoint.intent_digest != intent_digest
            {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            prior.checkpoint
        } else {
            ArtifactOwnerPublicationCheckpointV1 {
                revocation: Some(binding),
                operation_id: request.operation_id.clone(),
                phase: ArtifactPublicationPhaseV1::Prepared,
                intent_digest,
                admission_digest: Digest32::ZERO,
                withdrawal_scope_digest: signed.withdrawal_scope_digest,
                withdrawal_head_digest: withdrawal_head,
                expected_registry_predecessor_head: request.expected_registry_predecessor_head,
                state_digest: Digest32::ZERO,
                original_writer_lease_digest: writer.lease_digest,
                registry_receipt: None,
                witness_receipt: None,
                acknowledged_at: None,
                authority: AuthorityPosture::DENY_ALL,
            }
        };
        // A settled exact retry is history, not a new mutation under an old
        // expired head. Reestablish ACK durability before reporting it.
        if checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged {
            self.reconcile_acknowledged_publication(&checkpoint)?;
            return Ok((checkpoint, staged));
        }
        let requirement = self.revocation_head_requirement(
            request.expected_registry_predecessor_head,
            signed,
            request.now,
        )?;
        self.verifier.verify_signed_head(
            signed,
            &requirement,
            /*require_current_signer*/ true,
        )?;
        self.require_publication_capacity(&staged, Some(&request.operation_id))?;
        checkpoint.state_digest = state_digest(&checkpoint);
        self.persist_publication_checkpoint(&checkpoint)?;
        if checkpoint.phase == ArtifactPublicationPhaseV1::Prepared {
            checkpoint.registry_receipt =
                Some(self.persist_v2_revocation_registry(&staged, signed.binding)?);
            checkpoint.phase = ArtifactPublicationPhaseV1::RegistryDurable;
            checkpoint.state_digest = state_digest(&checkpoint);
            self.persist_publication_checkpoint(&checkpoint)?;
        }
        if checkpoint.phase == ArtifactPublicationPhaseV1::RegistryDurable {
            let (witness, _) = self.persist_revocation_head(
                request.expected_registry_predecessor_head,
                signed,
                request.now,
            )?;
            checkpoint.witness_receipt = Some(witness);
            checkpoint.phase = ArtifactPublicationPhaseV1::WitnessDurable;
            checkpoint.state_digest = state_digest(&checkpoint);
            self.persist_publication_checkpoint(&checkpoint)?;
        }
        if checkpoint.phase != ArtifactPublicationPhaseV1::WitnessDurable {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        self.require_current_writer(request.now)?;
        let current = self
            .discover_current_head(request.now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
        if current.signed != *signed {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        validate_durable_binding(&self.store_reader(), &checkpoint)?;
        checkpoint.phase = ArtifactPublicationPhaseV1::Acknowledged;
        checkpoint.acknowledged_at = Some(request.now);
        checkpoint.state_digest = state_digest(&checkpoint);
        self.persist_publication_checkpoint(&checkpoint)?;
        Ok((checkpoint, staged))
    }
}

pub(super) fn validate_transition(
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    previous: Option<&ArtifactOwnerPublicationCheckpointV1>,
) -> Result<(), ArtifactOwnerHostError> {
    if let Some(previous) = previous
        && previous.revocation != checkpoint.revocation
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    if checkpoint.revocation.is_none() {
        return Ok(());
    }
    validate_checkpoint(checkpoint)?;
    if let Some(previous) = previous
        && (previous.original_writer_lease_digest != checkpoint.original_writer_lease_digest
            || previous.withdrawal_head_digest != checkpoint.withdrawal_head_digest
            || previous.registry_receipt.is_some()
                && previous.registry_receipt != checkpoint.registry_receipt
            || previous.witness_receipt.is_some()
                && previous.witness_receipt != checkpoint.witness_receipt)
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(())
}

/// A denial has no admission sidecar. Recheck its exact irreversible registry
/// event and, once present, its independently signed head and physical witness.
pub(super) fn validate_durable_binding(
    reader: &ArtifactOwnerStoreReader<'_>,
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<(), ArtifactOwnerHostError> {
    validate_checkpoint(checkpoint)?;
    let binding = checkpoint
        .revocation
        .as_ref()
        .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
    if checkpoint.withdrawal_scope_digest != reader.verifier.trust.withdrawal_scope_digest {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let Some(receipt) = checkpoint.registry_receipt else {
        return Ok(());
    };
    let path = reader.registry_snapshot_path(receipt);
    let file = open_owner_file(&path)?;
    let registry = read_registry_snapshot(file.try_clone()?, receipt)?;
    verify_owner_file(&file, &path)?;
    let last = registry
        .records()
        .last()
        .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
    if last.event != ArtifactEvent::Revoke(binding.change.clone())
        || last.predecessor_chain_digest != checkpoint.expected_registry_predecessor_head
        || last.chain_digest != receipt.head_digest
        || registry
            .manifest(&binding.change.artifact_id)
            .is_none_or(|manifest| manifest.producer_id == binding.change.evaluator_id)
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let Some(witness) = checkpoint.witness_receipt else {
        return Ok(());
    };
    let mut matched = None;
    for (index, entry) in fs::read_dir(reader.root.join("heads"))?.enumerate() {
        if index >= MAX_HEAD_RECORDS {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        let path = entry?.path();
        if path.extension().and_then(|value| value.to_str()) != Some("head") {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let signed = decode_signed_head(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
        if path != reader.signed_head_record_path(&signed) {
            return Err(ArtifactOwnerHostError::CurrentHeadContext);
        }
        let digest =
            Digest32::of_bytes(&[signed.signing_bytes(), signed.signature.to_vec()].concat());
        if digest != binding.signed_head_digest {
            continue;
        }
        if matched.is_some()
            || signed.binding != receipt.binding
            || signed.witness.head_digest != receipt.head_digest
            || signed.witness.predecessor_head_digest
                != checkpoint.expected_registry_predecessor_head
            || signed.witness.signer_id != binding.change.evaluator_id
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let requirement = RegistryHeadRequirementV1 {
            registry_id: reader.verifier.trust.registry_id.clone(),
            minimum_generation: signed.witness.generation,
            expected_predecessor_head_digest: checkpoint.expected_registry_predecessor_head,
            minimum_authority_epoch: reader.verifier.trust.minimum_authority_epoch,
            now: checkpoint
                .acknowledged_at
                .unwrap_or(signed.witness.issued_at),
        };
        let verified = reader.verifier.verify_signed_head(
            &signed,
            &requirement,
            /*require_current_signer*/ false,
        )?;
        if witness.binding != signed.binding || witness.witness_digest != verified.witness_digest {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let path = reader.root.join(LearningArtifactOwnerHost::witness_path(
            signed.witness.generation,
            witness.witness_digest,
        ));
        let file = open_owner_file(&path)?;
        if read_registry_head_witness(file.try_clone()?, witness, &requirement)? != signed.witness {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        verify_owner_file(&file, &path)?;
        matched = Some(signed);
    }
    if matched.is_none() {
        return Err(ArtifactOwnerHostError::CheckpointMissing);
    }
    Ok(())
}

impl LearningArtifactOwnerHost {
    fn persist_v2_revocation_registry(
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
            expected.head_digest, expected.file_digest,
        ));
        let receipt =
            match write_registry_snapshot_beneath(&self.root, &relative, registry, binding) {
                Ok(receipt) => receipt,
                Err(crate::ArtifactStorageError::AlreadyExists) => {
                    let path = self.root.join(&relative);
                    let file = open_owner_file(&path)?;
                    let reopened = read_registry_snapshot(file.try_clone()?, expected)?;
                    verify_owner_file(&file, &path)?;
                    if reopened.snapshot() != registry.snapshot() {
                        return Err(ArtifactOwnerHostError::CheckpointMismatch);
                    }
                    sync_recovered_owner_file(&file, &path)?;
                    expected
                }
                Err(error) => return Err(error.into()),
            };
        sync_owner_directory(&self.root.join("registries"))?;
        Ok(receipt)
    }

    fn revocation_head_requirement(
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

    fn persist_revocation_head(
        &self,
        expected_predecessor: Digest32,
        signed: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<(RegistryHeadWitnessReceipt, RegistryHeadRequirementV1), ArtifactOwnerHostError>
    {
        self.require_current_writer(now)?;
        let requirement = self.revocation_head_requirement(expected_predecessor, signed, now)?;
        let verified = self.verifier.verify_signed_head(
            signed,
            &requirement,
            /*require_current_signer*/ true,
        )?;
        let encoded = encode_head_witness(&signed.witness, signed.binding)?;
        let expected = RegistryHeadWitnessReceipt {
            binding: signed.binding,
            witness_digest: verified.witness_digest,
            file_digest: Digest32::of_bytes(&encoded),
            encoded_bytes: encoded.len(),
        };
        let relative = Self::witness_path(signed.witness.generation, verified.witness_digest);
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
                let file = open_owner_file(&path)?;
                let reopened =
                    read_registry_head_witness(file.try_clone()?, expected, &requirement)?;
                verify_owner_file(&file, &path)?;
                if reopened != signed.witness {
                    return Err(ArtifactOwnerHostError::CurrentHeadConflict);
                }
                sync_recovered_owner_file(&file, &path)?;
                expected
            }
            Err(error) => return Err(error.into()),
        };
        if receipt != expected {
            return Err(ArtifactPublicationError::WitnessReceiptMismatch.into());
        }
        sync_owner_directory(&self.root.join("witnesses"))?;
        self.persist_signed_head_record(signed)?;
        let current = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
        if current.signed != *signed {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        Ok((receipt, requirement))
    }
}
