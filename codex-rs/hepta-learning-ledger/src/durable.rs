//! Opt-in journal for the existing causal ledger; no ambient path or effect access.

use std::error::Error;
use std::fmt;
use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
#[cfg(test)]
use std::io::Write;

use codex_hepta_types::Digest32;

use crate::AppendDisposition;
use crate::AppendReceipt;
use crate::LearningLedger;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecord;
use crate::LedgerSnapshot;
use crate::durable_codec::FRAME_OVERHEAD;
#[cfg(not(feature = "hia-native"))]
use crate::durable_codec::MAX_EVENT;
use crate::durable_codec::decode_event;
use crate::durable_codec::encode_frame;
use crate::durable_lock::LockedFile;

#[cfg(any(not(feature = "hia-native"), unix))]
const MAGIC: &[u8; 8] = b"HEPTLR01";
pub(crate) const HEADER: usize = 72;
pub(crate) const MAX_RECORDS: usize = 8192;
pub(crate) const MAX_BYTES: u64 = 8 * 1024 * 1024;

/// A separately retained, authenticated minimum acknowledged history witness.
/// The host binds it to this store, scope and purpose; never derive it from the
/// suspect journal itself or discard it to retry unanchored recovery.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct LedgerAnchor {
    pub sequence: u64,
    pub chain_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LedgerRecovery {
    Unacknowledged,
    Acknowledged(LedgerAnchor),
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DurableLedgerError {
    InvalidBinding,
    InvalidLimit,
    InvalidAnchor,
    Busy,
    NotRegular,
    NotDirectory,
    AlreadyInitialized,
    MissingHeader,
    BindingMismatch,
    AcknowledgedHistoryMissing,
    AnchorMismatch,
    IncompleteTail,
    UnwitnessedTail,
    Corrupt,
    /// The admitted native codec violated its byte/return contract.
    #[cfg(feature = "hia-native")]
    NativeBoundary,
    Conflict,
    Capacity,
    Indeterminate,
    Poisoned,
    Io(io::ErrorKind),
    Semantic(LedgerError),
}

impl DurableLedgerError {
    pub(crate) fn replayed_semantic(error: LedgerError) -> Self {
        match error {
            LedgerError::NativeBoundary => Self::Semantic(error),
            _ => Self::Corrupt,
        }
    }
}

impl fmt::Display for DurableLedgerError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for DurableLedgerError {}
impl From<io::Error> for DurableLedgerError {
    fn from(error: io::Error) -> Self {
        Self::Io(error.kind())
    }
}

/// One exclusively owned local file. The host authorizes the file and binding,
/// authenticates record identities and observations, and enforces revocation.
/// Locks fence cooperating independent handles, not hostile or privileged writers.
/// Passing cloned/inherited handles already locked elsewhere is unsupported.
/// No mutable core escapes; memory advances only after the same event is synced.
pub struct DurableLedger {
    file: LockedFile,
    core: LearningLedger,
    binding: Digest32,
    max_records: usize,
    durable_length: u64,
    poisoned: bool,
}

impl DurableLedger {
    /// Create an empty store explicitly. Never use this to replace lost history.
    /// File creation and containing-directory durability are owned by the host.
    pub fn create(
        file: File,
        binding: Digest32,
        max_records: usize,
    ) -> Result<Self, DurableLedgerError> {
        validate_domain(binding, max_records)?;
        let mut file = LockedFile::acquire(file)?;
        if file.metadata()?.len() != 0 {
            return Err(DurableLedgerError::AlreadyInitialized);
        }
        #[cfg(feature = "hia-native")]
        let header = crate::durable_codec::header_v1(binding)?;
        #[cfg(not(feature = "hia-native"))]
        let header = {
            let mut header = MAGIC.to_vec();
            header.extend_from_slice(binding.as_array());
            let digest = Digest32::of_bytes(&header);
            header.extend_from_slice(digest.as_array());
            header
        };
        file.seek(SeekFrom::Start(0))?;
        crate::durable_io::write_all(&mut file, &header)
            .and_then(|()| file.sync_all())
            .map_err(|_| DurableLedgerError::Indeterminate)?;
        Ok(Self {
            file,
            core: LearningLedger::new(),
            binding,
            max_records,
            durable_length: HEADER as u64,
            poisoned: false,
        })
    }

    /// Reopen only a previously initialized, physically empty journal.
    /// The caller must separately retain the canonical empty witness. This
    /// entry point never repairs a tail, clears history, or creates a store.
    pub fn recover_initialized_empty(
        file: File,
        binding: Digest32,
        max_records: usize,
    ) -> Result<Self, DurableLedgerError> {
        validate_domain(binding, max_records)?;
        let mut file = LockedFile::acquire(file)?;
        if file.metadata()?.len() != HEADER as u64 {
            return Err(DurableLedgerError::UnwitnessedTail);
        }
        let (core, cursor, length) = replay_frames(
            &mut file,
            binding,
            max_records,
            LedgerRecovery::Unacknowledged,
        )?;
        if !core.records().is_empty() || cursor != length {
            return Err(DurableLedgerError::UnwitnessedTail);
        }
        file.sync_all()
            .map_err(|_| DurableLedgerError::Indeterminate)?;
        Ok(Self {
            file,
            core,
            binding,
            max_records,
            durable_length: cursor,
            poisoned: false,
        })
    }

    /// Replay complete canonical frames. Validate any external acknowledgement
    /// before repairing an incomplete final frame. Full corruption never repairs.
    /// All recovered data is synced before it becomes an exposed committed result.
    pub fn recover(
        file: File,
        binding: Digest32,
        max_records: usize,
        recovery: LedgerRecovery,
    ) -> Result<Self, DurableLedgerError> {
        validate_domain(binding, max_records)?;
        validate_recovery(recovery, max_records)?;
        let mut file = LockedFile::acquire(file)?;
        let (core, cursor, length) = replay_frames(&mut file, binding, max_records, recovery)?;
        if cursor != length {
            file.set_len(cursor)
                .map_err(|_| DurableLedgerError::Indeterminate)?;
        }
        file.sync_all()
            .map_err(|_| DurableLedgerError::Indeterminate)?;
        Ok(Self {
            file,
            core,
            binding,
            max_records,
            durable_length: cursor,
            poisoned: false,
        })
    }

    #[cfg(feature = "qualification-state-observation")]
    pub(crate) fn bytes_for_qualification(&mut self) -> std::io::Result<Vec<u8>> {
        self.file.bytes_for_qualification()
    }

    #[cfg(feature = "qualification-legacy-write")]
    pub(crate) fn qualification_file_bytes(
        &mut self,
        maximum_bytes: u64,
    ) -> Result<Vec<u8>, DurableLedgerError> {
        if self.poisoned {
            return Err(DurableLedgerError::Poisoned);
        }
        let bytes = self.file.qualification_bytes(maximum_bytes);
        if matches!(&bytes, Err(DurableLedgerError::Io(_))) {
            self.poisoned = true;
        }
        bytes
    }

    #[cfg(any(test, feature = "qualification-legacy-write"))]
    pub(crate) fn bytes_for_test(&self) -> std::io::Result<Vec<u8>> {
        self.file.bytes_for_test()
    }

    /// Validate without changing memory, compare the exact predecessor, append
    /// and sync, then publish the core event. Equal canonical retries never append.
    /// An I/O uncertainty poisons this handle: recover and reconcile before retry.
    pub(crate) fn append(
        &mut self,
        expected_predecessor: Digest32,
        event: LedgerEvent,
    ) -> Result<AppendReceipt, DurableLedgerError> {
        if self.poisoned {
            return Err(DurableLedgerError::Poisoned);
        }
        let prepared = self
            .core
            .prepare(event)
            .map_err(DurableLedgerError::Semantic)?;
        if prepared.record.predecessor_chain_digest != expected_predecessor {
            return Err(DurableLedgerError::Conflict);
        }
        if prepared.disposition == AppendDisposition::IdempotentReplay {
            return self
                .core
                .apply(prepared)
                .map_err(DurableLedgerError::Semantic);
        }
        if self.core.records().len() >= self.max_records {
            return Err(DurableLedgerError::Capacity);
        }
        let frame = encode_frame(&prepared.record)?;
        let next_length = self.durable_length + frame.len() as u64;
        if next_length > MAX_BYTES {
            return Err(DurableLedgerError::Capacity);
        }
        self.poisoned = true;
        if self.file.seek(SeekFrom::End(0))? != self.durable_length {
            return Err(DurableLedgerError::Corrupt);
        }
        crate::durable_io::write_all(&mut self.file, &frame)
            .and_then(|()| self.file.sync_all())
            .map_err(|_| DurableLedgerError::Indeterminate)?;
        let receipt = self
            .core
            .apply(prepared)
            .map_err(|_| DurableLedgerError::Indeterminate)?;
        self.durable_length = next_length;
        self.poisoned = false;
        Ok(receipt)
    }

    /// Historical raw-event qualification only. Product writes use LedgerWriter.
    #[cfg(feature = "qualification-legacy-write")]
    #[doc(hidden)]
    pub fn append_qualification(
        &mut self,
        expected_predecessor: Digest32,
        event: LedgerEvent,
    ) -> Result<AppendReceipt, DurableLedgerError> {
        self.append(expected_predecessor, event)
    }

    #[must_use]
    pub const fn binding_digest(&self) -> Digest32 {
        self.binding
    }

    pub fn records(&self) -> Result<&[LedgerRecord], DurableLedgerError> {
        if self.poisoned {
            Err(DurableLedgerError::Poisoned)
        } else {
            Ok(self.core.records())
        }
    }

    /// Causal exclusion only: revoked bytes still exist in the audit journal.
    /// This is not proof of physical erasure or removal from derived artifacts.
    pub fn active_records(&self) -> Result<Vec<&LedgerRecord>, DurableLedgerError> {
        if self.poisoned {
            Err(DurableLedgerError::Poisoned)
        } else {
            Ok(self.core.active_records())
        }
    }

    /// Borrow the already validated owner projection without copying history.
    /// This remains crate-private and grants no alternate write surface.
    pub(crate) fn core(&self) -> Result<&LearningLedger, DurableLedgerError> {
        if self.poisoned {
            Err(DurableLedgerError::Poisoned)
        } else {
            Ok(&self.core)
        }
    }

    pub fn snapshot(&self) -> Result<LedgerSnapshot, DurableLedgerError> {
        if self.poisoned {
            Err(DurableLedgerError::Poisoned)
        } else {
            Ok(self.core.snapshot())
        }
    }
}

/// Inspect a closed, fully witnessed segment through a host-authorized read-only
/// file. Uses the writer's parser but never writes, syncs, repairs or initializes.
/// The host must authenticate the binding and obtain the CURRENT external anchor.
/// Unlike writer recovery, inspection requires that anchor to match the entire
/// complete log. A later complete suffix requires a new witness, never a silent
/// old-prefix view. An incomplete suffix requires owner recovery, never reader repair.
/// The returned snapshot is historical, not ongoing revocation or use authority.
/// Independently open the file; already locked aliases are unsupported.
pub fn inspect_ledger(
    file: File,
    binding: Digest32,
    max_records: usize,
    anchor: LedgerAnchor,
) -> Result<LedgerSnapshot, DurableLedgerError> {
    validate_domain(binding, max_records)?;
    let recovery = LedgerRecovery::Acknowledged(anchor);
    validate_recovery(recovery, max_records)?;
    if !file.metadata()?.is_file() {
        return Err(DurableLedgerError::NotRegular);
    }
    match file.try_lock_shared() {
        Ok(()) => (),
        Err(TryLockError::WouldBlock) => return Err(DurableLedgerError::Busy),
        Err(TryLockError::Error(error)) => return Err(error.into()),
    }
    // Construct only AFTER acquisition, so a failed lock never unlocks an owner.
    let mut guard = InspectionLock(file);
    let (core, cursor, length) = replay_frames(&mut guard.0, binding, max_records, recovery)?;
    if cursor != length {
        return Err(DurableLedgerError::IncompleteTail);
    }
    if core.records().len() as u64 != anchor.sequence {
        return Err(DurableLedgerError::UnwitnessedTail);
    }
    Ok(core.snapshot())
}

struct InspectionLock(File);

impl Drop for InspectionLock {
    fn drop(&mut self) {
        // Do not let a transient inherited open description retain our shared
        // lock after success or rejection. File closure remains the fallback.
        let _ = self.0.unlock();
    }
}

fn replay_frames(
    file: &mut File,
    binding: Digest32,
    max_records: usize,
    recovery: LedgerRecovery,
) -> Result<(LearningLedger, u64, u64), DurableLedgerError> {
    let length = file.metadata()?.len();
    if length < HEADER as u64 {
        return Err(DurableLedgerError::MissingHeader);
    }
    if length > MAX_BYTES {
        return Err(DurableLedgerError::Capacity);
    }
    file.seek(SeekFrom::Start(0))?;
    replay_reader(
        &mut FileReplayReader(file),
        binding,
        max_records,
        recovery,
        length,
    )
}

// File-backed replay retains the selected native descriptor implementation.
// Immutable physical observations use the same parser with their own Read input.
struct FileReplayReader<'a>(&'a mut File);

