//! One request's non-authorizing acquisition-attempt fact.
//!
//! The host owns the stable request-to-file mapping and must durably establish
//! its directory entry before use. Never replace, truncate or select a fresh
//! file to retry an unresolved request. This is not an anti-rollback oracle.
//! Each contender must independently open the original file. Cloned, duplicated
//! or inherited aliases must not concurrently lock/unlock, seek or write it.

use std::fmt;
use std::fs::File;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;

const MAGIC: &[u8; 8] = b"HNFACQ02";
const RECORD_BYTES: usize = 40;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronFeatureAcquisitionFenceErrorV2 {
    Busy,
    NotRegular,
    BindingMismatch,
    Corrupt,
    AlreadyAttempted,
    Io(std::io::ErrorKind),
}

impl fmt::Display for NeuronFeatureAcquisitionFenceErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for NeuronFeatureAcquisitionFenceErrorV2 {}

impl From<std::io::Error> for NeuronFeatureAcquisitionFenceErrorV2 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}

pub(super) struct AcquisitionFenceV2 {
    file: File,
    record: [u8; RECORD_BYTES],
    attempted: bool,
}

impl AcquisitionFenceV2 {
    pub(super) fn open(
        mut file: File,
        plan_digest: Digest32,
    ) -> Result<Self, NeuronFeatureAcquisitionFenceErrorV2> {
        if plan_digest.is_zero() {
            return Err(NeuronFeatureAcquisitionFenceErrorV2::BindingMismatch);
        }
        if !file.metadata()?.is_file() {
            return Err(NeuronFeatureAcquisitionFenceErrorV2::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => {
                return Err(NeuronFeatureAcquisitionFenceErrorV2::Busy);
            }
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }
        let mut record = [0; RECORD_BYTES];
        record[..8].copy_from_slice(MAGIC);
        record[8..].copy_from_slice(plan_digest.as_array());
        let attempted = match file.metadata()?.len() {
            0 => false,
            size if size == RECORD_BYTES as u64 => {
                let mut observed = [0; RECORD_BYTES];
                file.seek(SeekFrom::Start(0))?;
                file.read_exact(&mut observed)?;
                if &observed[..8] != MAGIC {
                    return Err(NeuronFeatureAcquisitionFenceErrorV2::Corrupt);
                }
                if observed != record {
                    return Err(NeuronFeatureAcquisitionFenceErrorV2::BindingMismatch);
                }
                true
            }
            _ => return Err(NeuronFeatureAcquisitionFenceErrorV2::Corrupt),
        };
        Ok(Self {
            file,
            record,
            attempted,
        })
    }

    pub(super) fn has_attempt(&self) -> bool {
        self.attempted
    }

    /// Mark before any issuer contact. Uncertain writes poison this instance;
    /// partial records are rejected on reopen, never repaired into fresh state.
    pub(super) fn record_attempt(&mut self) -> Result<(), NeuronFeatureAcquisitionFenceErrorV2> {
        if self.attempted {
            return Err(NeuronFeatureAcquisitionFenceErrorV2::AlreadyAttempted);
        }
        self.attempted = true;
        self.file.seek(SeekFrom::Start(0))?;
        self.file.write_all(&self.record)?;
        self.file.sync_all()?;
        Ok(())
    }
}
