//! Bounded owner-local publication journal. Storage observations grant no authority.
//!
//! The host supplies an already-authorized regular file and namespace binding,
//! retains checkpoints independently, and provides containing-directory durability.
//! An exclusive OS lock coordinates cooperating owners on this filesystem only.
//! The host must transfer exclusive access to this open file description;
//! cloned or aliased reads, seeks, writes and lock operations are excluded while owned.
//! This adapter neither verifies evaluator signatures nor restores private seals.

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;
use codex_hepta_types::canonical_validate_v1;

use crate::ProductEvidenceSinkErrorV1;
use crate::ProductQualificationEvidenceSinkV1;
use crate::SignedEvaluationDecisionV1;
use crate::holdout_file_lock::HoldoutFileLock;

#[path = "product_publication_codec.rs"]
mod codec;

const MAGIC: &[u8; 8] = b"HEPTQP01";
const HEADER_BYTES: usize = 72;
const FRAME_PREFIX: usize = 72;
const MAX_FILE_BYTES: u64 = 32 * 1024 * 1024;
const MAX_RECORDS: usize = 1024;
const RECORD_DOMAIN: &[u8] = b"hepta.intelligence-eval.product-publication-record.v1";

/// A minimum prefix retained by the trusted host outside this journal's backups.
/// Supplying a checkpoint does not authenticate its provenance.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductPublicationCheckpointV1 {
    pub binding: Digest32,
    pub sequence: u64,
    pub head_digest: Digest32,
}

/// Evidence of a local durable storage operation, not a qualification or FinalUse token.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductPublicationObservationV1 {
    pub execution_digest: Digest32,
    pub decision_digest: Digest32,
    pub checkpoint: ProductPublicationCheckpointV1,
}

impl ProductPublicationObservationV1 {
    pub fn publication_digest(self) -> Digest32 {
        self.checkpoint.head_digest
    }
}