impl Read for FileReplayReader<'_> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        self.0.read(bytes)
    }

    fn read_exact(&mut self, bytes: &mut [u8]) -> io::Result<()> {
        crate::durable_io::read_exact(self.0, bytes)
    }
}

// Both the writer and physical reader use exactly this canonical replay.
// The reader supplies an already bounded immutable image and never repairs it.
fn replay_reader(
    reader: &mut dyn Read,
    binding: Digest32,
    max_records: usize,
    recovery: LedgerRecovery,
    length: u64,
) -> Result<(LearningLedger, u64, u64), DurableLedgerError> {
    if length < HEADER as u64 {
        return Err(DurableLedgerError::MissingHeader);
    }
    if length > MAX_BYTES {
        return Err(DurableLedgerError::Capacity);
    }
    let mut header = [0; HEADER];
    reader.read_exact(&mut header)?;
    #[cfg(feature = "hia-native")]
    crate::durable_codec::validate_header_v1(binding, &header)?;
    #[cfg(not(feature = "hia-native"))]
    {
        if &header[..8] != MAGIC || Digest32::of_bytes(&header[..40]).as_array() != &header[40..] {
            return Err(DurableLedgerError::Corrupt);
        }
        if &header[8..40] != binding.as_array() {
            return Err(DurableLedgerError::BindingMismatch);
        }
    }
    let mut core = LearningLedger::new();
    let mut cursor = HEADER as u64;
    while cursor < length {
        if length - cursor < 8 {
            break;
        }
        let mut prefix = [0; 8];
        reader.read_exact(&mut prefix)?;
        #[cfg(feature = "hia-native")]
        let size = crate::durable_codec::frame_size(&prefix, false)?;
        #[cfg(not(feature = "hia-native"))]
        let size = {
            let size = u32::from_be_bytes(
                prefix[..4]
                    .try_into()
                    .map_err(|_| DurableLedgerError::Corrupt)?,
            );
            let complement = u32::from_be_bytes(
                prefix[4..]
                    .try_into()
                    .map_err(|_| DurableLedgerError::Corrupt)?,
            );
            if size != !complement || size == 0 || size as usize > MAX_EVENT {
                return Err(DurableLedgerError::Corrupt);
            }
            size
        };
        let total = size as usize + FRAME_OVERHEAD;
        if length - cursor < total as u64 {
            break;
        }
        if core.records().len() >= max_records {
            return Err(DurableLedgerError::Capacity);
        }
        let mut frame = vec![0; total];
        frame[..8].copy_from_slice(&prefix);
        reader.read_exact(&mut frame[8..])?;
        #[cfg(feature = "hia-native")]
        let checksum_matches = crate::durable_codec::checksum_matches(&frame)?;
        #[cfg(not(feature = "hia-native"))]
        let checksum_matches =
            Digest32::of_bytes(&frame[..total - 32]).as_array() == &frame[total - 32..];
        if !checksum_matches {
            return Err(DurableLedgerError::Corrupt);
        }
        let event = decode_event(&frame[48..48 + size as usize])?;
        let prepared = core
            .prepare(event)
            .map_err(DurableLedgerError::replayed_semantic)?;
        if prepared.disposition != AppendDisposition::Appended
            || encode_frame(&prepared.record)? != frame
        {
            return Err(DurableLedgerError::Corrupt);
        }
        core.apply(prepared)
            .map_err(DurableLedgerError::replayed_semantic)?;
        cursor += total as u64;
    }
    if let LedgerRecovery::Acknowledged(anchor) = recovery {
        let record = core
            .records()
            .get((anchor.sequence - 1) as usize)
            .ok_or(DurableLedgerError::AcknowledgedHistoryMissing)?;
        if record.chain_digest != anchor.chain_digest {
            return Err(DurableLedgerError::AnchorMismatch);
        }
    }
    Ok((core, cursor, length))
}

