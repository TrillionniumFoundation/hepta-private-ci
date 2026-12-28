//! Revalidate a closed historical publication against actual immutable files
//! and prefixes of the owner's current withdrawal registry. No frontier is set.

use super::*;
use crate::ArtifactManifest;
use crate::ArtifactPublicationIntentV1;

pub(super) enum ClosureQualification<'a> {
    Admissible,
    Withdrawn(&'a ArtifactCurrentClosureWithdrawalV1),
}

impl LearningArtifactOwnerHost {
    pub(super) fn validate_current_closure(
        &self,
        record: &ArtifactCurrentClosureV1,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        self.validate_current_closure_evidence(
            record,
            withdrawals,
            storage_binding,
            now,
            ClosureQualification::Admissible,
        )
    }

    pub(super) fn validate_current_closure_evidence(
        &self,
        record: &ArtifactCurrentClosureV1,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
        qualification: ClosureQualification<'_>,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        let checkpoint = &record.checkpoint;
        if checkpoint.revocation.is_some()
            || record.storage_binding != storage_binding
            || storage_binding.is_zero()
            || record.owner_trust_digest.is_zero()
            || record.closing_writer_lease_digest.is_zero()
            || record.closed_at > now
            || record.closed_at < record.admission.admitted_at
            || record.closure_withdrawal_sequence <= record.original_withdrawal_sequence
            || checkpoint.withdrawal_scope_digest != self.verifier.trust.withdrawal_scope_digest
            || record.admission.withdrawal_scope_digest != checkpoint.withdrawal_scope_digest
            || record.admission.withdrawal_head_digest != checkpoint.withdrawal_head_digest
            || record.admission.admission_digest != checkpoint.admission_digest
            || record.signed_current_head.binding != storage_binding
            || record.signed_current_head.witness.predecessor_head_digest
                != checkpoint.expected_registry_predecessor_head
            || record.authority.grants_any()
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        let original_cut = historical_cut(
            withdrawals,
            record.original_withdrawal_sequence,
            checkpoint.withdrawal_scope_digest,
            checkpoint.withdrawal_head_digest,
        )?;
        crate::validate_artifact_publication_v3(
            &record.admission,
            &original_cut,
            record.admission.admitted_at,
        )
        .map_err(ArtifactPublicationError::from)?;
        let closing_cut = historical_cut(
            withdrawals,
            record.closure_withdrawal_sequence,
            checkpoint.withdrawal_scope_digest,
            record.closure_withdrawal_head,
        )?;
        match qualification {
            ClosureQualification::Admissible => {
                let admitted = closing_cut
                    .admit_manifest(
                        record.admission.validated_manifest.manifest.clone(),
                        record.closed_at,
                    )
                    .map_err(crate::ArtifactAdmissionError::from)
                    .map_err(ArtifactPublicationError::from)?;
                if admitted != record.admission.validated_manifest {
                    return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
                }
            }
            ClosureQualification::Withdrawn(expected) => {
                let actual = first_closure_withdrawal(record, &closing_cut)?;
                if &actual != expected {
                    return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
                }
            }
        }

        // Discovery consumes every signed record into the one authenticated
        // chain. An exact retained head is therefore a member of that chain,
        // including after a legitimate successor becomes CURRENT.
        let current = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentHeadRollback)?;
        let path = self
            .store_reader()
            .signed_head_record_path(&record.signed_current_head);
        if read_small_record(&path, MAX_SMALL_RECORD_BYTES)?
            != encode_signed_head(&record.signed_current_head)
            || current.signed.witness.generation < record.signed_current_head.witness.generation
        {
            return Err(ArtifactOwnerHostError::CurrentHeadRollback);
        }
        let requirement = RegistryHeadRequirementV1 {
            registry_id: self.verifier.trust.registry_id.clone(),
            minimum_generation: self.verifier.trust.minimum_registry_generation,
            expected_predecessor_head_digest: checkpoint.expected_registry_predecessor_head,
            minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
            now: record.closed_at,
        };
        let verified = self.verifier.verify_signed_head(
            &record.signed_current_head,
            &requirement,
            /*require_current_signer*/ false,
        )?;
        let encoded_witness =
            encode_head_witness(&record.signed_current_head.witness, storage_binding)?;
        let expected_witness = RegistryHeadWitnessReceipt {
            binding: storage_binding,
            witness_digest: verified.witness_digest,
            file_digest: Digest32::of_bytes(&encoded_witness),
            encoded_bytes: encoded_witness.len(),
        };
        if record.witness_receipt != expected_witness {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        let witness_path = self.root.join("witnesses").join(format!(
            "{}-{}.witness",
            record.signed_current_head.witness.generation.get(),
            verified.witness_digest,
        ));
        let (_, actual_witness) = open_small_record(&witness_path, MAX_SMALL_RECORD_BYTES)?;
        if actual_witness != encoded_witness {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        let receipt = checkpoint
            .registry_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        if receipt.binding != storage_binding
            || receipt.head_digest != record.signed_current_head.witness.head_digest
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        let registry = self.recover_registry_by_head(receipt.head_digest)?;
        let v2 = &record.admission.validated_manifest.manifest;
        let expected_event = ArtifactEvent::Register {
            event_id: StableId::new(format!("artifact-publication:{}", checkpoint.intent_digest))
                .map_err(|_| ArtifactOwnerHostError::InternalInvariant)?,
            manifest: ArtifactManifest {
                artifact_id: v2.artifact_id.clone(),
                kind: v2.kind,
                generation: v2.generation,
                predecessor_id: if v2.predecessor_ids.len() == 1 {
                    v2.predecessor_ids.first().cloned()
                } else {
                    None
                },
                content_digest: v2.bytes_digest,
                objective_digest: v2.objective_class_digest,
                support_digest: record.admission.validated_manifest.manifest_digest,
                producer_id: v2.producer_id.clone(),
                compatibility_digest: v2.compatibility_digest,
                encoded_size_bytes: v2.encoded_size_bytes,
            },
        };
        if registry.records().len() != receipt.records
            || registry.records().last().is_none_or(|last| {
                last.event != expected_event
                    || last.predecessor_chain_digest
                        != checkpoint.expected_registry_predecessor_head
            })
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        self.validate_current_closure_checkpoints(record)?;
        // This first profile closes ordinary payloads only. A sharded manifest
        // still requires its original sidecar contract and is not reclassified.
        let payload = self.payload_for_ack(&record.admission)?;
        if crate::pft_parameter_shards::is_pft_parameter_shards_v1(&payload) {
            return Err(ArtifactOwnerHostError::ShardedPayloadRequired);
        }
        Ok(registry)
    }

    pub(super) fn validate_current_closure_checkpoints(
        &self,
        record: &ArtifactCurrentClosureV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let checkpoint = &record.checkpoint;
        if !matches!(
            checkpoint.phase,
            ArtifactPublicationPhaseV1::RegistryDurable
                | ArtifactPublicationPhaseV1::WitnessDurable
        ) || checkpoint.acknowledged_at.is_some()
            || checkpoint
                .witness_receipt
                .is_some_and(|receipt| receipt != record.witness_receipt)
            || self
                .recover_publication(&checkpoint.operation_id)?
                .is_none_or(|recovered| recovered.checkpoint != *checkpoint)
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        for phase in ordered_phases() {
            if phase_code(phase) > phase_code(checkpoint.phase) {
                break;
            }
            let bytes = read_small_record(
                &self.checkpoint_path(&checkpoint.operation_id, phase),
                MAX_SMALL_RECORD_BYTES,
            )?;
            let actual = decode_checkpoint(&bytes)?;
            let snapshot = ArtifactPublicationTransactionSnapshotV1 {
                intent: ArtifactPublicationIntentV1 {
                    operation_id: checkpoint.operation_id.clone(),
                    admission: record.admission.clone(),
                    expected_registry_predecessor_head: checkpoint
                        .expected_registry_predecessor_head,
                    intent_digest: checkpoint.intent_digest,
                },
                phase,
                registry_receipt: actual.registry_receipt,
                witness_receipt: actual.witness_receipt,
                acknowledged_at: None,
                state_digest: actual.state_digest,
            };
            let validated = ArtifactPublicationTransactionV1::from_snapshot(snapshot)?;
            if encode_checkpoint(&actual) != bytes
                || checkpoint_from_snapshot(
                    &validated.snapshot(),
                    actual.original_writer_lease_digest,
                ) != actual
                || actual.original_writer_lease_digest.is_zero()
                || actual
                    .registry_receipt
                    .is_some_and(|receipt| Some(receipt) != checkpoint.registry_receipt)
                || actual
                    .witness_receipt
                    .is_some_and(|receipt| receipt != record.witness_receipt)
            {
                return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
            }
        }
        Ok(())
    }
}

pub(super) fn first_closure_withdrawal(
    record: &ArtifactCurrentClosureV1,
    closing_cut: &DatasetWithdrawalRegistry,
) -> Result<ArtifactCurrentClosureWithdrawalV1, ArtifactOwnerHostError> {
    // Original admission at W0 is checked separately. At Wc use the exact
    // dataset predicate: manifest expiry alone is not withdrawal evidence.
    match closing_cut.check_dataset_eligibility(&record.admission.validated_manifest) {
        Err(crate::ArtifactClosureError::WithdrawnDataset) => {}
        Ok(()) => return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted),
        Err(error) => {
            return Err(
                ArtifactPublicationError::from(crate::ArtifactAdmissionError::from(error)).into(),
            );
        }
    }
    let snapshot = closing_cut.snapshot();
    let first = snapshot
        .records()
        .iter()
        .find(|entry| {
            record
                .admission
                .validated_manifest
                .manifest
                .source_dataset_digests
                .contains(&entry.notice.dataset_digest)
        })
        .ok_or(ArtifactOwnerHostError::CurrentClosureMismatch)?;
    if first.sequence.get() <= record.original_withdrawal_sequence
        || first.sequence.get() > record.closure_withdrawal_sequence
    {
        return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
    }
    Ok(ArtifactCurrentClosureWithdrawalV1 {
        dataset_digest: first.notice.dataset_digest,
        sequence: first.sequence.get(),
        event_digest: first.event_digest,
    })
}

