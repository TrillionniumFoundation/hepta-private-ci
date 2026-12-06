//! Durable owner-operation results for canonical neuron ticks.
//!
//! A sparse checkpoint is not the complete owner result. This append-only store
//! freezes the full runtime configuration and retains the exact model, signal,
//! calibration and resource result before the sparse journal is advanced. On
//! restart the owner can therefore finish the original operation identity
//! without executing the model again.

use std::collections::BTreeSet;
use std::fs::File;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::ops::Deref;
use std::ops::DerefMut;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::JournalAnchor;
use crate::JournalScope;
use crate::NeuronRuntimeOutputV1;
use crate::SparseTick;

#[path = "operation_store_codec.rs"]
mod codec;
use codec::OperationRecordDto;

#[derive(Clone, Copy)]
pub(crate) enum OperationRecovery {
    Bootstrap,
    Anchored(JournalAnchor),
    PendingFirst(JournalAnchor),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OperationStoreError {
    Busy,
    InvalidLimit,
    NotRegular,
    Corrupt,
    ContextMismatch,
    Capacity,
    Conflict,
    Indeterminate,
    Poisoned,
    Json,
    Io(std::io::ErrorKind),
}

impl std::fmt::Display for OperationStoreError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for OperationStoreError {}

impl From<std::io::Error> for OperationStoreError {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}

const MAGIC: &[u8; 8] = b"HPTNOR01";
const HEADER_BYTES: usize = 144;
const FRAME_PREFIX_BYTES: usize = 4;
const FRAME_CHECKSUM_BYTES: usize = 32;
const MAX_FRAME_BYTES: usize = 1_048_576;
pub(crate) const MAX_OPERATION_RECORDS: usize = 4096;
const MAX_VECTOR_VALUES: usize = 4096;

struct OperationLockedFile(File);

impl OperationLockedFile {
    fn acquire(file: File) -> Result<Self, OperationStoreError> {
        if !file.metadata()?.is_file() {
            return Err(OperationStoreError::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(OperationStoreError::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}

impl Deref for OperationLockedFile {
    type Target = File;

    fn deref(&self) -> &File {
        &self.0
    }
}

impl DerefMut for OperationLockedFile {
    fn deref_mut(&mut self) -> &mut File {
        &mut self.0
    }
}

impl Drop for OperationLockedFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct NeuronPreparedOperationV1 {
    pub tick_id: StableId,
    pub input_digest: Digest32,
    pub expected: Option<JournalAnchor>,
    pub next: JournalAnchor,
    pub sparse_tick: SparseTick,
    pub output: NeuronRuntimeOutputV1,
}

pub(crate) struct NeuronOperationStore {
    file: OperationLockedFile,
    max_records: usize,
    records: Vec<NeuronPreparedOperationV1>,
    poisoned: bool,
    incomplete_tail: Option<u64>,
    recovery_pending: bool,
}

impl NeuronOperationStore {
    pub(crate) fn open(
        file: File,
        scope: JournalScope,
        generation: Generation,
        config_digest: Digest32,
        max_records: usize,
        recovery: OperationRecovery,
    ) -> Result<Self, OperationStoreError> {
        if !(1..=MAX_OPERATION_RECORDS).contains(&max_records) {
            return Err(OperationStoreError::InvalidLimit);
        }
        if scope.scope_digest.is_zero()
            || scope.objective_digest.is_zero()
            || config_digest.is_zero()
        {
            return Err(OperationStoreError::ContextMismatch);
        }
        match recovery {
            OperationRecovery::Bootstrap => {}
            OperationRecovery::Anchored(anchor) | OperationRecovery::PendingFirst(anchor)
                if anchor.sequence == 0 || anchor.checkpoint_digest.is_zero() =>
            {
                return Err(OperationStoreError::Conflict);
            }
            OperationRecovery::PendingFirst(anchor) if anchor.sequence != 1 => {
                return Err(OperationStoreError::Conflict);
            }
            _ => {}
        }
        let mut file = OperationLockedFile::acquire(file)?;
        let header = encode_header(scope, generation, config_digest);
        let length = file.metadata()?.len();
        file.seek(SeekFrom::Start(0))?;
        if length == 0 {
            if !matches!(recovery, OperationRecovery::Bootstrap) {
                return Err(OperationStoreError::Conflict);
            }
            file.write_all(&header)
                .map_err(|_| OperationStoreError::Indeterminate)?;
            file.sync_all()
                .map_err(|_| OperationStoreError::Indeterminate)?;
        } else {
            if length < HEADER_BYTES as u64 {
                return Err(OperationStoreError::Corrupt);
            }
            let mut actual = [0_u8; HEADER_BYTES];
            file.read_exact(&mut actual)?;
            if actual != header {
                return Err(OperationStoreError::ContextMismatch);
            }
        }

        let length = file.metadata()?.len();
        let mut position = HEADER_BYTES as u64;
        let mut records = Vec::new();
        let mut tick_ids = BTreeSet::new();
        while position < length {
            let remaining = length
                .checked_sub(position)
                .ok_or(OperationStoreError::Corrupt)?;
            if remaining < (FRAME_PREFIX_BYTES + FRAME_CHECKSUM_BYTES) as u64 {
                break;
            }
            let mut length_bytes = [0_u8; FRAME_PREFIX_BYTES];
            file.read_exact(&mut length_bytes)?;
            let payload_length = usize::try_from(u32::from_be_bytes(length_bytes))
                .map_err(|_| OperationStoreError::Corrupt)?;
            if payload_length == 0 || payload_length > MAX_FRAME_BYTES {
                return Err(OperationStoreError::Corrupt);
            }
            let frame_length = FRAME_PREFIX_BYTES
                .checked_add(payload_length)
                .and_then(|value| value.checked_add(FRAME_CHECKSUM_BYTES))
                .ok_or(OperationStoreError::Corrupt)?;
            if u64::try_from(frame_length).map_err(|_| OperationStoreError::Corrupt)? > remaining {
                break;
            }
            let mut payload = vec![0_u8; payload_length];
            file.read_exact(&mut payload)?;
            let mut checksum = [0_u8; FRAME_CHECKSUM_BYTES];
            file.read_exact(&mut checksum)?;
            if Digest32::of_bytes(&payload).as_array() != &checksum {
                return Err(OperationStoreError::Corrupt);
            }
            let dto: OperationRecordDto =
                serde_json::from_slice(&payload).map_err(|_| OperationStoreError::Json)?;
            let record = dto.into_record()?;
            validate_record(records.last(), &record, &mut tick_ids)?;
            records.push(record);
            if records.len() > max_records {
                return Err(OperationStoreError::Capacity);
            }
            position = position
                .checked_add(u64::try_from(frame_length).map_err(|_| OperationStoreError::Corrupt)?)
                .ok_or(OperationStoreError::Corrupt)?;
        }
        let required = match recovery {
            OperationRecovery::Bootstrap if !records.is_empty() => {
                return Err(OperationStoreError::Conflict);
            }
            OperationRecovery::Bootstrap => None,
            OperationRecovery::PendingFirst(_) if records.len() != 1 => {
                return Err(OperationStoreError::Conflict);
            }
            OperationRecovery::Anchored(anchor) | OperationRecovery::PendingFirst(anchor) => {
                Some(anchor)
            }
        };
        if let Some(anchor) = required {
            let index = anchor
                .sequence
                .checked_sub(/*rhs*/ 1)
                .and_then(|sequence| usize::try_from(sequence).ok())
                .ok_or(OperationStoreError::Conflict)?;
            if records.get(index).map(|record| record.next) != Some(anchor) {
                return Err(OperationStoreError::Conflict);
            }
        }
        Ok(Self {
            file,
            max_records,
            records,
            poisoned: false,
            incomplete_tail: (position < length).then_some(position),
            recovery_pending: true,
        })
    }

    pub(crate) fn ensure_healthy(&self) -> Result<(), OperationStoreError> {
        if self.poisoned {
            Err(OperationStoreError::Poisoned)
        } else {
            Ok(())
        }
    }

    pub(crate) fn ensure_append_capacity(&self) -> Result<(), OperationStoreError> {
        self.ensure_healthy()?;
        if self.recovery_pending {
            return Err(OperationStoreError::Poisoned);
        }
        if self.records.len() >= self.max_records {
            return Err(OperationStoreError::Capacity);
        }
        Ok(())
    }

    /// Repair only after the owner has validated the independently anchored
    /// journal and the complete prepared result. Merely parsing a candidate
    /// operation file never authorizes mutation of its tail.
    pub(crate) fn finish_recovery(&mut self) -> Result<(), OperationStoreError> {
        self.ensure_healthy()?;
        if !self.recovery_pending {
            return Ok(());
        }
        self.poisoned = true;
        if let Some(position) = self.incomplete_tail {
            repair_incomplete_tail(&mut self.file, position)?;
        }
        self.file
            .sync_data()
            .map_err(|_| OperationStoreError::Indeterminate)?;
        self.incomplete_tail = None;
        self.recovery_pending = false;
        self.poisoned = false;
        Ok(())
    }

    pub(crate) fn records(&self) -> Result<&[NeuronPreparedOperationV1], OperationStoreError> {
        self.ensure_healthy()?;
        Ok(&self.records)
    }

    pub(crate) fn is_empty(&self) -> bool {
        self.records.is_empty()
    }

    pub(crate) fn latest(&self) -> Option<&NeuronPreparedOperationV1> {
        self.records.last()
    }

    pub(crate) fn find(&self, tick_id: &StableId) -> Option<&NeuronPreparedOperationV1> {
        self.records
            .iter()
            .find(|record| &record.tick_id == tick_id)
    }

    pub(crate) fn append(
        &mut self,
        record: NeuronPreparedOperationV1,
    ) -> Result<(), OperationStoreError> {
        self.ensure_append_capacity()?;
        let mut tick_ids = self
            .records
            .iter()
            .map(|item| item.tick_id.clone())
            .collect::<BTreeSet<_>>();
        validate_record(self.records.last(), &record, &mut tick_ids)?;
        let payload = serde_json::to_vec(&OperationRecordDto::from_record(&record))
            .map_err(|_| OperationStoreError::Json)?;
        if payload.is_empty() || payload.len() > MAX_FRAME_BYTES {
            return Err(OperationStoreError::Capacity);
        }
        let payload_length = u32::try_from(payload.len())
            .map_err(|_| OperationStoreError::Capacity)?
            .to_be_bytes();
        let checksum = Digest32::of_bytes(&payload);
        let expected_length = self.file.metadata()?.len();
        self.poisoned = true;
        if self.file.seek(SeekFrom::End(0))? != expected_length {
            return Err(OperationStoreError::Corrupt);
        }
        self.file
            .write_all(&payload_length)
            .and_then(|()| self.file.write_all(&payload))
            .and_then(|()| self.file.write_all(checksum.as_array()))
            .map_err(|_| OperationStoreError::Indeterminate)?;
        self.file
            .sync_data()
            .map_err(|_| OperationStoreError::Indeterminate)?;
        self.records.push(record);
        self.poisoned = false;
        Ok(())
    }

    pub(crate) fn contains_anchor(&self, anchor: JournalAnchor) -> bool {
        self.anchor_at(anchor.sequence) == Some(anchor)
    }

    pub(crate) fn is_descendant(&self, ancestor: JournalAnchor, current: JournalAnchor) -> bool {
        if ancestor.sequence > current.sequence {
            return false;
        }
        self.anchor_at(ancestor.sequence) == Some(ancestor)
            && self.anchor_at(current.sequence) == Some(current)
    }

    fn anchor_at(&self, sequence: u64) -> Option<JournalAnchor> {
        let index = sequence
            .checked_sub(/*rhs*/ 1)
            .and_then(|value| usize::try_from(value).ok())?;
        self.records.get(index).map(|record| record.next)
    }
}

fn repair_incomplete_tail(
    file: &mut OperationLockedFile,
    retained_length: u64,
) -> Result<(), OperationStoreError> {
    file.set_len(retained_length)
        .map_err(|_| OperationStoreError::Indeterminate)?;
    file.sync_all()
        .map_err(|_| OperationStoreError::Indeterminate)?;
    file.seek(SeekFrom::Start(retained_length))?;
    Ok(())
}

fn encode_header(
    scope: JournalScope,
    generation: Generation,
    config_digest: Digest32,
) -> [u8; HEADER_BYTES] {
    let mut bytes = Vec::with_capacity(HEADER_BYTES);
    bytes.extend_from_slice(MAGIC);
    bytes.extend_from_slice(scope.scope_digest.as_array());
    bytes.extend_from_slice(scope.objective_digest.as_array());
    bytes.extend_from_slice(&generation.get().to_be_bytes());
    bytes.extend_from_slice(config_digest.as_array());
    let checksum = Digest32::of_bytes(&bytes);
    bytes.extend_from_slice(checksum.as_array());
    let mut output = [0_u8; HEADER_BYTES];
    output.copy_from_slice(&bytes);
    output
}

fn validate_record(
    previous: Option<&NeuronPreparedOperationV1>,
    record: &NeuronPreparedOperationV1,
    tick_ids: &mut BTreeSet<StableId>,
) -> Result<(), OperationStoreError> {
    if !tick_ids.insert(record.tick_id.clone())
        || record.input_digest.is_zero()
        || record.next.sequence == 0
        || record.next.checkpoint_digest.is_zero()
        || record.sparse_tick.input_digest != record.input_digest
        || record.sparse_tick.sequence != record.next.sequence
        || record.output.tick.tick_id != record.tick_id
        || record.output.signal.signal_set_id != record.tick_id
        || record.output.tick.checkpoint_before
            != record
                .expected
                .map_or(Digest32::ZERO, |anchor| anchor.checkpoint_digest)
        || record.output.tick.checkpoint_after != record.next.checkpoint_digest
        || record.output.signal.authority.grants_any()
        || record.output.signal.signals_q24.len() > MAX_VECTOR_VALUES
        || record.sparse_tick.drive_q24.len() > MAX_VECTOR_VALUES
        || record.sparse_tick.prediction_q24.len() > MAX_VECTOR_VALUES
        || record.output.tick.active_indices.len() > MAX_VECTOR_VALUES
    {
        return Err(OperationStoreError::Corrupt);
    }
    if record
        .expected
        .map_or(record.next.sequence != 1, |expected| {
            expected.sequence.checked_add(/*rhs*/ 1) != Some(record.next.sequence)
        })
    {
        return Err(OperationStoreError::Corrupt);
    }
    match previous {
        None if record.expected.is_some() => return Err(OperationStoreError::Corrupt),
        Some(previous) if record.expected != Some(previous.next) => {
            return Err(OperationStoreError::Corrupt);
        }
        _ => {}
    }
    record
        .output
        .model_runtime
        .semantic_digest()
        .map_err(|_| OperationStoreError::Corrupt)?;
    Ok(())
}
