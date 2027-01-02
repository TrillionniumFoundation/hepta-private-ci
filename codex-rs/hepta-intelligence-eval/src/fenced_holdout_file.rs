//! Concrete locked-file CAS backend for the fenced final-holdout owner.
//!
//! One process keeps an exclusive OS file lock for the lifetime of this store.
//! On a shared filesystem whose locks and fsync are linearizable across hosts,
//! the same format can coordinate host failover. Recovery accepts an
//! independently retained minimum anchor and fails closed on rollback.
//! Every load and CAS replays the same physical grammar. Observed uncertainty
//! poisons this handle; the poison is not a persistent cross-process fence.

//! On Unix, constructors take sole cooperative lock-management authority.
//! Externally prelocked or active aliases are unsupported; passive references
//! are supported. Acquired locks are explicitly released on constructor error
//! and owner drop. Fork-inherited stores cannot perform operations.
//! Non-Unix owners also explicitly unlock on drop, without the Unix registry.
//! Explicit fixed-host read leases retain the same managed reservation until
//! the last read capability closes. Passive descriptor aliases never extend it.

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
use codex_hepta_types::StableId;

use crate::FinalHoldoutCasAnchorV1;
use crate::FinalHoldoutCasRecordV1;
use crate::FinalHoldoutCasStoreError;
use crate::FinalHoldoutCasStoreV1;
use crate::HoldoutWriterFenceV1;
use crate::closure::decode_holdout_plan;
use crate::closure::encode_holdout_plan;
use crate::holdout_envelope::HoldoutJournalSnapshotV2;
use crate::holdout_envelope::HoldoutJournalV2;
use crate::holdout_envelope::HoldoutPlanEnvelopeV2;
use crate::holdout_envelope::HoldoutUseEnvelopeV2;
use crate::holdout_file_lock::HoldoutFileLock;
use crate::paired_plan::decode_paired_plan;
use crate::paired_plan::encode_paired_plan;

#[path = "fenced_holdout_file_replay.rs"]
mod physical;

#[path = "fenced_holdout_current.rs"]
mod current;

const MAGIC: &[u8; 8] = b"HEPTFC01";
const HEADER: usize = 72;
const MAX_BYTES: u64 = 32 * 1024 * 1024;
const MAX_FRAME: usize = 4096;
const MAX_RECORDS: usize = 1_000_000;
const EVENT_FENCE: u8 = 0;
const EVENT_PLAN: u8 = 1;
const EVENT_PAIRED_PLAN: u8 = 2;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LockedFileCasErrorV1 {
    Binding,
    NotRegular,
    Busy,
    AlreadyInitialized,
    MissingHeader,
    Corrupt,
    Rollback,
    Capacity,
    Indeterminate,
    Io(io::ErrorKind),
}

impl fmt::Display for LockedFileCasErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for LockedFileCasErrorV1 {}

pub struct LockedFileFinalHoldoutCasStoreV1 {
    file: HoldoutFileLock,
    binding: Digest32,
    state: Option<FinalHoldoutCasRecordV1>,
    length: u64,
    history_digest: Digest32,
    poisoned: bool,
}

#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
#[path = "paired_holdout_consumption.rs"]
mod paired_consumption;
#[cfg(all(target_os = "linux", feature = "fixed-calibration-host"))]
pub(crate) use paired_consumption::HeldPairedConsumptionV1;

impl LockedFileFinalHoldoutCasStoreV1 {
    /// Takes sole cooperative lock-management authority over this file.
    ///
    /// On Unix, passive aliases are supported; externally prelocked files or
    /// active aliases that lock, unlock, write, or act as owners are unsupported.
    /// Successful acquisition is explicitly released on constructor error and
    /// owner drop when no explicit host read lease remains. Unlock failure
    /// quarantines the local reservation.
    /// Fork-inherited stores cannot perform operations. A child must exec before
    /// creating stores if the process registry was initialized before fork.
    pub fn create(file: File, binding: Digest32) -> Result<Self, LockedFileCasErrorV1> {
        let mut file = acquire(file, binding)?;
        if file.metadata().map_err(io_error)?.len() != 0 {
            return Err(LockedFileCasErrorV1::AlreadyInitialized);
        }
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(binding.as_array());
        header.extend_from_slice(Digest32::of_bytes(&header).as_array());
        file.seek(SeekFrom::Start(0)).map_err(io_error)?;
        file.write_all(&header)
            .and_then(|()| file.sync_all())
            .map_err(|_| LockedFileCasErrorV1::Indeterminate)?;
        let observed = current::read_physical(&mut file, binding, /*minimum*/ None)
            .map_err(|_| LockedFileCasErrorV1::Indeterminate)?;
        if observed.bytes != header || observed.state.is_some() {
            return Err(LockedFileCasErrorV1::Indeterminate);
        }
        Ok(Self {
            file,
            binding,
            state: observed.state,
            length: observed.bytes.len() as u64,
            history_digest: observed.history_digest,
            poisoned: false,
        })
    }