fn historical_cut(
    withdrawals: &DatasetWithdrawalRegistry,
    sequence: u64,
    scope: Digest32,
    head: Digest32,
) -> Result<DatasetWithdrawalRegistry, ArtifactOwnerHostError> {
    let actual = withdrawals.snapshot();
    let count = usize::try_from(sequence)
        .map_err(|_| ArtifactOwnerHostError::CurrentClosureFrontierConflict)?;
    if actual.scope_digest() != Some(scope) || count > actual.records().len() {
        return Err(ArtifactOwnerHostError::CurrentClosureFrontierConflict);
    }
    let mut prefix = DatasetWithdrawalRegistry::new_scoped(
        actual
            .scope()
            .cloned()
            .ok_or(ArtifactOwnerHostError::CurrentClosureFrontierConflict)?,
    );
    for record in actual.records().iter().take(count) {
        let predecessor = prefix.head_digest();
        let receipt = prefix
            .append(record.notice.clone())
            .map_err(|_| ArtifactOwnerHostError::CurrentClosureFrontierConflict)?;
        if predecessor != record.predecessor_chain_digest
            || receipt.sequence != record.sequence
            || receipt.event_digest != record.event_digest
            || receipt.chain_digest != record.chain_digest
            || receipt.disposition != crate::WithdrawalAppendDispositionV1::Appended
        {
            return Err(ArtifactOwnerHostError::CurrentClosureFrontierConflict);
        }
    }
    if prefix.head_digest() != head {
        return Err(ArtifactOwnerHostError::CurrentClosureFrontierConflict);
    }
    Ok(prefix)
}
