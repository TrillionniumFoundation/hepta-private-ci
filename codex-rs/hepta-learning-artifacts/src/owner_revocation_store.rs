//! Shared proof and durable effects for the revoke-only owner path.

use super::*;

pub(super) enum HeadTime {
    Current(u64),
    Historical,
}

fn requirement(
    parent: &SignedCurrentArtifactHeadV1,
    now: u64,
) -> Result<RegistryHeadRequirementV1, ArtifactOwnerHostError> {
    Ok(RegistryHeadRequirementV1 {
        registry_id: parent.witness.registry_id.clone(),
        minimum_generation: parent
            .witness
            .generation
            .next()
            .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
        expected_predecessor_head_digest: parent.witness.head_digest,
        minimum_authority_epoch: parent.witness.authority_epoch,
        now,
    })
}

pub(super) fn snapshot_receipt(
    registry: &ArtifactRegistry,
    binding: Digest32,
) -> Result<RegistrySnapshotReceipt, ArtifactOwnerHostError> {
    let bytes = encode_snapshot(registry, binding)?;
    Ok(RegistrySnapshotReceipt {
        binding,
        head_digest: registry.snapshot().head_digest,
        file_digest: Digest32::of_bytes(&bytes),
        records: registry.records().len(),
        encoded_bytes: bytes.len(),
    })
}

