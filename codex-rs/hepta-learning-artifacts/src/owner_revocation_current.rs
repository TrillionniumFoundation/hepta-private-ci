//! Strict current-authority revocation checks over the existing V2 journal.
//! The V2 journal retains its format; dataset records are checked separately.
//! These checks do not publish or repair either record family.
use super::*;

const MAX_CHECKPOINT_ENTRIES: usize = MAX_HEAD_RECORDS * 5;

pub(super) struct CurrentRevocationProof {
    pub(super) current: VerifiedCurrentArtifactHeadV1,
    pub(super) registry: ArtifactRegistry,
    pub(super) heads: BTreeMap<Digest32, SignedCurrentArtifactHeadV1>,
    pub(super) receipts: BTreeMap<Digest32, (RegistrySnapshotReceipt, StableId)>,
    pub(super) chains: BTreeMap<StableId, Vec<ArtifactOwnerPublicationCheckpointV1>>,
    pub(super) dataset: Vec<super::dataset_revocation_records::Checkpoint>,
}

struct DerivedRevocation {
    registry: ArtifactRegistry,
    registry_receipt: RegistrySnapshotReceipt,
    witness_receipt: RegistryHeadWitnessReceipt,
    requirement: RegistryHeadRequirementV1,
}

fn signed_digest(signed: &SignedCurrentArtifactHeadV1) -> Digest32 {
    Digest32::of_bytes(&[signed.signing_bytes(), signed.signature.to_vec()].concat())
}

fn intent_digest(
    checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    binding: &ArtifactRevocationBindingV2,
) -> Digest32 {
    let mut bytes = b"hepta.learning-artifacts.revocation-intent.v2".to_vec();
    push_id(&mut bytes, &checkpoint.operation_id);
    bytes.extend_from_slice(binding.encode_suffix().as_bytes());
    bytes.extend_from_slice(checkpoint.withdrawal_scope_digest.as_array());
    bytes.extend_from_slice(checkpoint.withdrawal_head_digest.as_array());
    bytes.extend_from_slice(checkpoint.expected_registry_predecessor_head.as_array());
    Digest32::of_bytes(&bytes)
}

