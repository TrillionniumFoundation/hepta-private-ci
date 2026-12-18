//! Complete post-journal results under the existing private-owner File contract.
//!
//! HPTNTR01 is not the old HPTNOR01 prepared-operation format. A terminal frame
//! is written only after its sparse journal commit and final measurement cut.
//! Partial terminal frames are therefore unavailable results, never repairable
//! preparations. The caller retains the independent witness and full profile.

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
use crate::NeuronTickInputV1;
use crate::SparseTick;

#[path = "terminal_store_codec.rs"]
mod codec;
use codec::TerminalRecordDto;

#[derive(Clone, Copy)]
pub(crate) enum TerminalOpenMode {
    Bootstrap,
    Recover,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronTerminalStoreErrorV1 {
    Busy,
    InvalidLimit,
    NotRegular,
    ContextMismatch,
    Corrupt,
    Capacity,
    Conflict,
    IncompleteResult,
    Indeterminate,
    Poisoned,
    Disabled,
    UnsupportedSegment,
    Json,
    Io(std::io::ErrorKind),
}

impl std::fmt::Display for NeuronTerminalStoreErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for NeuronTerminalStoreErrorV1 {}

impl From<std::io::Error> for NeuronTerminalStoreErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}

const MAGIC: &[u8; 8] = b"HPTNTR01";
const HEADER_BYTES: usize = 144;
const FRAME_PREFIX_BYTES: usize = 4;
const FRAME_CHECKSUM_BYTES: usize = 32;
const MAX_FRAME_BYTES: usize = 1_048_576;
const MAX_TERMINAL_RECORDS: usize = 1024;
const MAX_VECTOR_VALUES: usize = 4096;

struct TerminalLockedFile(File);

