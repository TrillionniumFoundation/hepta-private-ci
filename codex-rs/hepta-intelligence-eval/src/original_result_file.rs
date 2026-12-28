//! Single-file, single-cooperative-owner original response persistence.
//!
//! Callers authorize the regular file and its retention, persist its directory,
//! and keep independent anchors when rollback detection is required. OS locking
//! and sync semantics are storage assumptions, not cross-partition consensus.
use std::fs::File;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::FinalHoldoutCasAnchorV1;
use crate::FinalHoldoutJournalReceiptV1;
use crate::HoldoutUseDispositionV1;
use crate::TemporalComparisonInputsV1;
use crate::holdout_file_lock::HoldoutFileLock;
use crate::original_inputs_codec;
use crate::original_result_frames as frames;
use crate::original_result_types::ProductOriginalConsumptionV1;
use crate::original_result_types::ProductOriginalReadbackV1;
use crate::original_result_types::ProductOriginalResultAnchorV1;
use crate::original_result_types::ProductOriginalResultBindingV1;
use crate::original_result_types::ProductOriginalResultErrorV1 as Error;
use crate::original_result_types::ProductOriginalResultIdentityV1;
use crate::original_result_types::io_error;

/// Empty -> Claimed -> Complete. There is no reset, retry permit or tail repair.
/// Mutation is crate-private and reachable through the actual product runner.
pub struct LockedFileProductOriginalResultV1 {
    file: HoldoutFileLock,
    binding: ProductOriginalResultBindingV1,
    state: frames::StoredOriginal,
    length: u64,
    poisoned: bool,
}

impl LockedFileProductOriginalResultV1 {
    pub fn create(file: File, binding: ProductOriginalResultBindingV1) -> Result<Self, Error> {
        let mut file = acquire(file)?;
        if file.metadata().map_err(io_error)?.len() != 0 {
            return Err(Error::AlreadyInitialized);
        }
        let header = frames::header(&binding);
        file.seek(SeekFrom::Start(0)).map_err(io_error)?;
        file.write_all(&header)
            .and_then(|()| file.sync_all())
            .map_err(|_| Error::Indeterminate)?;
        Ok(Self {
            file,
            binding,
            state: frames::StoredOriginal::default(),
            length: header.len() as u64,
            poisoned: false,
        })
    }

    /// Cold recovery validates the exact original bytes and re-syncs this same
    /// file before accepting them. A failed sync remains Indeterminate; it never
    /// reissues a provider permit. Original failure receipts belong to the host.
    pub fn recover(
        file: File,
        binding: ProductOriginalResultBindingV1,
        minimum: Option<ProductOriginalResultAnchorV1>,
    ) -> Result<Self, Error> {
        let mut file = acquire(file)?;
        let length = file.metadata().map_err(io_error)?.len();
        if length > frames::MAX_FILE_BYTES as u64 {
            return Err(Error::Capacity);
        }
        file.rewind().map_err(io_error)?;
        let mut bytes = Vec::new();
        (&mut *file)
            .take(frames::MAX_FILE_BYTES as u64 + 1)
            .read_to_end(&mut bytes)
            .map_err(io_error)?;
        if bytes.len() as u64 != length {
            return Err(Error::Corrupt);
        }
        let state = frames::replay(&binding, &bytes)?;
        if let Some(anchor) = minimum
            && (anchor.request_digest != binding.request
                || (anchor.result_digest.is_some() && anchor.claim_digest.is_none())
                || anchor
                    .claim_digest
                    .is_some_and(|digest| Some(digest) != state.claim_digest)
                || anchor
                    .result_digest
                    .is_some_and(|digest| Some(digest) != state.result_digest))
        {
            return Err(Error::Rollback);
        }
        file.sync_all().map_err(|_| Error::Indeterminate)?;
        Ok(Self {
            file,
            binding,
            state,
            length,
            poisoned: false,
        })
    }

    pub fn anchor(&mut self) -> Result<ProductOriginalResultAnchorV1, Error> {
        self.check()?;
        Ok(ProductOriginalResultAnchorV1 {
            request_digest: self.binding.request,
            claim_digest: self.state.claim_digest,
            result_digest: self.state.result_digest,
        })
    }

