//! Durable refusal of an unpublished operation after its withdrawal cut moved.
//!
//! This does not retire a published artifact or acknowledge a publication. The
//! existing lifetime OS fence and an exclusive Host borrow cover the complete
//! CURRENT check and terminal write. Raw store mutation and owner downgrade are
//! outside that contract; original checkpoints and CURRENT are never removed.

use super::*;

const RETIREMENT_MAGIC: &str = "HEPTA-ARTIFACT-UNPUBLISHED-RETIREMENT-V1";

/// Historical owner disposition. It grants no publication, use or reward right.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationRetirementV1 {
    pub checkpoint: ArtifactOwnerPublicationCheckpointV1,
    pub owner_trust_digest: Digest32,
    pub storage_binding: Digest32,
    pub retiring_writer_lease_digest: Digest32,
    pub original_withdrawal_sequence: u64,
    pub retirement_withdrawal_sequence: u64,
    pub retirement_withdrawal_head: Digest32,
    pub retired_at: u64,
    pub authority: AuthorityPosture,
}

impl LearningArtifactOwnerHost {
    /// Every effect path checks this before its first write, including PFT mode
    /// markers. A transaction retained before retirement cannot revive it.
    pub(crate) fn require_unretired_operation(
        &self,
        operation: &StableId,
    ) -> Result<(), ArtifactOwnerHostError> {
        if self.retirement_record(operation)?.is_some() {
            return Err(ArtifactOwnerHostError::PublicationRetired);
        }
        self.require_unclosed_operation(operation)
    }