/// `NotObserved` describes this validated local prefix, not global nonpublication.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductPublicationLookupV1 {
    Published(ProductPublicationObservationV1),
    NotObserved(ProductPublicationCheckpointV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductPublicationStoreErrorV1 {
    Binding,
    NotRegular,
    Busy,
    AlreadyInitialized,
    InvalidDecision,
    Conflict,
    Corrupt,
    Rollback,
    Capacity,
    Indeterminate,
    Io(io::ErrorKind),
}

impl fmt::Display for ProductPublicationStoreErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductPublicationStoreErrorV1 {}

struct Record {
    decision: Vec<u8>,
    observation: ProductPublicationObservationV1,
}

/// A bounded `ProductQualificationEvidenceSinkV1` for one host-owned namespace.
/// I/O uncertainty poisons the handle; recovery never truncates or repairs a log.
pub struct LockedFileProductEvidenceSinkV1 {
    file: HoldoutFileLock,
    checkpoint: ProductPublicationCheckpointV1,
    records: BTreeMap<Digest32, Record>,
    length: u64,
    poisoned: bool,
}

type Error = ProductPublicationStoreErrorV1;

impl LockedFileProductEvidenceSinkV1 {
    /// Initialize an empty, authorized file. The caller retains the returned
    /// checkpoint independently, and updates that minimum after publication,
    /// before relying on rollback detection for the corresponding prefix.
    pub fn create(file: File, binding: Digest32) -> Result<Self, Error> {
        let mut file = acquire(file, binding)?;
        if file.metadata().map_err(io_error)?.len() != 0 {
            return Err(Error::AlreadyInitialized);
        }
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(binding.as_array());
        let head_digest = Digest32::of_bytes(&header);
        if head_digest.is_zero() {
            return Err(Error::Corrupt);
        }
        header.extend_from_slice(head_digest.as_array());
        file.seek(SeekFrom::Start(0)).map_err(io_error)?;
        file.write_all(&header)
            .and_then(|()| file.sync_all())
            .map_err(|_| Error::Indeterminate)?;
        Ok(Self {
            file,
            checkpoint: ProductPublicationCheckpointV1 {
                binding,
                sequence: 0,
                head_digest,
            },
            records: BTreeMap::new(),
            length: HEADER_BYTES as u64,
            poisoned: false,
        })
    }

    /// The mandatory minimum must come from independent trusted host state,
    /// never from the file being recovered. Failure is unknown, not absence.
    pub fn recover(
        file: File,
        binding: Digest32,
        minimum: ProductPublicationCheckpointV1,
    ) -> Result<Self, Error> {
        if minimum.binding != binding || minimum.head_digest.is_zero() {
            return Err(Error::Binding);
        }
        let mut file = acquire(file, binding)?;
        let length = file.metadata().map_err(io_error)?.len();
        if length > MAX_FILE_BYTES {
            return Err(Error::Capacity);
        }
        file.seek(SeekFrom::Start(0)).map_err(io_error)?;
        let mut bytes = Vec::new();
        (&mut *file)
            .take(MAX_FILE_BYTES + 1)
            .read_to_end(&mut bytes)
            .map_err(io_error)?;
        if bytes.len() as u64 != length
            || bytes.len() < HEADER_BYTES
            || &bytes[..8] != MAGIC
            || &bytes[8..40] != binding.as_array()
            || &bytes[40..HEADER_BYTES] != Digest32::of_bytes(&bytes[..40]).as_array()
        {
            return Err(Error::Corrupt);
        }
        let mut checkpoint = ProductPublicationCheckpointV1 {
            binding,
            sequence: 0,
            head_digest: read_digest(&bytes[40..HEADER_BYTES])?,
        };
        let mut witnessed = checkpoint == minimum;
        let mut records = BTreeMap::new();
        let mut cursor = HEADER_BYTES;
        while cursor < bytes.len() {
            if records.len() >= MAX_RECORDS {
                return Err(Error::Capacity);
            }
            let raw: [u8; 4] = bytes
                .get(cursor..cursor + 4)
                .ok_or(Error::Corrupt)?
                .try_into()
                .map_err(|_| Error::Corrupt)?;
            let count = u32::from_be_bytes(raw) as usize;
            if !(FRAME_PREFIX + 1..=FRAME_PREFIX + codec::MAX_DECISION_BYTES).contains(&count) {
                return Err(Error::Capacity);
            }
            cursor += 4;
            let payload = bytes.get(cursor..cursor + count).ok_or(Error::Corrupt)?;
            cursor += count;
            let head_digest = read_digest(bytes.get(cursor..cursor + 32).ok_or(Error::Corrupt)?)?;
            cursor += 32;
            let sequence = u64::from_be_bytes(payload[..8].try_into().map_err(|_| Error::Corrupt)?);
            let execution = read_digest(&payload[40..FRAME_PREFIX])?;
            if sequence != checkpoint.sequence + 1
                || &payload[8..40] != checkpoint.head_digest.as_array()
                || head_digest != record_digest(binding, payload)
                || head_digest.is_zero()
                || execution.is_zero()
                || records.contains_key(&execution)
            {
                return Err(Error::Corrupt);
            }
            let decision = &payload[FRAME_PREFIX..];
            let decision_digest = canonical_validate_v1(decision).map_err(|_| Error::Corrupt)?;
            checkpoint.sequence = sequence;
            checkpoint.head_digest = head_digest;
            records.insert(
                execution,
                Record {
                    decision: decision.to_vec(),
                    observation: ProductPublicationObservationV1 {
                        execution_digest: execution,
                        decision_digest,
                        checkpoint,
                    },
                },
            );
            witnessed |= checkpoint == minimum;
        }
        if !witnessed || checkpoint.sequence < minimum.sequence {
            return Err(Error::Rollback);
        }
        file.sync_all().map_err(|_| Error::Indeterminate)?;
        Ok(Self {
            file,
            checkpoint,
            records,
            length,
            poisoned: false,
        })
    }

    pub fn checkpoint(&mut self) -> Result<ProductPublicationCheckpointV1, Error> {
        self.check_available()?;
        Ok(self.checkpoint)
    }

    /// Match the same execution and every decision field, including ordered
    /// failed metrics. This never constructs a private qualification seal.
    pub fn lookup(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<ProductPublicationLookupV1, Error> {
        self.check_available()?;
        if execution.is_zero() {
            return Err(Error::Binding);
        }
        let encoded = codec::encode(decision)?;
        match self.records.get(&execution) {
            Some(record) if record.decision == encoded => {
                Ok(ProductPublicationLookupV1::Published(record.observation))
            }
            Some(_) => Err(Error::Conflict),
            None => Ok(ProductPublicationLookupV1::NotObserved(self.checkpoint)),
        }
    }

    fn check_available(&mut self) -> Result<(), Error> {
        if !self.file.belongs_to_current_process() {
            self.poisoned = true;
            return Err(Error::Indeterminate);
        }
        if self.poisoned {
            return Err(Error::Indeterminate);
        }
        if self.file.metadata().map(|meta| meta.len()).ok() != Some(self.length) {
            self.poisoned = true;
            return Err(Error::Indeterminate);
        }
        Ok(())
    }
}

impl ProductQualificationEvidenceSinkV1 for LockedFileProductEvidenceSinkV1 {
    fn persist(
        &mut self,
        execution: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        match self.lookup(execution, decision).map_err(sink_error)? {
            ProductPublicationLookupV1::Published(observation) => {
                return Ok(observation.publication_digest());
            }
            ProductPublicationLookupV1::NotObserved(_) => {}
        }
        let encoded = codec::encode(decision).map_err(sink_error)?;
        let mut payload = (self.checkpoint.sequence + 1).to_be_bytes().to_vec();
        payload.extend_from_slice(self.checkpoint.head_digest.as_array());
        payload.extend_from_slice(execution.as_array());
        payload.extend_from_slice(&encoded);
        let digest = record_digest(self.checkpoint.binding, &payload);
        let mut frame = (payload.len() as u32).to_be_bytes().to_vec();
        frame.extend_from_slice(&payload);
        frame.extend_from_slice(digest.as_array());
        let next_length = self.length + frame.len() as u64;
        if self.records.len() >= MAX_RECORDS || next_length > MAX_FILE_BYTES || digest.is_zero() {
            return Err(ProductEvidenceSinkErrorV1::Rejected);
        }
        if self.file.seek(SeekFrom::Start(self.length)).is_err()
            || self.file.write_all(&frame).is_err()
            || self.file.sync_all().is_err()
        {
            self.poisoned = true;
            return Err(ProductEvidenceSinkErrorV1::Indeterminate);
        }
        self.checkpoint.sequence += 1;
        self.checkpoint.head_digest = digest;
        self.length = next_length;
        self.records.insert(
            execution,
            Record {
                observation: ProductPublicationObservationV1 {
                    execution_digest: execution,
                    decision_digest: Digest32::of_bytes(&encoded),
                    checkpoint: self.checkpoint,
                },
                decision: encoded,
            },
        );
        Ok(digest)
    }
}

fn acquire(file: File, binding: Digest32) -> Result<HoldoutFileLock, Error> {
    if binding.is_zero() {
        return Err(Error::Binding);
    }
    if !file.metadata().map_err(io_error)?.is_file() {
        return Err(Error::NotRegular);
    }
    HoldoutFileLock::acquire(file).map_err(|error| match error {
        TryLockError::WouldBlock => Error::Busy,
        TryLockError::Error(error) => io_error(error),
    })
}

fn read_digest(bytes: &[u8]) -> Result<Digest32, Error> {
    bytes
        .try_into()
        .map(Digest32::from_array)
        .map_err(|_| Error::Corrupt)
}

fn record_digest(binding: Digest32, payload: &[u8]) -> Digest32 {
    Digest32::of_parts(&[RECORD_DOMAIN, binding.as_array(), payload])
}

fn io_error(error: io::Error) -> Error {
    Error::Io(error.kind())
}

fn sink_error(error: Error) -> ProductEvidenceSinkErrorV1 {
    match error {
        Error::Indeterminate => ProductEvidenceSinkErrorV1::Indeterminate,
        Error::Busy | Error::Io(_) => ProductEvidenceSinkErrorV1::Unavailable,
        Error::Binding
        | Error::NotRegular
        | Error::AlreadyInitialized
        | Error::InvalidDecision
        | Error::Conflict
        | Error::Corrupt
        | Error::Rollback
        | Error::Capacity => ProductEvidenceSinkErrorV1::Rejected,
    }
}

#[cfg(test)]
#[path = "product_publication_tests.rs"]
pub(crate) mod tests;