fn checkpoint_chains(
    root: &Path,
) -> Result<BTreeMap<StableId, Vec<ArtifactOwnerPublicationCheckpointV1>>, ArtifactOwnerHostError> {
    let mut physical =
        BTreeMap::<StableId, BTreeMap<u8, ArtifactOwnerPublicationCheckpointV1>>::new();
    for (index, entry) in fs::read_dir(root.join("transactions"))?
        .take(MAX_CHECKPOINT_ENTRIES + 1)
        .enumerate()
    {
        if index >= MAX_CHECKPOINT_ENTRIES {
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
        if path != recovery_view::checkpoint_path(root, &checkpoint.operation_id, checkpoint.phase)
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let phases = physical.entry(checkpoint.operation_id.clone()).or_default();
        if phases
            .insert(phase_code(checkpoint.phase), checkpoint)
            .is_some()
        {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        if physical.len() > MAX_HEAD_RECORDS {
            return Err(ArtifactOwnerHostError::Capacity);
        }
    }
    let mut chains = BTreeMap::new();
    for (operation, physical) in physical {
        let chain = recovery_view::read_publication_checkpoints(root, &operation)?;
        if chain.len() != physical.len()
            || chain
                .iter()
                .any(|value| physical.get(&phase_code(value.phase)) != Some(value))
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        chains.insert(operation, chain);
    }
    Ok(chains)
}

fn canonical_heads(
    store: &ArtifactOwnerStoreReader<'_>,
) -> Result<BTreeMap<Digest32, SignedCurrentArtifactHeadV1>, ArtifactOwnerHostError> {
    let mut heads = BTreeMap::new();
    for (index, entry) in fs::read_dir(store.root.join("heads"))?
        .take(MAX_HEAD_RECORDS + 1)
        .enumerate()
    {
        if index >= MAX_HEAD_RECORDS {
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
        let signed = decode_signed_head(&read_small_record(&path, MAX_SMALL_RECORD_BYTES)?)?;
        if path != store.signed_head_record_path(&signed)
            || heads.insert(signed.witness.head_digest, signed).is_some()
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
    }
    Ok(heads)
}

pub(super) fn read_registry(
    store: &ArtifactOwnerStoreReader<'_>,
    receipts: &BTreeMap<Digest32, (RegistrySnapshotReceipt, StableId)>,
    head: Digest32,
) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
    let (receipt, _) = receipts
        .get(&head)
        .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
    Ok(read_registry_snapshot(
        open_owner_file(&store.registry_snapshot_path(*receipt))?,
        *receipt,
    )?)
}

pub(super) fn exact_requirement(
    store: &ArtifactOwnerStoreReader<'_>,
    proof: &CurrentRevocationProof,
    signed: &SignedCurrentArtifactHeadV1,
    now: u64,
) -> Result<RegistryHeadRequirementV1, ArtifactOwnerHostError> {
    let parent = proof
        .heads
        .get(&signed.witness.predecessor_head_digest)
        .ok_or(ArtifactOwnerHostError::RegistryPredecessorMismatch)?;
    let generation = parent
        .witness
        .generation
        .next()
        .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?;
    if signed.witness.generation != generation
        || signed.binding != parent.binding
        || signed.withdrawal_scope_digest != parent.withdrawal_scope_digest
    {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    Ok(RegistryHeadRequirementV1 {
        registry_id: store.verifier.trust.registry_id.clone(),
        minimum_generation: generation,
        expected_predecessor_head_digest: parent.witness.head_digest,
        minimum_authority_epoch: parent.witness.authority_epoch,
        now,
    })
}

fn derive(
    store: &ArtifactOwnerStoreReader<'_>,
    proof: &CurrentRevocationProof,
    change: &crate::StateChange,
    signed: &SignedCurrentArtifactHeadV1,
    now: u64,
) -> Result<DerivedRevocation, ArtifactOwnerHostError> {
    let requirement = exact_requirement(store, proof, signed, now)?;
    let verified = store.verifier.verify_signed_head(
        signed,
        &requirement,
        /*require_current_signer*/ true,
    )?;
    let mut registry = read_registry(
        store,
        &proof.receipts,
        signed.witness.predecessor_head_digest,
    )?;
    let manifest = registry
        .manifest(&change.artifact_id)
        .ok_or(ArtifactOwnerHostError::RegistryPredecessorMismatch)?;
    if change.reason_digest.is_zero()
        || change.evaluator_id != signed.witness.signer_id
        || change.evaluator_id == manifest.producer_id
    {
        return Err(ArtifactOwnerHostError::WriterLeaseContext);
    }
    let count = registry.records().len();
    registry.append(ArtifactEvent::Revoke(change.clone()))?;
    if registry.records().len()
        != count
            .checked_add(/*rhs*/ 1)
            .ok_or(ArtifactOwnerHostError::Capacity)?
        || registry.snapshot().head_digest != signed.witness.head_digest
    {
        return Err(ArtifactOwnerHostError::CurrentHeadContext);
    }
    let encoded = encode_snapshot(&registry, signed.binding)?;
    let registry_receipt = RegistrySnapshotReceipt {
        binding: signed.binding,
        head_digest: registry.snapshot().head_digest,
        file_digest: Digest32::of_bytes(&encoded),
        records: registry.records().len(),
        encoded_bytes: encoded.len(),
    };
    let encoded = encode_head_witness(&signed.witness, signed.binding)?;
    let witness_receipt = RegistryHeadWitnessReceipt {
        binding: signed.binding,
        witness_digest: verified.witness_digest,
        file_digest: Digest32::of_bytes(&encoded),
        encoded_bytes: encoded.len(),
    };
    Ok(DerivedRevocation {
        registry,
        registry_receipt,
        witness_receipt,
        requirement,
    })
}

fn check_effect_files(
    store: &ArtifactOwnerStoreReader<'_>,
    signed: &SignedCurrentArtifactHeadV1,
    derived: &DerivedRevocation,
    latest: &ArtifactOwnerPublicationCheckpointV1,
) -> Result<(), ArtifactOwnerHostError> {
    let path = store.registry_snapshot_path(derived.registry_receipt);
    match fs::symlink_metadata(&path) {
        Ok(_) => {
            let actual = read_registry_snapshot(open_owner_file(&path)?, derived.registry_receipt)?;
            if actual.records() != derived.registry.records() {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
        }
        Err(error)
            if error.kind() == std::io::ErrorKind::NotFound
                && latest.phase == ArtifactPublicationPhaseV1::Prepared => {}
        Err(error) => return Err(error.into()),
    }
    let path = store.root.join(LearningArtifactOwnerHost::witness_path(
        signed.witness.generation,
        derived.witness_receipt.witness_digest,
    ));
    match fs::symlink_metadata(&path) {
        Ok(_) => {
            let actual = read_registry_head_witness(
                open_owner_file(&path)?,
                derived.witness_receipt,
                &derived.requirement,
            )?;
            if actual != signed.witness {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
        }
        Err(error)
            if error.kind() == std::io::ErrorKind::NotFound
                && phase_code(latest.phase)
                    < phase_code(ArtifactPublicationPhaseV1::WitnessDurable) => {}
        Err(error) => return Err(error.into()),
    }
    if phase_code(latest.phase) >= phase_code(ArtifactPublicationPhaseV1::WitnessDurable) {
        let path = store.signed_head_record_path(signed);
        if read_small_record(&path, MAX_SMALL_RECORD_BYTES)? != encode_signed_head(signed) {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
    }
    Ok(())
}

fn validate_chain(
    store: &ArtifactOwnerStoreReader<'_>,
    proof: &CurrentRevocationProof,
    chain: &[ArtifactOwnerPublicationCheckpointV1],
    request: Option<&crate::LearningArtifactRevokeRequestV1>,
    now: u64,
) -> Result<(), ArtifactOwnerHostError> {
    let first = chain
        .first()
        .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
    let latest = chain
        .last()
        .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
    let binding = first
        .revocation
        .as_ref()
        .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
    if first.operation_id != binding.change.event_id
        || first.original_writer_lease_digest.is_zero()
        || intent_digest(first, binding) != first.intent_digest
        || chain.iter().any(|checkpoint| {
            checkpoint.revocation.as_ref() != Some(binding)
                || checkpoint.original_writer_lease_digest != first.original_writer_lease_digest
        })
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let signed = match request.filter(|request| request.operation_id == first.operation_id) {
        Some(request) => {
            if request.change != binding.change
                || signed_digest(&request.signed_current_head) != binding.signed_head_digest
                || request.expected_registry_predecessor_head
                    != first.expected_registry_predecessor_head
            {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            &request.signed_current_head
        }
        None => proof
            .heads
            .values()
            .find(|head| signed_digest(head) == binding.signed_head_digest)
            .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?,
    };
    if signed.withdrawal_scope_digest != first.withdrawal_scope_digest
        || signed.witness.predecessor_head_digest != first.expected_registry_predecessor_head
    {
        return Err(ArtifactOwnerHostError::CheckpointMismatch);
    }
    let verification_time = latest.acknowledged_at.unwrap_or(now);
    let derived = derive(store, proof, &binding.change, signed, verification_time)?;
    for checkpoint in chain {
        if checkpoint
            .registry_receipt
            .is_some_and(|receipt| receipt != derived.registry_receipt)
            || checkpoint
                .witness_receipt
                .is_some_and(|receipt| receipt != derived.witness_receipt)
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
    }
    check_effect_files(store, signed, &derived, latest)?;
    if latest.phase == ArtifactPublicationPhaseV1::Acknowledged {
        if !proof
            .registry
            .records()
            .starts_with(derived.registry.records())
        {
            return Err(ArtifactOwnerHostError::CurrentHeadRollback);
        }
    } else if proof.current.signed.witness.head_digest != signed.witness.predecessor_head_digest
        && proof.current.signed != *signed
    {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    Ok(())
}

pub(super) fn inspect(
    store: &ArtifactOwnerStoreReader<'_>,
    request: Option<&crate::LearningArtifactRevokeRequestV1>,
    dataset_operation: Option<&StableId>,
    now: u64,
) -> Result<CurrentRevocationProof, ArtifactOwnerHostError> {
    for directory in ["transactions", "registries", "heads", "witnesses"] {
        let path = store.root.join(directory);
        let metadata = fs::symlink_metadata(&path)?;
        if metadata.file_type().is_symlink() || !metadata.is_dir() || path.canonicalize()? != path {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
    }
    let current = store
        .discover_current_head(now)?
        .ok_or(ArtifactOwnerHostError::CurrentHeadContext)?;
    let registry = store.recover_current_registry(now)?;
    let heads = canonical_heads(store)?;
    if heads.get(&current.signed.witness.head_digest) != Some(&current.signed) {
        return Err(ArtifactOwnerHostError::CurrentHeadConflict);
    }
    let chains = checkpoint_chains(store.root)?;
    let dataset = super::dataset_revocation_records::latest(store.root)?;
    let mut receipts = BTreeMap::new();
    for (operation, chain) in &chains {
        let latest = chain
            .last()
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if latest.phase != ArtifactPublicationPhaseV1::Acknowledged
            && request.is_none_or(|request| request.operation_id != *operation)
        {
            return Err(ArtifactOwnerHostError::CurrentObservationUnsettled);
        }
        let has_revocation = chain.iter().any(|value| value.revocation.is_some());
        if has_revocation != chain.iter().all(|value| value.revocation.is_some()) {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        if latest.phase != ArtifactPublicationPhaseV1::Acknowledged && !has_revocation {
            return Err(ArtifactOwnerHostError::CurrentObservationUnsettled);
        }
        for checkpoint in chain {
            if let Some(receipt) = checkpoint.registry_receipt {
                match receipts.get(&receipt.head_digest) {
                    Some(existing) if existing != &(receipt, operation.clone()) => {
                        return Err(ArtifactOwnerHostError::IdentityConflict);
                    }
                    Some(_) => {}
                    None => {
                        receipts.insert(receipt.head_digest, (receipt, operation.clone()));
                    }
                }
            }
        }
    }
    for checkpoint in &dataset {
        let operation = &checkpoint.request.operation_id;
        if chains.contains_key(operation) {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        if checkpoint.phase != super::dataset_revocation_records::Phase::Acknowledged
            && dataset_operation != Some(operation)
        {
            return Err(ArtifactOwnerHostError::CurrentObservationUnsettled);
        }
        if let Some(receipt) = checkpoint.registry_receipt {
            match receipts.get(&receipt.head_digest) {
                Some(existing) if existing != &(receipt, operation.clone()) => {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                Some(_) => {}
                None => {
                    receipts.insert(receipt.head_digest, (receipt, operation.clone()));
                }
            }
        }
    }
    let proof = CurrentRevocationProof {
        current,
        registry,
        heads,
        receipts,
        chains,
        dataset,
    };
    for chain in proof.chains.values() {
        if chain
            .first()
            .is_some_and(|value| value.revocation.is_some())
        {
            validate_chain(store, &proof, chain, request, now)?;
        }
    }
    super::dataset_revocation_current::validate_coverage(store, &proof, now)?;
    Ok(proof)
}

/// The caller holds the existing observation fence across this full check and
/// subsequent publication. A legacy settled retry remains unchanged unless the
/// explicit strict service entry is selected.
impl LearningArtifactOwnerHost {
    pub(crate) fn validate_current_revocation(
        &self,
        request: &crate::LearningArtifactRevokeRequestV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        let writer = self.require_current_writer(request.now)?;
        let store = ArtifactOwnerStoreReader {
            maximum_directory_entries: MAX_CHECKPOINT_ENTRIES,
            ..self.store_reader()
        };
        let proof = inspect(
            &store,
            Some(request),
            /*dataset_operation*/ None,
            request.now,
        )?;
        if request.operation_id != request.change.event_id
            || request.expected_registry_predecessor_head
                != request.signed_current_head.witness.predecessor_head_digest
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        let predecessor = read_registry(
            &store,
            &proof.receipts,
            request.expected_registry_predecessor_head,
        )?;
        if predecessor
            .manifest(&request.change.artifact_id)
            .is_none_or(|manifest| manifest.producer_id != writer.producer_id)
        {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        let derived = derive(
            &store,
            &proof,
            &request.change,
            &request.signed_current_head,
            request.now,
        )?;
        match proof
            .chains
            .get(&request.operation_id)
            .and_then(|chain| chain.last())
        {
            Some(checkpoint) if checkpoint.revocation.is_none() => {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            Some(checkpoint) if checkpoint.phase == ArtifactPublicationPhaseV1::Acknowledged => {
                if !proof
                    .registry
                    .records()
                    .starts_with(derived.registry.records())
                {
                    return Err(ArtifactOwnerHostError::CurrentHeadRollback);
                }
            }
            Some(_) => {
                if proof.current.signed.witness.head_digest
                    != request.expected_registry_predecessor_head
                    && proof.current.signed != request.signed_current_head
                {
                    return Err(ArtifactOwnerHostError::CurrentHeadConflict);
                }
            }
            None => {
                if proof.current.signed.witness.head_digest
                    != request.expected_registry_predecessor_head
                {
                    return Err(ArtifactOwnerHostError::CurrentHeadConflict);
                }
            }
        }
        self.require_current_writer(request.now)?;
        Ok(())
    }
}

pub(super) fn validate_reader_store(
    store: &ArtifactOwnerStoreReader<'_>,
    now: u64,
) -> Result<SignedCurrentArtifactHeadV1, ArtifactOwnerHostError> {
    let proof = inspect(
        store, /*request*/ None, /*dataset_operation*/ None, now,
    )?;
    // As in the original observed reader, readable ACK bytes are not a
    // substitute for the existing platform-qualified durability barrier.
    for chain in proof.chains.values() {
        let latest = chain
            .last()
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        let path = recovery_view::checkpoint_path(
            store.root,
            &latest.operation_id,
            ArtifactPublicationPhaseV1::Acknowledged,
        );
        let file = open_owner_file(&path)?;
        sync_recovered_owner_file(&file)?;
        durability::sync_parent(&path)?;
        verify_owner_file(&file, &path)?;
    }
    for checkpoint in &proof.dataset {
        super::dataset_revocation_records::reconcile_acknowledged(store.root, checkpoint)?;
    }
    Ok(proof.current.signed)
}

impl LearningArtifactOwnerHost {
    /// Check the same physical V2 journal before an ordinary publication can
    /// stage work or return a terminal receipt. No cache supplies this fence.
    pub(crate) fn require_settled_revocations(&self) -> Result<(), ArtifactOwnerHostError> {
        self.require_no_pending_dataset_revocation()?;
        for chain in checkpoint_chains(&self.root)?.values() {
            let latest = chain
                .last()
                .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
            if chain.iter().any(|value| value.revocation.is_some()) {
                if chain.iter().any(|value| value.revocation.is_none()) {
                    return Err(ArtifactOwnerHostError::CheckpointMismatch);
                }
                if latest.phase != ArtifactPublicationPhaseV1::Acknowledged {
                    return Err(ArtifactOwnerHostError::CurrentObservationUnsettled);
                }
            }
        }
        Ok(())
    }

    #[cfg(test)]
    pub(crate) fn persist_revocation_registry_effect_for_test(
        &self,
        registry: &ArtifactRegistry,
        binding: Digest32,
    ) -> Result<RegistrySnapshotReceipt, ArtifactOwnerHostError> {
        self.persist_registry_snapshot(registry, binding)
    }

    #[cfg(test)]
    pub(crate) fn persist_revocation_head_effect_for_test(
        &self,
        request: &crate::LearningArtifactRevokeRequestV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.persist_authenticated_head(
            request.expected_registry_predecessor_head,
            &request.signed_current_head,
            request.now,
        )?;
        Ok(())
    }
}

#[cfg(test)]
impl ArtifactOwnerPublicationCheckpointV1 {
    /// Re-encode an actual checkpoint for the original corruption controls.
    /// This helper never writes a file or manufactures a positive receipt.
    pub(crate) fn revocation_test_bytes(&self) -> Vec<u8> {
        let mut checkpoint = self.clone();
        if checkpoint.revocation.is_some() {
            checkpoint.state_digest = Digest32::ZERO;
            checkpoint.state_digest = Digest32::of_bytes(
                &[
                    b"hepta.learning-artifacts.revocation-state.v2".as_slice(),
                    &encode_checkpoint(&checkpoint),
                ]
                .concat(),
            );
        }
        encode_checkpoint(&checkpoint)
    }
}
