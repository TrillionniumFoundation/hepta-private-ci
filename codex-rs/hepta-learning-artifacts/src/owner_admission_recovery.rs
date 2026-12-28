//! Complete historical admissions and checkpoint chains for explicit provenance.
//! Historical recovery grants no current publication or final-use authority.
use super::*;
use std::collections::BTreeSet;

// Preserve the original complete-inventory limit: five phases and one extra
// record per operation. Current terminal dispositions remain separately checked.
const MAX_OWNER_RECORDS: usize = MAX_HEAD_RECORDS * 6;

pub(super) fn validate_checkpoint(
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    admission: WithdrawalBoundArtifactAdmissionV3,
    previous: Option<&ArtifactOwnerPublicationCheckpointV1>,
) -> Result<(), ArtifactOwnerHostError> {
    // Read the complete admission independently of the checkpoint. Replaying
    // only phase names and receipt fields would let a corrupt terminal state
    // become a trusted retry receipt without checking its commitment.
    if checkpoint.original_writer_lease_digest.is_zero()
        || checkpoint.registry_receipt.is_some_and(|receipt| {
            receipt.binding.is_zero()
                || receipt.head_digest.is_zero()
                || receipt.file_digest.is_zero()
                || receipt.records == 0
                || receipt.records > crate::limits::MAX_DURABLE_ARTIFACT_RECORDS
                || receipt.encoded_bytes == 0
        })
        || checkpoint.witness_receipt.is_some_and(|receipt| {
            receipt.binding.is_zero()
                || receipt.witness_digest.is_zero()
                || receipt.file_digest.is_zero()
                || receipt.encoded_bytes == 0
                || checkpoint
                    .registry_receipt
                    .is_none_or(|registry| receipt.binding != registry.binding)
        })
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    if let Some(previous) = previous
        && (previous.registry_receipt.is_some()
            && previous.registry_receipt != checkpoint.registry_receipt
            || previous.witness_receipt.is_some()
                && previous.witness_receipt != checkpoint.witness_receipt)
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    if let Some(acknowledged_at) = checkpoint.acknowledged_at {
        crate::verify_artifact_admission_v3(
            &admission,
            admission.withdrawal_head_digest,
            acknowledged_at,
        )
        .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?;
    }
    let snapshot = ArtifactPublicationTransactionSnapshotV1 {
        intent: crate::ArtifactPublicationIntentV1 {
            operation_id: checkpoint.operation_id.clone(),
            admission,
            expected_registry_predecessor_head: checkpoint.expected_registry_predecessor_head,
            intent_digest: checkpoint.intent_digest,
        },
        phase: checkpoint.phase,
        registry_receipt: checkpoint.registry_receipt,
        witness_receipt: checkpoint.witness_receipt,
        acknowledged_at: checkpoint.acknowledged_at,
        state_digest: checkpoint.state_digest,
    };
    // Historical validation may recognize either exact intent domain. This
    // discards the reconstruction; public legacy resume remains legacy-only.
    ArtifactPublicationTransactionV1::from_snapshot(snapshot.clone())
        .or_else(|_| ArtifactPublicationTransactionV1::from_original_registry_snapshot(snapshot))
        .map_err(|_| ArtifactOwnerHostError::CheckpointMismatch)?;
    Ok(())
}

pub(super) fn recover_checkpoint_chain(
    owner: &LearningArtifactOwnerHost,
    operation_id: &StableId,
) -> Result<Option<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    let mut latest: Option<ArtifactOwnerPublicationCheckpointV1> = None;
    let mut missing_seen = false;
    let mut invariant: Option<(Digest32, Digest32, Digest32, Digest32)> = None;
    for phase in ordered_phases() {
        let path = owner.checkpoint_path(operation_id, phase);
        let bytes = match read_small_record(&path, MAX_SMALL_RECORD_BYTES) {
            Ok(bytes) => bytes,
            Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => {
                if phase == ArtifactPublicationPhaseV1::PayloadDurable
                    && latest
                        .as_ref()
                        .is_some_and(|prior| prior.revocation.is_some())
                {
                    continue;
                }
                missing_seen = true;
                continue;
            }
            Err(error) => return Err(error),
        };
        if missing_seen {
            return Err(ArtifactOwnerHostError::CheckpointGap);
        }
        let checkpoint = decode_checkpoint(&bytes)?;
        if checkpoint.operation_id != *operation_id
            || checkpoint.phase != phase
            || checkpoint.withdrawal_scope_digest != owner.verifier.trust.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let key = (
            checkpoint.intent_digest,
            checkpoint.admission_digest,
            checkpoint.withdrawal_scope_digest,
            checkpoint.expected_registry_predecessor_head,
        );
        if invariant.is_some_and(|value| value != key) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        invariant = Some(key);
        revocation::validate_transition(&checkpoint, latest.as_ref())?;
        if checkpoint.revocation.is_none() {
            let admission = owner
                .store_reader()
                .validate_checkpoint_admission(&checkpoint)?;
            validate_checkpoint(&checkpoint, admission, latest.as_ref())?;
        }
        latest = Some(checkpoint);
    }
    if let Some(checkpoint) = latest.as_ref()
        && checkpoint.revocation.is_some()
    {
        revocation::validate_durable_binding(&owner.store_reader(), checkpoint)?;
    }
    Ok(latest)
}