    /// No provider or estimator is called. The caller still owns current
    /// source-use/retention checks; data ownership is not a statistical grant.
    pub fn read_original(&mut self) -> Result<ProductOriginalReadbackV1, Error> {
        self.check()?;
        let inputs = self.state.inputs.as_deref().ok_or(Error::Pending)?;
        let identity = ProductOriginalResultIdentityV1 {
            request_digest: self.binding.request,
            claim_digest: self.state.claim_digest.ok_or(Error::Pending)?,
            result_digest: self.state.result_digest.ok_or(Error::Pending)?,
            inputs_digest: Digest32::of_bytes(inputs),
            encoded_inputs_bytes: inputs.len() as u64,
            consumption: self.state.claim.ok_or(Error::Pending)?,
            authority: AuthorityPosture::DENY_ALL,
        };
        Ok(ProductOriginalReadbackV1 {
            identity,
            inputs: original_inputs_codec::decode(inputs)?,
        })
    }

    pub(crate) fn validate_binding(
        &mut self,
        expected: &ProductOriginalResultBindingV1,
    ) -> Result<(), Error> {
        self.check()?;
        if &self.binding != expected {
            return Err(Error::Binding);
        }
        Ok(())
    }

    pub(crate) fn require_empty(&mut self) -> Result<(), Error> {
        self.check()?;
        if self.state.claim.is_some() {
            return Err(Error::Pending);
        }
        Ok(())
    }

    pub(crate) fn claim(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        anchor: FinalHoldoutCasAnchorV1,
    ) -> Result<(), Error> {
        self.require_empty()?;
        if receipt.disposition != HoldoutUseDispositionV1::Recorded
            || receipt.use_receipt.disposition != HoldoutUseDispositionV1::Recorded
            || receipt.head_digest != receipt.record_digest
            || receipt.sequence != anchor.record_count
            || receipt.authority.grants_any()
            || receipt.use_receipt.authority.grants_any()
        {
            return Err(Error::Binding);
        }
        let claim = ProductOriginalConsumptionV1 {
            sequence: receipt.sequence,
            record_digest: receipt.record_digest,
            use_digest: receipt.use_receipt.use_digest,
            issue_generation: anchor.fence_generation,
            issue_state_digest: anchor.state_digest,
        };
        let payload = frames::claim_bytes(claim)?;
        let (frame, digest) =
            frames::frame(&self.binding, Digest32::ZERO, frames::CLAIM, &payload)?;
        self.append(&frame)?;
        self.state.claim = Some(claim);
        self.state.claim_digest = Some(digest);
        Ok(())
    }

    pub(crate) fn store_original(
        &mut self,
        inputs: &TemporalComparisonInputsV1,
    ) -> Result<(), Error> {
        self.check()?;
        let previous = self.state.claim_digest.ok_or(Error::Pending)?;
        if self.state.inputs.is_some() {
            return Err(Error::AlreadyInitialized);
        }
        let payload = original_inputs_codec::encode(inputs)?;
        let (frame, digest) = frames::frame(&self.binding, previous, frames::RESULT, &payload)?;
        self.append(&frame)?;
        self.state.inputs = Some(payload);
        self.state.result_digest = Some(digest);
        Ok(())
    }

    fn check(&mut self) -> Result<(), Error> {
        self.file.check_process().map_err(io_error)?;
        if self.poisoned {
            return Err(Error::Poisoned);
        }
        match self.file.metadata() {
            Ok(metadata) if metadata.len() == self.length => Ok(()),
            _ => {
                self.poisoned = true;
                Err(Error::Indeterminate)
            }
        }
    }

    fn append(&mut self, frame: &[u8]) -> Result<(), Error> {
        self.check()?;
        let next = self
            .length
            .checked_add(frame.len() as u64)
            .filter(|length| *length <= frames::MAX_FILE_BYTES as u64)
            .ok_or(Error::Capacity)?;
        let written = self
            .file
            .seek(SeekFrom::Start(self.length))
            .and_then(|_| self.file.write_all(frame))
            .and_then(|()| self.file.sync_all());
        self.complete_append(written, next)
    }

    fn complete_append(&mut self, written: std::io::Result<()>, next: u64) -> Result<(), Error> {
        if written.is_err() {
            self.poisoned = true;
            return Err(Error::Indeterminate);
        }
        self.length = next;
        Ok(())
    }
}

fn acquire(file: File) -> Result<HoldoutFileLock, Error> {
    if !file.metadata().map_err(io_error)?.is_file() {
        return Err(Error::NotRegular);
    }
    HoldoutFileLock::acquire(file).map_err(|error| match error {
        TryLockError::WouldBlock => Error::Busy,
        TryLockError::Error(error) => io_error(error),
    })
}

#[cfg(test)]
#[path = "original_result_file_controls.rs"]
pub(crate) mod controls;