    /// Recover the original physical history against the retained minimum
    /// prefix. This never initializes, repairs or advances an external anchor.
    /// Takes sole cooperative lock-management authority over this file.
    ///
    /// On Unix, passive aliases are supported; externally prelocked files or
    /// active aliases that lock, unlock, write, or act as owners are unsupported.
    /// Successful acquisition is explicitly released on constructor error and
    /// owner drop when no explicit host read lease remains. Unlock failure
    /// quarantines the local reservation.
    /// Fork-inherited stores cannot perform operations. A child must exec before
    /// creating stores if the process registry was initialized before fork.
    pub fn recover(
        file: File,
        binding: Digest32,
        minimum: Option<FinalHoldoutCasAnchorV1>,
    ) -> Result<Self, LockedFileCasErrorV1> {
        let mut file = acquire(file, binding)?;
        let observed = current::read_physical(&mut file, binding, minimum)?;
        file.sync_all()
            .map_err(|_| LockedFileCasErrorV1::Indeterminate)?;
        if current::read_physical(&mut file, binding, minimum)?.bytes != observed.bytes {
            return Err(LockedFileCasErrorV1::Indeterminate);
        }
        Ok(Self {
            file,
            binding,
            state: observed.state,
            length: observed.bytes.len() as u64,
            history_digest: observed.history_digest,
            poisoned: false,
        })
    }

    /// Qualification-only physical bytes from the original locked file.
    /// The read is bounded (at most 8 MiB), keeps the lock and restores the
    /// cursor on success or failure. No cached state substitutes for a read.
    #[cfg(any(test, feature = "qualification-file-observation"))]
    pub fn qualification_file_bytes(
        &mut self,
        maximum_bytes: u64,
    ) -> Result<Vec<u8>, LockedFileCasErrorV1> {
        use crate::qualification_file_observation::ObservationError;

        self.file.check_process().map_err(io_error)?;

        if self.poisoned {
            return Err(LockedFileCasErrorV1::Indeterminate);
        }
        match crate::qualification_file_observation::read(&mut self.file, maximum_bytes) {
            Ok(bytes) => Ok(bytes),
            Err(ObservationError::Capacity) => Err(LockedFileCasErrorV1::Capacity),
            Err(ObservationError::Io(error)) => {
                self.poisoned = true;
                Err(io_error(error))
            }
        }
    }

    /// Last physically verified anchor, suitable as a retained recovery floor.
    /// This metadata accessor is not a fresh CURRENT read; load checks the file.
    /// Cached metadata only; not proof of current ownership after fork.
    #[must_use]
    pub fn anchor(&self) -> Option<FinalHoldoutCasAnchorV1> {
        self.state.as_ref().map(record_anchor)
    }

    fn require_current(&mut self) -> Result<current::PhysicalCurrent, FinalHoldoutCasStoreError> {
        if self.poisoned {
            return Err(FinalHoldoutCasStoreError::Indeterminate);
        }
        self.poisoned = true;
        let observed = current::read_physical(&mut self.file, self.binding, /*minimum*/ None);
        match observed {
            Ok(current)
                if current.bytes.len() as u64 == self.length
                    && current.history_digest == self.history_digest
                    && current.state == self.state =>
            {
                self.poisoned = false;
                Ok(current)
            }
            _ => {
                self.poisoned = true;
                Err(FinalHoldoutCasStoreError::Indeterminate)
            }
        }
    }
    #[cfg(test)]
    pub(crate) fn snapshot_bytes_for_test(&self) -> io::Result<Vec<u8>> {
        self.file.check_process()?;
        let mut file = &*self.file;
        let position = file.stream_position()?;
        let result = (|| {
            file.seek(SeekFrom::Start(0))?;
            let mut bytes = Vec::new();
            (&mut file).take(MAX_BYTES + 1).read_to_end(&mut bytes)?;
            if bytes.len() as u64 > MAX_BYTES {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "holdout test snapshot exceeds store limit",
                ));
            }
            Ok(bytes)
        })();
        file.seek(SeekFrom::Start(position))?;
        result
    }
}