pub(super) fn all_checkpoints(
    owner: &LearningArtifactOwnerHost,
) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    let mut checkpoints = Vec::new();
    for (index, entry) in fs::read_dir(owner.root.join("transactions"))?.enumerate() {
        if index >= MAX_OWNER_RECORDS {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        let path = entry?.path();
        let metadata = fs::symlink_metadata(&path)?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        if path.extension().and_then(|value| value.to_str()) != Some("checkpoint") {
            continue;
        }
        let checkpoint = decode_checkpoint(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
        if path != owner.checkpoint_path(&checkpoint.operation_id, checkpoint.phase)
            || checkpoint.withdrawal_scope_digest != owner.verifier.trust.withdrawal_scope_digest
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        checkpoints.push(checkpoint);
    }
    // Complete startup and historical head recovery authenticate every chain.
    // Registry associations are checked separately for the requested snapshot;
    // replaying every historical snapshot here would be quadratic.
    let mut operations = BTreeSet::new();
    for checkpoint in &checkpoints {
        operations.insert(&checkpoint.operation_id);
    }
    for operation in operations {
        recover_checkpoint_chain(owner, operation)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
    }
    Ok(checkpoints)
}

pub(super) fn recovery_required_operations(
    owner: &LearningArtifactOwnerHost,
) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
    let mut latest = BTreeMap::<StableId, ArtifactOwnerPublicationCheckpointV1>::new();
    for checkpoint in all_checkpoints(owner)? {
        let previous = latest.entry(checkpoint.operation_id.clone());
        match previous {
            std::collections::btree_map::Entry::Vacant(entry) => {
                entry.insert(checkpoint);
            }
            std::collections::btree_map::Entry::Occupied(mut entry) => {
                if phase_code(checkpoint.phase) > phase_code(entry.get().phase) {
                    entry.insert(checkpoint);
                }
            }
        }
    }
    Ok(latest
        .into_values()
        .filter(|checkpoint| checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged)
        .collect())
}

/// Authenticate the exact historical operation against its retained registry.
/// This checks storage facts only; current writer, trust and final-use gates
/// remain at the existing mutation or use boundary.
pub(super) fn validate_recovered_registry(
    reader: &ArtifactOwnerStoreReader<'_>,
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<(), ArtifactOwnerHostError> {
    if checkpoint.revocation.is_some() {
        return revocation::validate_durable_binding(reader, checkpoint);
    }
    let Some(receipt) = checkpoint.registry_receipt else {
        return Ok(());
    };
    let path = reader.registry_snapshot_path(receipt);
    let file = open_owner_file(&path)?;
    let registry = read_registry_snapshot(file.try_clone()?, receipt)?;
    verify_owner_file(&file, &path)?;
    let intent = crate::ArtifactPublicationIntentV1 {
        operation_id: checkpoint.operation_id.clone(),
        admission: reader.validate_checkpoint_admission(checkpoint)?,
        expected_registry_predecessor_head: checkpoint.expected_registry_predecessor_head,
        intent_digest: checkpoint.intent_digest,
    };
    let registration =
        crate::publication_registry_suffix::validate_registry_suffix(&intent, &registry)?;
    let record = &registry.records()[registration];
    let ArtifactEvent::Register { event_id, .. } = &record.event else {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    };
    // The current suffix validator binds every projected field and handles the
    // current multi-parent projection. This original ID binds the actual intent.
    if event_id.as_str() != format!("artifact-publication:{}", intent.intent_digest) {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(())
}