fn snapshot_path(receipt: RegistrySnapshotReceipt) -> PathBuf {
    PathBuf::from("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ))
}

fn witness_path(
    head: &SignedCurrentArtifactHeadV1,
    receipt: RegistryHeadWitnessReceipt,
) -> PathBuf {
    PathBuf::from("witnesses").join(format!(
        "{}-{}.witness",
        head.witness.generation.get(),
        receipt.witness_digest
    ))
}

/// The evaluator field names the existing CURRENT signer, not an invented role.
pub(super) fn preview(
    verifier: &ArtifactOwnerVerifierV1,
    predecessor: &SignedCurrentArtifactHeadV1,
    mut registry: ArtifactRegistry,
    request: &ArtifactOwnerRevocationRequestV1,
    time: HeadTime,
) -> Result<
    (
        ArtifactRegistry,
        RegistrySnapshotReceipt,
        RegistryHeadWitnessReceipt,
    ),
    ArtifactOwnerHostError,
> {
    let signed = &request.signed_current_head;
    let (now, current) = match time {
        HeadTime::Current(now) => (now, true),
        HeadTime::Historical => (signed.witness.issued_at, false),
    };
    let required = requirement(predecessor, now)?;
    let verified = verifier.verify_signed_head(signed, &required, current)?;
    if request.change.evaluator_id != verified.signed.witness.signer_id
        || signed.witness.generation != required.minimum_generation
        || signed.binding != predecessor.binding
        || signed.withdrawal_scope_digest != predecessor.withdrawal_scope_digest
        || signed.witness.registry_id != predecessor.witness.registry_id
        || registry.records().last().map(|record| record.chain_digest)
            != Some(predecessor.witness.head_digest)
    {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    let before = registry.records().len();
    let appended = registry.append(ArtifactEvent::Revoke(request.change.clone()))?;
    if appended.disposition != RegistryAppendDisposition::Appended
        || registry.records().len()
            != before
                .checked_add(1)
                .ok_or(ArtifactOwnerHostError::Capacity)?
    {
        return Err(ArtifactOwnerHostError::IdentityConflict);
    }
    let receipt = snapshot_receipt(&registry, signed.binding)?;
    if receipt.head_digest != signed.witness.head_digest {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    let bytes = encode_head_witness(&signed.witness, signed.binding)?;
    let witness = RegistryHeadWitnessReceipt {
        binding: signed.binding,
        witness_digest: verified.witness_digest,
        file_digest: Digest32::of_bytes(&bytes),
        encoded_bytes: bytes.len(),
    };
    Ok((registry, receipt, witness))
}

pub(super) fn require_head_file(
    root: &Path,
    verifier: &ArtifactOwnerVerifierV1,
    head: &SignedCurrentArtifactHeadV1,
) -> Result<(), ArtifactOwnerHostError> {
    let store = ArtifactOwnerStoreReader {
        root,
        verifier,
        required_current_head: None,
    };
    if read_small_record(&store.signed_head_record_path(head), MAX_SMALL_RECORD_BYTES)?
        != encode_signed_head(head)
    {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    Ok(())
}

/// Reconstruct exactly one Revoke from the actual, signed predecessor snapshot.
/// Historical proof is only for a read; callers authorizing effects use Current.
pub(super) fn prove(
    root: &Path,
    verifier: &ArtifactOwnerVerifierV1,
    checkpoint: &Checkpoint,
    time: HeadTime,
) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
    let old = &checkpoint.predecessor;
    let required = RegistryHeadRequirementV1 {
        registry_id: verifier.trust.registry_id.clone(),
        minimum_generation: verifier.trust.minimum_registry_generation,
        expected_predecessor_head_digest: old.witness.predecessor_head_digest,
        minimum_authority_epoch: verifier.trust.minimum_authority_epoch,
        now: old.witness.issued_at,
    };
    verifier.verify_signed_head(old, &required, /*require_current_signer*/ false)?;
    require_head_file(root, verifier, old)?;
    if checkpoint.previous_receipt.binding != old.binding
        || checkpoint.previous_receipt.head_digest != old.witness.head_digest
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let registry = read_registry_snapshot(
        File::open(root.join(snapshot_path(checkpoint.previous_receipt)))?,
        checkpoint.previous_receipt,
    )?;
    let (staged, receipt, witness) = preview(verifier, old, registry, &checkpoint.request, time)?;
    if receipt != checkpoint.registry_receipt || witness != checkpoint.witness_receipt {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    Ok(staged)
}

pub(super) fn ensure_snapshot(
    root: &Path,
    registry: &ArtifactRegistry,
    expected: RegistrySnapshotReceipt,
) -> Result<(), ArtifactOwnerHostError> {
    let relative = snapshot_path(expected);
    match write_registry_snapshot_beneath(root, &relative, registry, expected.binding) {
        Ok(actual) if actual == expected => {}
        Ok(_) => return Err(ArtifactOwnerHostError::CheckpointMismatch),
        Err(crate::ArtifactStorageError::AlreadyExists) => {
            let file = File::open(root.join(relative))?;
            let reopened = read_registry_snapshot(file.try_clone()?, expected)?;
            if reopened.records() != registry.records() {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            sync_recovered_owner_file(&file)?;
        }
        Err(error) => return Err(error.into()),
    }
    sync_owner_directory(&root.join("registries"))
}

/// These are the same immutable witness/head effects as registration publication.
pub(super) fn ensure_head_files(
    owner: &LearningArtifactOwnerHost,
    checkpoint: &Checkpoint,
    now: u64,
) -> Result<(), ArtifactOwnerHostError> {
    owner.verifier.verify_writer_lease(&owner.lease, now)?;
    let signed = &checkpoint.request.signed_current_head;
    let required = requirement(&checkpoint.predecessor, now)?;
    owner
        .verifier
        .verify_signed_head(signed, &required, /*require_current_signer*/ true)?;
    let current = owner
        .discover_current_head(now)?
        .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
    if current.signed != checkpoint.predecessor && current.signed != *signed {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    let relative = witness_path(signed, checkpoint.witness_receipt);
    match write_registry_head_witness_beneath(
        &owner.root,
        &relative,
        &signed.witness,
        &required,
        signed.binding,
    ) {
        Ok(actual) if actual == checkpoint.witness_receipt => {}
        Ok(_) => return Err(ArtifactOwnerHostError::CheckpointMismatch),
        Err(crate::ArtifactStorageError::AlreadyExists) => {
            let file = File::open(owner.root.join(&relative))?;
            let witness = read_registry_head_witness(
                file.try_clone()?,
                checkpoint.witness_receipt,
                &required,
            )?;
            if witness != signed.witness {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            sync_recovered_owner_file(&file)?;
        }
        Err(error) => return Err(error.into()),
    }
    sync_owner_directory(&owner.root.join("witnesses"))?;
    owner.persist_signed_head_record(signed)?;
    if owner
        .discover_current_head(now)?
        .is_none_or(|value| value.signed != *signed)
    {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    Ok(())
}

/// The new receipt is eligible for lookup only with a real signed head and
/// witness. The normal snapshot reader still validates the resulting file.
pub(in crate::owner_host) fn receipt_for_head(
    root: &Path,
    verifier: &ArtifactOwnerVerifierV1,
    head: Digest32,
) -> Result<Option<(RegistrySnapshotReceipt, SignedCurrentArtifactHeadV1)>, ArtifactOwnerHostError>
{
    let mut matched = None;
    for checkpoint in codec::scan(root)? {
        if checkpoint.request.signed_current_head.witness.head_digest != head
            || checkpoint.phase < Phase::RegistryDurable
        {
            continue;
        }
        prove(root, verifier, &checkpoint, HeadTime::Historical)?;
        let signed = &checkpoint.request.signed_current_head;
        require_head_file(root, verifier, signed)?;
        let required = requirement(&checkpoint.predecessor, signed.witness.issued_at)?;
        let witness = read_registry_head_witness(
            File::open(root.join(witness_path(signed, checkpoint.witness_receipt)))?,
            checkpoint.witness_receipt,
            &required,
        )?;
        if witness != signed.witness || matched.is_some() {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        matched = Some((checkpoint.registry_receipt, signed.clone()));
    }
    Ok(matched)
}