    pub(crate) fn retire_unpublished_after_withdrawal(
        &mut self,
        operation: &StableId,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<ArtifactPublicationRetirementV1, ArtifactOwnerHostError> {
        // This new profile requires both same-directory atomic hard links and
        // a real directory sync. Do not inherit the legacy non-Unix sync no-op.
        if !cfg!(unix) {
            return Err(ArtifactOwnerHostError::RetirementNotPermitted);
        }
        self.require_unclosed_operation(operation)?;
        let writer = self.require_current_writer(now)?;
        self.validate_terminal_inventory()?;
        if storage_binding.is_zero() {
            return Err(ArtifactOwnerHostError::RetirementMismatch);
        }
        if let Some(existing) = self.retirement_record(operation)? {
            validate_retirement_frontier(&existing, withdrawals, storage_binding, now)?;
            // A previous file/directory sync may have failed after creation.
            // Exact replay must make that same record durable before admission
            // can reopen. Later legitimate CURRENT heads do not erase history.
            write_retirement_atomically_or_exact(
                &self.retirement_path(operation),
                &encode_retirement(&existing),
            )?;
            if self.retirement_record(operation)?.as_ref() != Some(&existing) {
                return Err(ArtifactOwnerHostError::RetirementMismatch);
            }
            return Ok(existing);
        }
        let checkpoint = self
            .recover_publication(operation)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?
            .checkpoint;
        if !unpublished_phase(checkpoint.phase)
            || checkpoint.witness_receipt.is_some()
            || checkpoint.acknowledged_at.is_some()
            || checkpoint.withdrawal_scope_digest != self.verifier.trust.withdrawal_scope_digest
            || checkpoint
                .registry_receipt
                .is_some_and(|receipt| receipt.binding != storage_binding)
        {
            return Err(ArtifactOwnerHostError::RetirementNotPermitted);
        }
        let frontier = withdrawals.snapshot();
        if frontier.scope_digest() != Some(checkpoint.withdrawal_scope_digest) {
            return Err(ArtifactOwnerHostError::RetirementFrontierConflict);
        }
        let original_withdrawal_sequence = frontier
            .records()
            .iter()
            .position(|record| record.predecessor_chain_digest == checkpoint.withdrawal_head_digest)
            .and_then(|position| u64::try_from(position).ok())
            .ok_or(ArtifactOwnerHostError::RetirementFrontierConflict)?;
        let retirement_withdrawal_sequence = u64::try_from(frontier.records().len())
            .map_err(|_| ArtifactOwnerHostError::Capacity)?;
        // Do not infer absence of publication from a lagging RegistryDurable
        // checkpoint. The real authenticated head must still be the predecessor.
        match self.discover_current_head(now)? {
            Some(current)
                if current.signed.witness.head_digest
                    == checkpoint.expected_registry_predecessor_head
                    && current.signed.binding == storage_binding => {}
            None if checkpoint.expected_registry_predecessor_head.is_zero()
                && self
                    .verifier
                    .trust
                    .genesis_predecessor_head_digest
                    .is_zero() => {}
            Some(_) | None => return Err(ArtifactOwnerHostError::RetirementNotPermitted),
        }
        let retirement = ArtifactPublicationRetirementV1 {
            checkpoint,
            owner_trust_digest: self.trust_digest(),
            storage_binding,
            retiring_writer_lease_digest: writer.lease_digest,
            original_withdrawal_sequence,
            retirement_withdrawal_sequence,
            retirement_withdrawal_head: frontier.head_digest,
            retired_at: now,
            authority: AuthorityPosture::DENY_ALL,
        };
        validate_retirement_frontier(&retirement, withdrawals, storage_binding, now)?;
        self.require_terminal_record_capacity()?;
        write_retirement_atomically_or_exact(
            &self.retirement_path(operation),
            &encode_retirement(&retirement),
        )?;
        if self.retirement_record(operation)?.as_ref() != Some(&retirement) {
            return Err(ArtifactOwnerHostError::RetirementMismatch);
        }
        Ok(retirement)
    }

    /// Reconcile terminal records under the same exclusive Host borrow at
    /// Service startup. Reading a visible file alone is not a durability ACK.
    pub(crate) fn reconcile_retired_operations(
        &mut self,
        pending: Vec<ArtifactOwnerPublicationCheckpointV1>,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.validate_terminal_inventory()?;
        let mut retired = std::collections::BTreeSet::new();
        for entry in fs::read_dir(self.root.join("transactions"))? {
            let entry = entry?;
            if entry.path().extension().and_then(|value| value.to_str()) != Some("retired") {
                continue;
            }
            let record = decode_retirement(&read_terminal_record(
                &entry.path(),
                MAX_SMALL_RECORD_BYTES,
            )?)?;
            if entry.path() != self.retirement_path(&record.checkpoint.operation_id)
                || !retired.insert(record.checkpoint.operation_id.clone())
                || pending.iter().any(|checkpoint| {
                    checkpoint.operation_id == record.checkpoint.operation_id
                        && checkpoint != &record.checkpoint
                })
            {
                return Err(ArtifactOwnerHostError::RetirementMismatch);
            }
            self.retire_unpublished_after_withdrawal(
                &record.checkpoint.operation_id,
                withdrawals,
                storage_binding,
                now,
            )?;
        }
        Ok(pending
            .into_iter()
            .filter(|checkpoint| !retired.contains(&checkpoint.operation_id))
            .collect())
    }

    pub(super) fn retirement_record(
        &self,
        operation: &StableId,
    ) -> Result<Option<ArtifactPublicationRetirementV1>, ArtifactOwnerHostError> {
        let bytes =
            match read_terminal_record(&self.retirement_path(operation), MAX_SMALL_RECORD_BYTES) {
                Ok(bytes) => bytes,
                Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => return Ok(None),
                Err(error) => return Err(error),
            };
        let record = decode_retirement(&bytes)?;
        self.require_exclusive_terminal(operation, "retired")?;
        let original = self
            .recover_publication(operation)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?;
        if record.checkpoint.operation_id != *operation
            || record.checkpoint != original.checkpoint
            || !unpublished_phase(record.checkpoint.phase)
            || record.checkpoint.witness_receipt.is_some()
            || record.checkpoint.acknowledged_at.is_some()
            || record.checkpoint.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
            || record.owner_trust_digest.is_zero()
            || record.storage_binding.is_zero()
            || record.retiring_writer_lease_digest.is_zero()
            || record.retirement_withdrawal_head.is_zero()
            || record.retirement_withdrawal_sequence <= record.original_withdrawal_sequence
            || record
                .checkpoint
                .registry_receipt
                .is_some_and(|receipt| receipt.binding != record.storage_binding)
        {
            return Err(ArtifactOwnerHostError::RetirementMismatch);
        }
        Ok(Some(record))
    }

    fn retirement_path(&self, operation: &StableId) -> PathBuf {
        let operation_digest = Digest32::of_bytes(operation.as_str().as_bytes());
        self.root
            .join("transactions")
            .join(format!("{operation_digest}.retired"))
    }
}

fn unpublished_phase(phase: ArtifactPublicationPhaseV1) -> bool {
    match phase {
        ArtifactPublicationPhaseV1::Prepared
        | ArtifactPublicationPhaseV1::PayloadDurable
        | ArtifactPublicationPhaseV1::RegistryDurable => true,
        ArtifactPublicationPhaseV1::WitnessDurable | ArtifactPublicationPhaseV1::Acknowledged => {
            false
        }
    }
}

/// Install only complete, synced bytes under the original lifetime owner lock.
/// A `.retiring` name is disposable staging, never a retirement or authority.
/// The hard link installs the final name atomically without replacing anything.
/// Unsupported filesystems fail closed; there is no overwriting rename fallback.
pub(super) fn write_retirement_atomically_or_exact(
    path: &Path,
    bytes: &[u8],
) -> Result<(), ArtifactOwnerHostError> {
    if bytes.len() > MAX_SMALL_RECORD_BYTES {
        return Err(ArtifactOwnerHostError::Capacity);
    }
    let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
    let temporary = path.with_extension("retiring");
    match open_terminal_record(path, MAX_SMALL_RECORD_BYTES) {
        Ok((file, existing)) => {
            if existing != bytes {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            sync_recovered_owner_file(&file)?;
            remove_retirement_staging(&temporary)?;
            // A recovered installation is usable only after the reserved
            // second name is gone and the ordinary single-link rule holds.
            verify_owner_file(&file, path)?;
            return sync_owner_directory(parent);
        }
        Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => {}
        Err(error) => return Err(error),
    }
    // A prior interruption before installation may leave any prefix here.
    // Only this reserved non-authoritative regular file may be discarded.
    remove_retirement_staging(&temporary)?;
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    options.mode(0o600);
    let mut file = options.open(&temporary)?;
    file.write_all(bytes)
        .and_then(|()| file.sync_all())
        .map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
    drop(file);
    match fs::hard_link(&temporary, path) {
        Ok(()) => {}
        Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {
            let (file, existing) = open_terminal_record(path, MAX_SMALL_RECORD_BYTES)?;
            if existing != bytes {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            sync_recovered_owner_file(&file)?;
        }
        Err(error) => return Err(error.into()),
    }
    remove_retirement_staging(&temporary)?;
    owner_file_metadata(path)?;
    sync_owner_directory(parent)
}

fn remove_retirement_staging(path: &Path) -> Result<(), ArtifactOwnerHostError> {
    match fs::symlink_metadata(path) {
        Ok(metadata) => {
            if metadata.file_type().is_symlink() || !metadata.is_file() {
                return Err(ArtifactOwnerHostError::PathBoundary);
            }
            fs::remove_file(path)?;
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    Ok(())
}

fn validate_retirement_frontier(
    retirement: &ArtifactPublicationRetirementV1,
    withdrawals: &DatasetWithdrawalRegistry,
    storage_binding: Digest32,
    now: u64,
) -> Result<(), ArtifactOwnerHostError> {
    let snapshot = withdrawals.snapshot();
    let original = usize::try_from(retirement.original_withdrawal_sequence)
        .map_err(|_| ArtifactOwnerHostError::RetirementFrontierConflict)?;
    let retired = usize::try_from(retirement.retirement_withdrawal_sequence)
        .map_err(|_| ArtifactOwnerHostError::RetirementFrontierConflict)?;
    if retirement.storage_binding != storage_binding
        || retirement.retired_at > now
        || snapshot.scope_digest() != Some(retirement.checkpoint.withdrawal_scope_digest)
        || original >= retired
        || snapshot
            .records()
            .get(original)
            .map(|record| record.predecessor_chain_digest)
            != Some(retirement.checkpoint.withdrawal_head_digest)
        || retired
            .checked_sub(1)
            .and_then(|index| snapshot.records().get(index))
            .map(|record| record.chain_digest)
            != Some(retirement.retirement_withdrawal_head)
    {
        return Err(ArtifactOwnerHostError::RetirementFrontierConflict);
    }
    Ok(())
}

fn encode_retirement(record: &ArtifactPublicationRetirementV1) -> Vec<u8> {
    let mut bytes = format!(
        "{RETIREMENT_MAGIC}\n{}\n{}\n{}\n{}\n{}\n{}\n{}\n",
        record.owner_trust_digest,
        record.storage_binding,
        record.retiring_writer_lease_digest,
        record.original_withdrawal_sequence,
        record.retirement_withdrawal_sequence,
        record.retirement_withdrawal_head,
        record.retired_at,
    )
    .into_bytes();
    bytes.extend_from_slice(&encode_checkpoint(&record.checkpoint));
    bytes
}

fn decode_retirement(
    bytes: &[u8],
) -> Result<ArtifactPublicationRetirementV1, ArtifactOwnerHostError> {
    let text =
        std::str::from_utf8(bytes).map_err(|_| ArtifactOwnerHostError::RetirementMismatch)?;
    let fields = text.splitn(9, '\n').collect::<Vec<_>>();
    if fields.len() != 9 || fields[0] != RETIREMENT_MAGIC {
        return Err(ArtifactOwnerHostError::RetirementMismatch);
    }
    let record = ArtifactPublicationRetirementV1 {
        checkpoint: decode_checkpoint(fields[8].as_bytes())?,
        owner_trust_digest: parse_digest(fields[1])?,
        storage_binding: parse_digest(fields[2])?,
        retiring_writer_lease_digest: parse_digest(fields[3])?,
        original_withdrawal_sequence: parse_u64(fields[4])?,
        retirement_withdrawal_sequence: parse_u64(fields[5])?,
        retirement_withdrawal_head: parse_digest(fields[6])?,
        retired_at: parse_u64(fields[7])?,
        authority: AuthorityPosture::DENY_ALL,
    };
    if encode_retirement(&record) != bytes {
        return Err(ArtifactOwnerHostError::RetirementMismatch);
    }
    Ok(record)
}

// Only the original Host's terminal-disposition paths use this reader. The
// public read-only view and all ordinary owner files keep the single-link rule.
// A canonical name plus its exact reserved staging name is the sole recoverable
// two-link state; bytes are still decoded and authenticated before cleanup.
pub(super) fn read_terminal_record(
    path: &Path,
    limit: usize,
) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    open_terminal_record(path, limit).map(|(_, bytes)| bytes)
}

fn open_terminal_record(
    path: &Path,
    limit: usize,
) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    #[cfg(not(unix))]
    {
        open_small_record(path, limit)
    }
    #[cfg(unix)]
    {
        match open_small_record(path, limit) {
            Err(ArtifactOwnerHostError::PathBoundary) => {}
            outcome => return outcome,
        }
        let located =
            fs::symlink_metadata(path).map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
        verify_terminal_installation(&located, path)?;
        let mut file = File::open(path).map_err(|_| ArtifactOwnerHostError::Indeterminate)?;
        verify_terminal_installation(&file.metadata()?, path)?;
        if file.metadata()?.len() > limit as u64 {
            return Err(ArtifactOwnerHostError::Capacity);
        }
        match file.try_lock_shared() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => return Err(ArtifactOwnerHostError::WriterFenceBusy),
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
        let result = (|| -> Result<Vec<u8>, ArtifactOwnerHostError> {
            let mut bytes = Vec::new();
            (&mut file).take(limit as u64 + 1).read_to_end(&mut bytes)?;
            verify_terminal_installation(&file.metadata()?, path)?;
            if bytes.len() > limit {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            Ok(bytes)
        })();
        let _ = file.unlock();
        Ok((file, result?))
    }
}

#[cfg(unix)]
fn verify_terminal_installation(
    opened: &fs::Metadata,
    path: &Path,
) -> Result<(), ArtifactOwnerHostError> {
    if !matches!(
        path.extension().and_then(|extension| extension.to_str()),
        Some("retired" | "current-closed" | "current-withdrawn")
    ) {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
    let directory =
        fs::symlink_metadata(parent).map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
    let located = fs::symlink_metadata(path).map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
    let staged = fs::symlink_metadata(path.with_extension("retiring"))
        .map_err(|_| ArtifactOwnerHostError::PathBoundary)?;
    if !directory.is_dir() || directory.mode() & 0o022 != 0 {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    for metadata in [&located, &staged, opened] {
        if !metadata.is_file()
            || metadata.nlink() != 2
            || metadata.mode() & 0o077 != 0
            || metadata.uid() != directory.uid()
            || (metadata.dev(), metadata.ino()) != (opened.dev(), opened.ino())
        {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
    }
    Ok(())
}
