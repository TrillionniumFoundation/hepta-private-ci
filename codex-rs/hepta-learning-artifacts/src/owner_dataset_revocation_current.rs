//! Verify dataset revocation against original records and the actual CURRENT.

use super::dataset_revocation_records::Checkpoint;
use super::dataset_revocation_records::Phase;
use super::revocation_current::CurrentRevocationProof;
use super::*;
use crate::PreparedDatasetRevocation;

pub(super) fn validate_chain(
    store: &ArtifactOwnerStoreReader<'_>,
    proof: &CurrentRevocationProof,
    checkpoint: &Checkpoint,
    now: u64,
) -> Result<PreparedDatasetRevocation, ArtifactOwnerHostError> {
    let head = &checkpoint.head;
    let at = checkpoint.acknowledged_at.unwrap_or(now);
    if checkpoint.request.evaluator_id != head.witness.signer_id {
        return Err(ArtifactOwnerHostError::WriterLeaseContext);
    }
    let requirement = super::revocation_current::exact_requirement(store, proof, head, at)?;
    let verified = store.verifier.verify_signed_head(
        head,
        &requirement,
        /*require_current_signer*/ true,
    )?;
    let parent = super::revocation_current::read_registry(
        store,
        &proof.receipts,
        head.witness.predecessor_head_digest,
    )?;
    let prepared = super::manifest_provenance::prepare_from_registry(
        store.root,
        &parent,
        head.witness.predecessor_head_digest,
        &checkpoint.request,
    )?;
    if prepared.summary().appended == 0 {
        return Err(ArtifactOwnerHostError::DatasetRevocationNoChange);
    }
    if prepared.summary().after_head != head.witness.head_digest {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    let withdrawals = super::withdrawal_frontier::read_original(store.root, head.binding)?;
    if withdrawals.scope_digest() != Some(head.withdrawal_scope_digest)
        || !withdrawals.snapshot().records().iter().any(|record| {
            record.notice.dataset_digest == checkpoint.request.dataset_digest
                && record.event_digest == checkpoint.request.source_revocation_digest
                && record.notice.issued_at <= at
        })
    {
        return Err(ArtifactOwnerHostError::DatasetRevocationNoticeMismatch);
    }
    let encoded = encode_snapshot(prepared.registry(), head.binding)?;
    let registry_receipt = RegistrySnapshotReceipt {
        binding: head.binding,
        head_digest: prepared.summary().after_head,
        file_digest: Digest32::of_bytes(&encoded),
        records: prepared.registry().records().len(),
        encoded_bytes: encoded.len(),
    };
    let encoded = encode_head_witness(&head.witness, head.binding)?;
    let witness_receipt = RegistryHeadWitnessReceipt {
        binding: head.binding,
        witness_digest: verified.witness_digest,
        file_digest: Digest32::of_bytes(&encoded),
        encoded_bytes: encoded.len(),
    };
    if checkpoint
        .registry_receipt
        .is_some_and(|receipt| receipt != registry_receipt)
        || checkpoint
            .witness_receipt
            .is_some_and(|receipt| receipt != witness_receipt)
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let path = store.registry_snapshot_path(registry_receipt);
    match fs::symlink_metadata(&path) {
        Ok(_) => {
            let actual = read_registry_snapshot(open_owner_file(&path)?, registry_receipt)?;
            if actual.records() != prepared.registry().records() {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
        }
        Err(error)
            if error.kind() == std::io::ErrorKind::NotFound
                && checkpoint.phase == Phase::Prepared => {}
        Err(error) => return Err(error.into()),
    }
    let path = store.root.join(LearningArtifactOwnerHost::witness_path(
        head.witness.generation,
        witness_receipt.witness_digest,
    ));
    match fs::symlink_metadata(&path) {
        Ok(_) => {
            let actual =
                read_registry_head_witness(open_owner_file(&path)?, witness_receipt, &requirement)?;
            if actual != head.witness {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
        }
        Err(error)
            if error.kind() == std::io::ErrorKind::NotFound
                && checkpoint.phase < Phase::WitnessDurable => {}
        Err(error) => return Err(error.into()),
    }
    if checkpoint.phase >= Phase::WitnessDurable
        && read_small_record(&store.signed_head_record_path(head), MAX_SMALL_RECORD_BYTES)?
            != encode_signed_head(head)
    {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    if checkpoint.phase == Phase::Acknowledged {
        if proof.heads.get(&head.witness.head_digest) != Some(head)
            || !proof
                .registry
                .records()
                .starts_with(prepared.registry().records())
        {
            return Err(ArtifactOwnerHostError::CurrentHeadRollback);
        }
    } else if proof.current.signed.witness.head_digest != head.witness.predecessor_head_digest
        && proof.current.signed != *head
    {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    Ok(prepared)
}

fn record_explanation(
    explained: &mut BTreeMap<StableId, crate::StateChange>,
    change: &crate::StateChange,
) -> Result<(), ArtifactOwnerHostError> {
    if explained
        .insert(change.event_id.clone(), change.clone())
        .is_some()
    {
        return Err(ArtifactOwnerHostError::IdentityConflict);
    }
    Ok(())
}

/// Every actual Revoke retains an exact explanation even after later ordinary
/// publications advance CURRENT. Missing history cannot become an empty proof.
pub(super) fn validate_coverage(
    store: &ArtifactOwnerStoreReader<'_>,
    proof: &CurrentRevocationProof,
    now: u64,
) -> Result<(), ArtifactOwnerHostError> {
    let mut explained = BTreeMap::new();
    for chain in proof.chains.values() {
        if let Some(binding) = chain.first().and_then(|first| first.revocation.as_ref()) {
            record_explanation(&mut explained, &binding.change)?;
        }
    }
    for checkpoint in &proof.dataset {
        let prepared = validate_chain(store, proof, checkpoint, now)?;
        let records = prepared.registry().records();
        let first = records
            .len()
            .checked_sub(prepared.summary().appended)
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        for record in &records[first..] {
            let ArtifactEvent::Revoke(change) = &record.event else {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            };
            record_explanation(&mut explained, change)?;
        }
    }
    for record in proof.registry.records() {
        if let ArtifactEvent::Revoke(change) = &record.event
            && explained.get(&change.event_id) != Some(change)
        {
            return Err(ArtifactOwnerHostError::CheckpointMissing);
        }
    }
    Ok(())
}