impl TerminalLockedFile {
    fn acquire(file: File) -> Result<Self, NeuronTerminalStoreErrorV1> {
        if !file.metadata()?.is_file() {
            return Err(NeuronTerminalStoreErrorV1::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(NeuronTerminalStoreErrorV1::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}

impl Deref for TerminalLockedFile {
    type Target = File;

    fn deref(&self) -> &File {
        &self.0
    }
}

impl DerefMut for TerminalLockedFile {
    fn deref_mut(&mut self) -> &mut File {
        &mut self.0
    }
}

impl Drop for TerminalLockedFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct NeuronTerminalRecordV1 {
    pub(crate) input: NeuronTickInputV1,
    pub(crate) tick_id: StableId,
    pub(crate) input_digest: Digest32,
    pub(crate) expected: Option<JournalAnchor>,
    pub(crate) next: JournalAnchor,
    pub(crate) sparse_tick: SparseTick,
    pub(crate) output: NeuronRuntimeOutputV1,
}

pub(crate) struct NeuronTerminalStore {
    file: TerminalLockedFile,
    header: [u8; HEADER_BYTES],
    max_records: usize,
    records: Vec<NeuronTerminalRecordV1>,
    file_length: u64,
    history_digest: Digest32,
    poisoned: bool,
    ready: bool,
}

impl NeuronTerminalStore {
    #[cfg(test)]
    pub(crate) fn snapshot_bytes(&mut self) -> std::io::Result<Vec<u8>> {
        crate::journal_lock::snapshot_bytes(&mut self.file)
    }

    pub(crate) fn open(
        file: File,
        scope: JournalScope,
        generation: Generation,
        profile_digest: Digest32,
        max_records: usize,
        mode: TerminalOpenMode,
    ) -> Result<Self, NeuronTerminalStoreErrorV1> {
        if !(1..=MAX_TERMINAL_RECORDS).contains(&max_records) {
            return Err(NeuronTerminalStoreErrorV1::InvalidLimit);
        }
        if scope.scope_digest.is_zero()
            || scope.objective_digest.is_zero()
            || profile_digest.is_zero()
        {
            return Err(NeuronTerminalStoreErrorV1::ContextMismatch);
        }
        let mut file = TerminalLockedFile::acquire(file)?;
        let header = encode_header(scope, generation, profile_digest);
        let mut length = file.metadata()?.len();
        file.seek(SeekFrom::Start(/*offset*/ 0))?;
        if length == 0 {
            if !matches!(mode, TerminalOpenMode::Bootstrap) {
                return Err(NeuronTerminalStoreErrorV1::IncompleteResult);
            }
            file.write_all(&header)
                .map_err(|_| NeuronTerminalStoreErrorV1::Indeterminate)?;
            file.sync_all()
                .map_err(|_| NeuronTerminalStoreErrorV1::Indeterminate)?;
            length = HEADER_BYTES as u64;
        } else {
            if length < HEADER_BYTES as u64 {
                return Err(NeuronTerminalStoreErrorV1::IncompleteResult);
            }
            let mut actual = [0_u8; HEADER_BYTES];
            file.read_exact(&mut actual)?;
            if actual != header {
                return Err(NeuronTerminalStoreErrorV1::ContextMismatch);
            }
        }
        let max_length = HEADER_BYTES as u64
            + max_records as u64
                * (FRAME_PREFIX_BYTES + MAX_FRAME_BYTES + FRAME_CHECKSUM_BYTES) as u64;
        if length > max_length {
            return Err(NeuronTerminalStoreErrorV1::Capacity);
        }
        let mut position = HEADER_BYTES as u64;
        let mut history_digest = Digest32::of_bytes(&header);
        let mut records = Vec::new();
        let mut tick_ids = BTreeSet::new();
        while position < length {
            if records.len() >= max_records {
                return Err(NeuronTerminalStoreErrorV1::Capacity);
            }
            let (payload, frame_length, frame_digest) = read_frame(&mut file, length - position)?;
            let dto: TerminalRecordDto =
                serde_json::from_slice(&payload).map_err(|_| NeuronTerminalStoreErrorV1::Json)?;
            let record = dto.into_record()?;
            validate_record(records.last(), &record, &mut tick_ids)?;
            records.push(record);
            history_digest =
                Digest32::of_parts(&[history_digest.as_array(), frame_digest.as_array()]);
            position += frame_length;
        }
        if file.metadata()?.len() != length {
            return Err(NeuronTerminalStoreErrorV1::Indeterminate);
        }
        if matches!(mode, TerminalOpenMode::Bootstrap) && !records.is_empty() {
            return Err(NeuronTerminalStoreErrorV1::Conflict);
        }
        Ok(Self {
            file,
            header,
            max_records,
            records,
            file_length: length,
            history_digest,
            poisoned: false,
            ready: matches!(mode, TerminalOpenMode::Bootstrap),
        })
    }

    /// The private owner compares the complete original description, never a
    /// replacement pathname. Any observed mismatch permanently fences this handle.
    pub(crate) fn verify_current(&mut self) -> Result<(), NeuronTerminalStoreErrorV1> {
        self.ensure_healthy()?;
        let result = (|| {
            let cursor = self.file.stream_position()?;
            let actual = (|| {
                if self.file.metadata()?.len() != self.file_length {
                    return Err(NeuronTerminalStoreErrorV1::Corrupt);
                }
                self.file.seek(SeekFrom::Start(/*offset*/ 0))?;
                let mut header = [0_u8; HEADER_BYTES];
                self.file.read_exact(&mut header)?;
                if header != self.header {
                    return Err(NeuronTerminalStoreErrorV1::ContextMismatch);
                }
                let mut position = HEADER_BYTES as u64;
                let mut history = Digest32::of_bytes(&header);
                for _ in &self.records {
                    let (_, length, digest) =
                        read_frame(&mut self.file, self.file_length - position)?;
                    position += length;
                    history = Digest32::of_parts(&[history.as_array(), digest.as_array()]);
                }
                if position != self.file_length
                    || self.file.metadata()?.len() != self.file_length
                    || history != self.history_digest
                {
                    return Err(NeuronTerminalStoreErrorV1::Corrupt);
                }
                Ok(())
            })();
            let restored = self.file.seek(SeekFrom::Start(cursor));
            match (actual, restored) {
                (Err(error), _) => Err(error),
                (_, Err(error)) => Err(error.into()),
                (Ok(()), Ok(position)) if position == cursor => Ok(()),
                (Ok(()), Ok(_)) => Err(NeuronTerminalStoreErrorV1::Indeterminate),
            }
        })();
        if result.is_err() {
            self.poisoned = true;
        }
        result
    }

    pub(crate) fn ensure_ready(&mut self) -> Result<(), NeuronTerminalStoreErrorV1> {
        self.ensure_healthy()?;
        if !self.ready {
            return Err(NeuronTerminalStoreErrorV1::IncompleteResult);
        }
        self.verify_current()
    }

    pub(crate) fn ensure_new(
        &mut self,
        tick_id: &StableId,
    ) -> Result<(), NeuronTerminalStoreErrorV1> {
        self.ensure_ready()?;
        if self.records.len() >= self.max_records {
            return Err(NeuronTerminalStoreErrorV1::Capacity);
        }
        if self.records.iter().any(|record| &record.tick_id == tick_id) {
            return Err(NeuronTerminalStoreErrorV1::Conflict);
        }
        Ok(())
    }

    pub(crate) fn records(&self) -> Result<&[NeuronTerminalRecordV1], NeuronTerminalStoreErrorV1> {
        self.ensure_healthy()?;
        Ok(&self.records)
    }

    /// Called only after every terminal result and the actual complete journal
    /// have been checked under the full binding and independent witness.
    /// This never truncates or reconstructs a terminal frame.
    pub(crate) fn finish_recovery(&mut self) -> Result<(), NeuronTerminalStoreErrorV1> {
        self.verify_current()?;
        self.poisoned = true;
        self.file
            .sync_data()
            .map_err(|_| NeuronTerminalStoreErrorV1::Indeterminate)?;
        self.poisoned = false;
        self.verify_current()?;
        self.ready = true;
        Ok(())
    }

    /// The journal has already committed. Every failure fences this handle,
    /// including failures that occur before the first terminal byte is written.
    pub(crate) fn append_after_commit(
        &mut self,
        record: NeuronTerminalRecordV1,
    ) -> Result<(), NeuronTerminalStoreErrorV1> {
        let prepared = (|| {
            self.ensure_new(&record.tick_id)?;
            let mut tick_ids = self
                .records
                .iter()
                .map(|item| item.tick_id.clone())
                .collect::<BTreeSet<_>>();
            validate_record(self.records.last(), &record, &mut tick_ids)?;
            let payload = serde_json::to_vec(&TerminalRecordDto::from_record(&record))
                .map_err(|_| NeuronTerminalStoreErrorV1::Json)?;
            if payload.is_empty() || payload.len() > MAX_FRAME_BYTES {
                return Err(NeuronTerminalStoreErrorV1::Capacity);
            }
            let length = u32::try_from(payload.len())
                .map_err(|_| NeuronTerminalStoreErrorV1::Capacity)?
                .to_be_bytes();
            let checksum = Digest32::of_bytes(&payload);
            let digest = Digest32::of_parts(&[&length, &payload, checksum.as_array()]);
            Ok((payload, length, checksum, digest))
        })();
        self.poisoned = true;
        let (payload, length, checksum, frame_digest) = prepared?;
        if self.file.seek(SeekFrom::End(/*offset*/ 0))? != self.file_length {
            return Err(NeuronTerminalStoreErrorV1::Corrupt);
        }
        self.file
            .write_all(&length)
            .and_then(|()| self.file.write_all(&payload))
            .and_then(|()| self.file.write_all(checksum.as_array()))
            .map_err(|_| NeuronTerminalStoreErrorV1::Indeterminate)?;
        self.file
            .sync_data()
            .map_err(|_| NeuronTerminalStoreErrorV1::Indeterminate)?;
        self.file_length += (FRAME_PREFIX_BYTES + payload.len() + FRAME_CHECKSUM_BYTES) as u64;
        self.history_digest =
            Digest32::of_parts(&[self.history_digest.as_array(), frame_digest.as_array()]);
        self.records.push(record);
        self.poisoned = false;
        self.verify_current()
    }

    pub(crate) fn poison(&mut self) {
        self.poisoned = true;
    }

    fn ensure_healthy(&self) -> Result<(), NeuronTerminalStoreErrorV1> {
        if self.poisoned {
            Err(NeuronTerminalStoreErrorV1::Poisoned)
        } else {
            Ok(())
        }
    }
}

fn read_frame(
    file: &mut TerminalLockedFile,
    remaining: u64,
) -> Result<(Vec<u8>, u64, Digest32), NeuronTerminalStoreErrorV1> {
    if remaining < (FRAME_PREFIX_BYTES + FRAME_CHECKSUM_BYTES) as u64 {
        return Err(NeuronTerminalStoreErrorV1::IncompleteResult);
    }
    let mut length_bytes = [0_u8; FRAME_PREFIX_BYTES];
    file.read_exact(&mut length_bytes)?;
    let length = usize::try_from(u32::from_be_bytes(length_bytes))
        .map_err(|_| NeuronTerminalStoreErrorV1::Capacity)?;
    if length == 0 || length > MAX_FRAME_BYTES {
        return Err(NeuronTerminalStoreErrorV1::Capacity);
    }
    let frame_length = (FRAME_PREFIX_BYTES + length + FRAME_CHECKSUM_BYTES) as u64;
    if frame_length > remaining {
        return Err(NeuronTerminalStoreErrorV1::IncompleteResult);
    }
    let mut payload = vec![0_u8; length];
    file.read_exact(&mut payload)?;
    let mut checksum = [0_u8; FRAME_CHECKSUM_BYTES];
    file.read_exact(&mut checksum)?;
    if Digest32::of_bytes(&payload).as_array() != &checksum {
        return Err(NeuronTerminalStoreErrorV1::Corrupt);
    }
    let digest = Digest32::of_parts(&[&length_bytes, &payload, &checksum]);
    Ok((payload, frame_length, digest))
}

fn encode_header(
    scope: JournalScope,
    generation: Generation,
    profile_digest: Digest32,
) -> [u8; HEADER_BYTES] {
    let mut bytes = Vec::with_capacity(HEADER_BYTES);
    bytes.extend_from_slice(MAGIC);
    bytes.extend_from_slice(scope.scope_digest.as_array());
    bytes.extend_from_slice(scope.objective_digest.as_array());
    bytes.extend_from_slice(&generation.get().to_be_bytes());
    bytes.extend_from_slice(profile_digest.as_array());
    let checksum = Digest32::of_bytes(&bytes);
    bytes.extend_from_slice(checksum.as_array());
    let mut output = [0_u8; HEADER_BYTES];
    output.copy_from_slice(&bytes);
    output
}

fn validate_record(
    previous: Option<&NeuronTerminalRecordV1>,
    record: &NeuronTerminalRecordV1,
    tick_ids: &mut BTreeSet<StableId>,
) -> Result<(), NeuronTerminalStoreErrorV1> {
    if !tick_ids.insert(record.tick_id.clone())
        || record.input.tick_id != record.tick_id
        || record
            .input
            .semantic_digest()
            .map_err(|_| NeuronTerminalStoreErrorV1::Corrupt)?
            != record.input_digest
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
        return Err(NeuronTerminalStoreErrorV1::Corrupt);
    }
    if record
        .expected
        .map_or(record.next.sequence != 1, |expected| {
            expected.sequence.checked_add(/*rhs*/ 1) != Some(record.next.sequence)
        })
    {
        return Err(NeuronTerminalStoreErrorV1::Corrupt);
    }
    match previous {
        None if record.expected.is_some() => return Err(NeuronTerminalStoreErrorV1::Corrupt),
        Some(previous) if record.expected != Some(previous.next) => {
            return Err(NeuronTerminalStoreErrorV1::Corrupt);
        }
        _ => {}
    }
    record
        .output
        .model_runtime
        .semantic_digest()
        .map_err(|_| NeuronTerminalStoreErrorV1::Corrupt)?;
    Ok(())
}
