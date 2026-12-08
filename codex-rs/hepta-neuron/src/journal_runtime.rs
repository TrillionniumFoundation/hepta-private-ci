//! Pure preparation and independently anchored interrupted-bootstrap recovery.

use super::*;

impl SparseJournal {
    pub(crate) fn preview(
        &self,
        expected_predecessor: Digest32,
        tick: &SparseTick,
    ) -> Result<(SparseCheckpoint, SparseSignalReceipt), JournalError> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        if tick.drive_q24.len() != self.config.width
            || tick.prediction_q24.len() != self.config.width
        {
            return Err(JournalError::Mechanism(SparseError::InvalidInput));
        }
        if tick.scope_digest != self.scope.scope_digest
            || tick.objective_digest != self.scope.objective_digest
        {
            return Err(JournalError::ContextMismatch);
        }
        if self
            .current
            .as_ref()
            .map_or(Digest32::ZERO, SparseCheckpoint::digest)
            != expected_predecessor
        {
            return Err(JournalError::Conflict);
        }
        if self.entries.len() >= self.max_records {
            return Err(JournalError::Capacity);
        }
        sparse_tick(&self.config, tick, self.current.as_ref()).map_err(JournalError::Mechanism)
    }

    /// The host supplied expected_first is independent from both local files.
    /// A durable operation can precede its first frame, but never its synced
    /// root header. Validate the complete candidate before permitting repair.
    pub(crate) fn recover_pending_bootstrap(
        file: File,
        config: SparseConfig,
        scope: JournalScope,
        max_records: usize,
        expected_first: JournalAnchor,
        prepared_tick: &SparseTick,
    ) -> Result<Self, JournalError> {
        validate_limit(max_records)?;
        validate_scope(scope)?;
        if expected_first.sequence != 1 || expected_first.checkpoint_digest.is_zero() {
            return Err(JournalError::InvalidAnchor);
        }
        if prepared_tick.scope_digest != scope.scope_digest
            || prepared_tick.objective_digest != scope.objective_digest
        {
            return Err(JournalError::ContextMismatch);
        }
        let (checkpoint, _) = sparse_tick(&config, prepared_tick, /*previous*/ None)
            .map_err(JournalError::Mechanism)?;
        if checkpoint.digest() != expected_first.checkpoint_digest {
            return Err(JournalError::AnchorMismatch);
        }
        let header = root_header(config.digest().map_err(JournalError::Mechanism)?, scope);
        let mut file = LockedFile::acquire(file)?;
        let length = file.metadata()?.len();
        if length < HEADER as u64 {
            return Err(JournalError::AcknowledgedHistoryMissing);
        }
        file.seek(SeekFrom::Start(0))?;
        validate_exact_header(&mut file, &header, HEADER, *MAGIC)?;
        let frame_len = 304 + 16 * config.width;
        let policy = if length >= (HEADER + frame_len) as u64 {
            RecoveryPolicy::RequireExact(expected_first)
        } else {
            // Only a still-pending, independently authenticated first commit
            // reaches this branch. No acknowledged history is reconstructed.
            RecoveryPolicy::Unanchored
        };
        Self::recover_frames(
            file,
            config,
            scope,
            max_records,
            policy,
            /*seed*/ None,
            HEADER,
        )
    }
    /// A witness beyond this segment has acknowledged every frame in it.
    /// Reject any missing frame or trailing bytes before modifying the file.
    pub(crate) fn recover_sealed_successor(
        &self,
        file: File,
        max_records: usize,
    ) -> Result<Self, JournalError> {
        if self.poisoned {
            return Err(JournalError::Poisoned);
        }
        let seed = self.current.as_ref().ok_or(JournalError::InvalidAnchor)?;
        Self::open_successor_with_policy(
            file,
            self.config.clone(),
            self.scope,
            max_records,
            seed,
            RecoveryPolicy::SealedPrefix,
        )
    }
}