fn validate_recovery(
    recovery: LedgerRecovery,
    max_records: usize,
) -> Result<(), DurableLedgerError> {
    if let LedgerRecovery::Acknowledged(anchor) = recovery
        && (anchor.sequence == 0
            || anchor.sequence > max_records as u64
            || anchor.chain_digest.is_zero())
    {
        return Err(DurableLedgerError::InvalidAnchor);
    }
    Ok(())
}

fn validate_domain(binding: Digest32, max_records: usize) -> Result<(), DurableLedgerError> {
    if binding.is_zero() {
        return Err(DurableLedgerError::InvalidBinding);
    }
    if !(1..=MAX_RECORDS).contains(&max_records) {
        return Err(DurableLedgerError::InvalidLimit);
    }
    Ok(())
}

#[cfg(test)]
#[path = "durable_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "inspection_tests.rs"]
mod inspection_tests;

#[path = "durable_current.rs"]
mod current;

#[cfg(test)]
#[path = "durable_current_tests.rs"]
mod current_tests;

#[cfg(unix)]
#[path = "durable_read_only.rs"]
mod read_only;

#[cfg(unix)]
pub use read_only::LedgerReadOnlyCutV1;
#[cfg(unix)]
pub use read_only::LedgerReadOnlyObservationV1;
#[cfg(unix)]
pub use read_only::ReadOnlyLedgerViewV1;

#[cfg(unix)]
#[path = "durable_read_data.rs"]
mod read_data;
#[cfg(unix)]
pub use read_data::decode_readonly_ledger_data_v1;
#[cfg(unix)]
pub use read_data::encode_readonly_ledger_data_v1;