impl FinalHoldoutCasStoreV1 for LockedFileFinalHoldoutCasStoreV1 {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<FinalHoldoutCasRecordV1>, FinalHoldoutCasStoreError> {
        self.file
            .check_process()
            .map_err(|_| FinalHoldoutCasStoreError::Rejected)?;
        if self.poisoned {
            return Err(FinalHoldoutCasStoreError::Indeterminate);
        }
        if binding != self.binding {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        let current = self.require_current()?;
        Ok(current.state)
    }

    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &FinalHoldoutCasRecordV1,
    ) -> Result<(), FinalHoldoutCasStoreError> {
        self.file
            .check_process()
            .map_err(|_| FinalHoldoutCasStoreError::Rejected)?;
        if self.poisoned {
            return Err(FinalHoldoutCasStoreError::Indeterminate);
        }
        if binding != self.binding || next.binding != binding {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        let current = self.require_current()?;
        next.validate(binding)
            .map_err(|_| FinalHoldoutCasStoreError::Rejected)?;
        let current_digest = current.state.as_ref().map(|record| record.state_digest);
        if current_digest != expected {
            return Err(FinalHoldoutCasStoreError::Conflict);
        }
        if current.state.as_ref().is_some_and(|record| record == next) {
            return self.require_current().map(|_| ());
        }
        let payload = transition_payload(current.state.as_ref(), next)
            .map_err(|_| FinalHoldoutCasStoreError::Rejected)?;
        if payload.len() > MAX_FRAME {
            return Err(FinalHoldoutCasStoreError::Rejected);
        }
        let next_length = self
            .length
            .checked_add(4)
            .and_then(|value| value.checked_add(payload.len() as u64))
            .and_then(|value| value.checked_add(32))
            .filter(|value| *value <= MAX_BYTES)
            .ok_or(FinalHoldoutCasStoreError::Rejected)?;
        let mut frame = (payload.len() as u32).to_be_bytes().to_vec();
        frame.extend_from_slice(&payload);
        frame.extend_from_slice(Digest32::of_bytes(&payload).as_array());
        let mut expected_bytes = current.bytes;
        expected_bytes.extend_from_slice(&frame);
        self.poisoned = true;
        let write = self
            .file
            .seek(SeekFrom::Start(self.length))
            .and_then(|_| self.file.write_all(&frame))
            .and_then(|()| self.file.sync_all());
        if write.is_err() {
            self.poisoned = true;
            return Err(FinalHoldoutCasStoreError::Indeterminate);
        }
        let observed = current::read_physical(&mut self.file, self.binding, /*minimum*/ None);
        match observed {
            Ok(current)
                if current.bytes == expected_bytes
                    && current.bytes.len() as u64 == next_length
                    && current.state.as_ref() == Some(next) =>
            {
                self.state = current.state;
                self.length = next_length;
                self.history_digest = current.history_digest;
                self.poisoned = false;
                Ok(())
            }
            _ => {
                self.poisoned = true;
                Err(FinalHoldoutCasStoreError::Indeterminate)
            }
        }
    }
}

/// Inspect the original CAS journal under a shared file lock. The independent
/// minimum anchor is mandatory: a well-formed rolled-back file is not current
/// evidence. This returns only the verified historical journal, never a writer
/// handle or a new fence, and performs no append, CAS, repair or sync operation.
/// The caller still authenticates every evaluation/Selector signature at its
/// fresh host time; this read alone grants no selection authority.
/// Requires a complete CrossFold history; paired or mixed journals are rejected
/// without discarding records or changing the retained history.
pub fn inspect_locked_file_final_holdout_v1(
    mut file: File,
    binding: Digest32,
    minimum: FinalHoldoutCasAnchorV1,
) -> Result<crate::FinalHoldoutJournalSnapshotV1, LockedFileCasErrorV1> {
    if binding.is_zero() || minimum.fence_generation == 0 || minimum.state_digest.is_zero() {
        return Err(LockedFileCasErrorV1::Binding);
    }
    if !file.metadata().map_err(io_error)?.is_file() {
        return Err(LockedFileCasErrorV1::NotRegular);
    }
    file.try_lock_shared().map_err(|error| match error {
        TryLockError::WouldBlock => LockedFileCasErrorV1::Busy,
        TryLockError::Error(error) => LockedFileCasErrorV1::Io(error.kind()),
    })?;
    let observed =
        read_and_replay_locked(&mut file, binding, Some(minimum)).and_then(|(state, length)| {
            if file.metadata().map_err(io_error)?.len() != length {
                return Err(LockedFileCasErrorV1::Corrupt);
            }
            Ok(state.ok_or(LockedFileCasErrorV1::Rollback)?.journal)
        });
    let unlocked = file.unlock().map_err(io_error);
    let journal = observed?;
    unlocked?;
    legacy_inspection_snapshot(journal)
}

fn legacy_inspection_snapshot(
    journal: HoldoutJournalSnapshotV2,
) -> Result<crate::FinalHoldoutJournalSnapshotV1, LockedFileCasErrorV1> {
    let records = journal
        .records
        .into_iter()
        .map(|record| {
            let (
                HoldoutPlanEnvelopeV2::CrossFold(plan),
                HoldoutUseEnvelopeV2::CrossFold(use_receipt),
            ) = (record.plan, record.use_receipt)
            else {
                return Err(LockedFileCasErrorV1::Corrupt);
            };
            Ok(crate::FinalHoldoutJournalRecordV1 {
                sequence: record.sequence,
                predecessor_head_digest: record.predecessor_head_digest,
                record_digest: record.record_digest,
                plan: *plan,
                use_receipt: *use_receipt,
            })
        })
        .collect::<Result<Vec<_>, LockedFileCasErrorV1>>()?;
    let legacy =
        crate::FinalHoldoutJournalV1::from_snapshot(crate::FinalHoldoutJournalSnapshotV1 {
            records,
            head_digest: journal.head_digest,
        })
        .map_err(|_| LockedFileCasErrorV1::Corrupt)?;
    Ok(legacy.snapshot())
}

fn read_and_replay_locked(
    file: &mut File,
    binding: Digest32,
    minimum: Option<FinalHoldoutCasAnchorV1>,
) -> Result<(Option<FinalHoldoutCasRecordV1>, u64), LockedFileCasErrorV1> {
    let length = file.metadata().map_err(io_error)?.len();
    if length > MAX_BYTES {
        return Err(LockedFileCasErrorV1::Capacity);
    }
    file.seek(SeekFrom::Start(0)).map_err(io_error)?;
    let mut bytes = Vec::new();
    (&mut *file)
        .take(MAX_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(io_error)?;
    if bytes.len() as u64 != length {
        return Err(LockedFileCasErrorV1::Corrupt);
    }
    if bytes.len() < HEADER {
        return Err(LockedFileCasErrorV1::MissingHeader);
    }
    if &bytes[..8] != MAGIC
        || &bytes[8..40] != binding.as_array()
        || &bytes[40..HEADER] != Digest32::of_bytes(&bytes[..40]).as_array()
    {
        return Err(LockedFileCasErrorV1::Corrupt);
    }

    let mut state: Option<FinalHoldoutCasRecordV1> = None;
    let mut minimum_witnessed = minimum.is_none();
    let mut cursor = HEADER;
    while cursor < bytes.len() {
        let raw = bytes
            .get(cursor..cursor + 4)
            .ok_or(LockedFileCasErrorV1::Corrupt)?;
        let count = u32::from_be_bytes([raw[0], raw[1], raw[2], raw[3]]) as usize;
        if !(1..=MAX_FRAME).contains(&count) {
            return Err(LockedFileCasErrorV1::Capacity);
        }
        cursor += 4;
        let payload = bytes
            .get(cursor..cursor + count)
            .ok_or(LockedFileCasErrorV1::Corrupt)?;
        cursor += count;
        let checksum = bytes
            .get(cursor..cursor + 32)
            .ok_or(LockedFileCasErrorV1::Corrupt)?;
        cursor += 32;
        if checksum != Digest32::of_bytes(payload).as_array() {
            return Err(LockedFileCasErrorV1::Corrupt);
        }
        state = Some(replay_event(binding, state, payload)?);
        if minimum.is_some_and(|anchor| {
            state
                .as_ref()
                .is_some_and(|record| record_anchor(record) == anchor)
        }) {
            minimum_witnessed = true;
        }
    }
    validate_minimum(state.as_ref(), minimum, minimum_witnessed)?;
    Ok((state, length))
}

fn transition_payload(
    current: Option<&FinalHoldoutCasRecordV1>,
    next: &FinalHoldoutCasRecordV1,
) -> Result<Vec<u8>, LockedFileCasErrorV1> {
    match current {
        None => {
            if !next.journal.records.is_empty() {
                return Err(LockedFileCasErrorV1::Corrupt);
            }
            encode_fence(&next.fence)
        }
        Some(current) if next.journal == current.journal => {
            if next.fence == current.fence {
                return Err(LockedFileCasErrorV1::Corrupt);
            }
            if next.fence.generation <= current.fence.generation {
                return Err(LockedFileCasErrorV1::Rollback);
            }
            encode_fence(&next.fence)
        }
        Some(current) => {
            if next.fence != current.fence
                || next.journal.records.len() != current.journal.records.len() + 1
                || next.journal.records[..current.journal.records.len()]
                    != current.journal.records[..]
            {
                return Err(LockedFileCasErrorV1::Corrupt);
            }
            let record = next
                .journal
                .records
                .last()
                .ok_or(LockedFileCasErrorV1::Corrupt)?;
            let (tag, encoded) = match &record.plan {
                HoldoutPlanEnvelopeV2::CrossFold(plan) => (
                    EVENT_PLAN,
                    encode_holdout_plan(plan).map_err(|_| LockedFileCasErrorV1::Corrupt)?,
                ),
                HoldoutPlanEnvelopeV2::Paired(plan) => (
                    EVENT_PAIRED_PLAN,
                    encode_paired_plan(plan).map_err(|_| LockedFileCasErrorV1::Corrupt)?,
                ),
            };
            let mut payload = vec![tag];
            payload.extend_from_slice(&encoded);
            Ok(payload)
        }
    }
}

fn replay_event(
    binding: Digest32,
    current: Option<FinalHoldoutCasRecordV1>,
    payload: &[u8],
) -> Result<FinalHoldoutCasRecordV1, LockedFileCasErrorV1> {
    let tag = *payload.first().ok_or(LockedFileCasErrorV1::Corrupt)?;
    match tag {
        EVENT_FENCE => {
            let fence = decode_fence(payload)?;
            let journal = match current {
                Some(ref current) => {
                    if fence.generation <= current.fence.generation {
                        return Err(LockedFileCasErrorV1::Rollback);
                    }
                    HoldoutJournalV2::from_snapshot_with_record_limit(
                        current.journal.clone(),
                        MAX_RECORDS,
                    )
                    .map_err(|_| LockedFileCasErrorV1::Corrupt)?
                }
                None => HoldoutJournalV2::with_record_limit(MAX_RECORDS)
                    .map_err(|_| LockedFileCasErrorV1::Corrupt)?,
            };
            FinalHoldoutCasRecordV1::new(binding, fence, journal.snapshot())
                .map_err(|_| LockedFileCasErrorV1::Corrupt)
        }
        EVENT_PLAN | EVENT_PAIRED_PLAN => {
            let current = current.ok_or(LockedFileCasErrorV1::Corrupt)?;
            let mut journal = HoldoutJournalV2::from_snapshot_with_record_limit(
                current.journal.clone(),
                MAX_RECORDS,
            )
            .map_err(|_| LockedFileCasErrorV1::Corrupt)?;
            let disposition = if tag == EVENT_PLAN {
                let plan = decode_holdout_plan(&payload[1..])
                    .map_err(|_| LockedFileCasErrorV1::Corrupt)?;
                journal
                    .consume(journal.head_digest(), &plan)
                    .map_err(|_| LockedFileCasErrorV1::Corrupt)?
                    .disposition
            } else {
                let plan =
                    decode_paired_plan(&payload[1..]).map_err(|_| LockedFileCasErrorV1::Corrupt)?;
                journal
                    .consume_paired(journal.head_digest(), &plan)
                    .map_err(|_| LockedFileCasErrorV1::Corrupt)?
                    .disposition
            };
            if disposition != crate::HoldoutUseDispositionV1::Recorded {
                return Err(LockedFileCasErrorV1::Corrupt);
            }
            FinalHoldoutCasRecordV1::new(binding, current.fence, journal.snapshot())
                .map_err(|_| LockedFileCasErrorV1::Corrupt)
        }
        _ => Err(LockedFileCasErrorV1::Corrupt),
    }
}

fn encode_fence(fence: &HoldoutWriterFenceV1) -> Result<Vec<u8>, LockedFileCasErrorV1> {
    if fence.generation == 0 || fence.lease_digest.is_zero() {
        return Err(LockedFileCasErrorV1::Binding);
    }
    let owner = fence.owner_id.as_str().as_bytes();
    let owner_len = u16::try_from(owner.len()).map_err(|_| LockedFileCasErrorV1::Capacity)?;
    let mut payload = vec![EVENT_FENCE];
    payload.extend_from_slice(&owner_len.to_be_bytes());
    payload.extend_from_slice(owner);
    payload.extend_from_slice(&fence.generation.to_be_bytes());
    payload.extend_from_slice(fence.lease_digest.as_array());
    Ok(payload)
}

fn decode_fence(payload: &[u8]) -> Result<HoldoutWriterFenceV1, LockedFileCasErrorV1> {
    if payload.first().copied() != Some(EVENT_FENCE) || payload.len() < 1 + 2 + 8 + 32 {
        return Err(LockedFileCasErrorV1::Corrupt);
    }
    let owner_len = u16::from_be_bytes([payload[1], payload[2]]) as usize;
    let owner_start = 3;
    let owner_end = owner_start + owner_len;
    let generation_end = owner_end + 8;
    let lease_end = generation_end + 32;
    if lease_end != payload.len() {
        return Err(LockedFileCasErrorV1::Corrupt);
    }
    let owner = std::str::from_utf8(
        payload
            .get(owner_start..owner_end)
            .ok_or(LockedFileCasErrorV1::Corrupt)?,
    )
    .map_err(|_| LockedFileCasErrorV1::Corrupt)?;
    let generation_bytes = payload
        .get(owner_end..generation_end)
        .ok_or(LockedFileCasErrorV1::Corrupt)?;
    let generation = u64::from_be_bytes(
        generation_bytes
            .try_into()
            .map_err(|_| LockedFileCasErrorV1::Corrupt)?,
    );
    let lease = payload
        .get(generation_end..lease_end)
        .ok_or(LockedFileCasErrorV1::Corrupt)?;
    let lease_digest = Digest32::from_array(
        lease
            .try_into()
            .map_err(|_| LockedFileCasErrorV1::Corrupt)?,
    );
    let owner_id = StableId::new(owner).map_err(|_| LockedFileCasErrorV1::Corrupt)?;
    if generation == 0 || lease_digest.is_zero() {
        return Err(LockedFileCasErrorV1::Corrupt);
    }
    Ok(HoldoutWriterFenceV1 {
        owner_id,
        generation,
        lease_digest,
    })
}

fn validate_minimum(
    state: Option<&FinalHoldoutCasRecordV1>,
    minimum: Option<FinalHoldoutCasAnchorV1>,
    witnessed: bool,
) -> Result<(), LockedFileCasErrorV1> {
    let Some(minimum) = minimum else {
        return Ok(());
    };
    let state = state.ok_or(LockedFileCasErrorV1::Rollback)?;
    let current = record_anchor(state);
    if !witnessed
        || current.fence_generation < minimum.fence_generation
        || current.record_count < minimum.record_count
    {
        return Err(LockedFileCasErrorV1::Rollback);
    }
    Ok(())
}

fn record_anchor(record: &FinalHoldoutCasRecordV1) -> FinalHoldoutCasAnchorV1 {
    FinalHoldoutCasAnchorV1 {
        fence_generation: record.fence.generation,
        record_count: record.journal.records.len() as u64,
        state_digest: record.state_digest,
    }
}

fn acquire(file: File, binding: Digest32) -> Result<HoldoutFileLock, LockedFileCasErrorV1> {
    if binding.is_zero() {
        return Err(LockedFileCasErrorV1::Binding);
    }
    if !file.metadata().map_err(io_error)?.is_file() {
        return Err(LockedFileCasErrorV1::NotRegular);
    }
    HoldoutFileLock::acquire(file).map_err(|error| match error {
        TryLockError::WouldBlock => LockedFileCasErrorV1::Busy,
        TryLockError::Error(error) => LockedFileCasErrorV1::Io(error.kind()),
    })
}

fn io_error(error: io::Error) -> LockedFileCasErrorV1 {
    LockedFileCasErrorV1::Io(error.kind())
}

#[cfg(test)]
#[path = "fenced_holdout_file_tests.rs"]
mod tests;
