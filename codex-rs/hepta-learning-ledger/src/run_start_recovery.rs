//! Recovery establishes a durable prefix before publishing journal state.

use std::fs::File;
use std::io;

use codex_hepta_types::Digest32;

use super::DurableRunStartJournal;
use super::LockedRunStartFile;
use super::RunStartRecovery;
use super::RunStartStoreError;
use super::replay_frames;
use super::validate_domain;
use super::validate_recovery;

impl DurableRunStartJournal {
    /// Recover complete frames and, only after validating an optional external
    /// acknowledgement anchor, truncate an incomplete unacknowledged tail.
    /// Sync recovered bytes before exposing records or idempotent receipts.
    pub fn recover(
        file: File,
        binding: Digest32,
        max_records: usize,
        recovery: RunStartRecovery,
    ) -> Result<Self, RunStartStoreError> {
        Self::recover_with_sync(
            file,
            binding,
            max_records,
            recovery,
            crate::durable_io::sync_all,
        )
    }

    pub(super) fn recover_with_sync(
        file: File,
        binding: Digest32,
        max_records: usize,
        recovery: RunStartRecovery,
        sync_all: impl FnOnce(&File) -> io::Result<()>,
    ) -> Result<Self, RunStartStoreError> {
        validate_domain(binding, max_records)?;
        validate_recovery(recovery, max_records)?;
        let mut file = LockedRunStartFile::acquire(file)?;
        let (records, by_run, cursor, length) = replay_frames(&mut file.0, binding, max_records)?;
        if let RunStartRecovery::Acknowledged(anchor) = recovery {
            let record = records
                .get((anchor.sequence - 1) as usize)
                .ok_or(RunStartStoreError::AcknowledgedHistoryMissing)?;
            if record.chain_digest != anchor.chain_digest {
                return Err(RunStartStoreError::AnchorMismatch);
            }
        }
        if cursor != length {
            file.0
                .set_len(cursor)
                .map_err(|_| RunStartStoreError::Indeterminate)?;
        }
        sync_all(&file.0).map_err(|_| RunStartStoreError::Indeterminate)?;
        Ok(Self {
            file,
            records,
            by_run,
            max_records,
            durable_length: cursor,
            poisoned: false,
        })
    }
}
