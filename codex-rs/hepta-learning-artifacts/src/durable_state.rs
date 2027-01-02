//! File-backed checkpoint persistence for the shared state owner.
//!
//! `StateCheckpointOwnerV1` owns the state transition rules and signatures;
//! this module owns the bytes that survive a process restart.  The format is
//! deliberately private, bounded, length-prefixed and authenticated by the
//! receipts carried inside it.  A snapshot is never accepted merely because
//! its outer file hash matches: every state and tombstone receipt is verified
//! again when it is reopened.

use std::error::Error;
use std::fmt;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::path::Path;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;

use crate::ProductionOwnerError;
use crate::StateCheckpointOwnerV1;
use crate::StateCheckpointSnapshotV1;
use crate::StateCommitReceiptV1;
use crate::StateTombstoneReceiptV1;
use crate::snapshot_directory::sync_parent;

const MAGIC: &[u8] = b"HEPTA-STATE-SNAPSHOT-V2\0";
const MAX_ENTRIES: usize = 16_384;
const MAX_TOMBSTONES: usize = 16_384;
const MAX_BYTES: usize = 256 * 1024 * 1024;
const MAX_FIELD: usize = 1024 * 1024;

#[derive(Debug)]
pub enum DurableStateError {
    Io(io::Error),
    /// A write or recovery synchronization did not confirm a durable result.
    Indeterminate {
        source: io::Error,
        snapshot_digest: Option<Digest32>,
    },
    /// A lifecycle owner must reopen after an indeterminate persistence result.
    RecoveryRequired,
    Corrupt,
    PredecessorMismatch {
        expected: Option<Digest32>,
        actual: Option<Digest32>,
    },
    TooLarge,
    Owner(ProductionOwnerError),
}

impl fmt::Display for DurableStateError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for DurableStateError {}

impl From<io::Error> for DurableStateError {
    fn from(value: io::Error) -> Self {
        Self::Io(value)
    }
}

impl From<ProductionOwnerError> for DurableStateError {
    fn from(value: ProductionOwnerError) -> Self {
        Self::Owner(value)
    }
}

/// Durable file owner for state snapshots.  The owner never grants route or
/// effect authority; it only persists and reopens already signed state facts.
/// The caller retains a single-writer lease and a pre-existing durable parent.
/// Directory open/sync failure cannot produce a successful persistence receipt.
#[derive(Clone, Copy, Debug, Default)]
pub struct DurableStateOwnerV1;

impl DurableStateOwnerV1 {
    pub fn persist(
        path: impl AsRef<Path>,
        snapshot: &StateCheckpointSnapshotV1,
    ) -> Result<Digest32, DurableStateError> {
        Self::persist_with_directory_sync(path.as_ref(), snapshot, File::sync_all)
    }

    fn persist_with_directory_sync(
        path: &Path,
        snapshot: &StateCheckpointSnapshotV1,
        sync_directory: impl FnOnce(&File) -> io::Result<()>,
    ) -> Result<Digest32, DurableStateError> {
        let encoded = encode(snapshot)?;
        let parent = path
            .parent()
            .filter(|parent| !parent.as_os_str().is_empty())
            .unwrap_or_else(|| Path::new("."));
        // The external owner retains the already durable parent directory.
        #[cfg(windows)]
        let directory = {
            use std::os::windows::fs::OpenOptionsExt;

            // Directory handles need backup semantics; flushing also needs write access.
            // Keep the real sync error: opening this handle is not a durability receipt.
            fs::OpenOptions::new()
                .read(true)
                .write(true)
                .custom_flags(0x0200_0000 | 0x0020_0000) // FILE_FLAG_BACKUP_SEMANTICS
                .open(parent)?
        };
        #[cfg(not(windows))]
        let directory = File::open(parent)?;
        if !directory.metadata()?.is_dir() {
            return Err(DurableStateError::Corrupt);
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if directory.metadata()?.file_attributes() & 0x0000_0400 != 0 {
                return Err(DurableStateError::Corrupt);
            }
        }
        directory.sync_all()?;
        let snapshot_digest = Digest32::of_bytes(&encoded);
        validate_snapshot_path(path)?;
        let temporary =
            path.with_extension(format!("tmp-{}-{}", std::process::id(), snapshot_digest));
        validate_snapshot_path(&temporary)?;
        let result = (|| -> io::Result<()> {
            let mut file = OpenOptions::new()
                .create_new(true)
                .write(true)
                .open(&temporary)?;
            file.write_all(&encoded)?;
            file.sync_all()?;
            drop(file);
            fs::rename(&temporary, path)?;
            sync_directory(&directory)
        })();
        result.map_err(|source| DurableStateError::Indeterminate {
            source,
            snapshot_digest: Some(snapshot_digest),
        })?;
        Ok(snapshot_digest)
    }

    /// Return the encoded snapshot digest currently stored at `path`.
    ///
    /// The digest is over the complete private snapshot bytes, including all
    /// receipts, state bytes and active heads.  Callers can pass this value to
    /// [`Self::persist_if_digest`] when they hold a single-writer lease.
    pub fn snapshot_digest(path: impl AsRef<Path>) -> Result<Option<Digest32>, DurableStateError> {
        let path = path.as_ref();
        match fs::symlink_metadata(path) {
            Ok(_) => {}
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(error.into()),
        }
        let (_, encoded) = read_snapshot_bytes(path, SnapshotAccess::Read)?;
        decode(&encoded)?;
        Ok(Some(Digest32::of_bytes(&encoded)))
    }

    /// Bind an existing file to this owner's complete in-memory predecessor.
    ///
    /// A missing file preserves the explicit initial-materialization behavior;
    /// it does not prove CURRENT or an external recovery floor. Callers retain
    /// the same single-writer lease through the subsequent fenced replacement.
    pub(crate) fn expected_predecessor(
        path: &Path,
        predecessor: &StateCheckpointSnapshotV1,
    ) -> Result<Option<Digest32>, DurableStateError> {
        let expected = Some(Digest32::of_bytes(&encode(predecessor)?));
        let actual = Self::snapshot_digest(path)?;
        if actual.is_some() && actual != expected {
            return Err(DurableStateError::PredecessorMismatch { expected, actual });
        }
        Ok(actual)
    }

    /// Bind the complete confirmed owner snapshot to its persisted predecessor.
    /// The caller retains the exclusive writer lease across comparison and publication.
    pub fn predecessor_for_snapshot(
        path: impl AsRef<Path>,
        snapshot: &StateCheckpointSnapshotV1,
    ) -> Result<Option<Digest32>, DurableStateError> {
        Self::expected_predecessor(path.as_ref(), snapshot)
    }

    /// Persist a snapshot only when the file still has `expected_digest`.
    ///
    /// `None` means that the caller expects the destination not to exist.  The
    /// existing [`Self::persist`] API remains an unconditional replacement for
    /// compatibility; new lifecycle owners should use this fenced variant.
    /// The compare-and-persist operation assumes the caller owns the external
    /// single-writer lease for `path`; callers that need cross-process locking
    /// must hold that lease around this method.
    pub fn persist_if_digest(
        path: impl AsRef<Path>,
        snapshot: &StateCheckpointSnapshotV1,
        expected_digest: Option<Digest32>,
    ) -> Result<Digest32, DurableStateError> {
        let path = path.as_ref();
        let actual_digest = Self::snapshot_digest(path)?;
        if actual_digest != expected_digest {
            return Err(DurableStateError::PredecessorMismatch {
                expected: expected_digest,
                actual: actual_digest,
            });
        }
        Self::persist(path, snapshot)
    }

    pub fn load(path: impl AsRef<Path>) -> Result<StateCheckpointSnapshotV1, DurableStateError> {
        let (_, encoded) = read_snapshot_bytes(path.as_ref(), SnapshotAccess::Read)?;
        decode(&encoded)
    }

    pub fn reopen(
        path: impl AsRef<Path>,
        owner_id: StableId,
        signing_key: SigningKey,
    ) -> Result<StateCheckpointOwnerV1, DurableStateError> {
        let path = path.as_ref();
        let (file, encoded) = read_snapshot_bytes(path, SnapshotAccess::Recover)?;
        let owner =
            StateCheckpointOwnerV1::from_snapshot(decode(&encoded)?, owner_id, signing_key)?;
        let snapshot_digest = Some(Digest32::of_bytes(&encoded));
        file.sync_all()
            .and_then(|()| sync_parent(path))
            .map_err(|source| DurableStateError::Indeterminate {
                source,
                snapshot_digest,
            })?;
        Ok(owner)
    }
}

fn validate_snapshot_path(path: &Path) -> Result<(), DurableStateError> {
    match fs::symlink_metadata(path) {
        Ok(metadata) if metadata.file_type().is_symlink() || !metadata.is_file() => {
            Err(DurableStateError::Corrupt)
        }
        Ok(_) => Ok(()),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(error.into()),
    }
}

enum SnapshotAccess {
    Read,
    Recover,
}

fn read_snapshot_bytes(
    path: &Path,
    access: SnapshotAccess,
) -> Result<(File, Vec<u8>), DurableStateError> {
    validate_snapshot_path(path)?;
    let mut file = OpenOptions::new()
        .read(/*read*/ true)
        .write(matches!(access, SnapshotAccess::Recover))
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(DurableStateError::Corrupt);
    }
    if metadata.len() > MAX_BYTES as u64 {
        return Err(DurableStateError::TooLarge);
    }
    let mut encoded = Vec::new();
    Read::by_ref(&mut file)
        .take(MAX_BYTES as u64 + 1)
        .read_to_end(&mut encoded)?;
    if encoded.len() > MAX_BYTES {
        return Err(DurableStateError::TooLarge);
    }
    Ok((file, encoded))
}

fn extend_snapshot(bytes: &mut Vec<u8>, value: &[u8]) -> Result<(), DurableStateError> {
    let length = bytes
        .len()
        .checked_add(value.len())
        .ok_or(DurableStateError::TooLarge)?;
    if length > MAX_BYTES {
        return Err(DurableStateError::TooLarge);
    }
    bytes.extend_from_slice(value);
    Ok(())
}

fn encode(snapshot: &StateCheckpointSnapshotV1) -> Result<Vec<u8>, DurableStateError> {
    if snapshot.entries.len() > MAX_ENTRIES
        || snapshot.tombstones.len() > MAX_TOMBSTONES
        || snapshot.active_heads.len() > MAX_ENTRIES
    {
        return Err(DurableStateError::TooLarge);
    }
    let mut bytes = Vec::new();
    extend_snapshot(&mut bytes, MAGIC)?;
    put_u64(&mut bytes, snapshot.entries.len() as u64)?;
    for (receipt, state) in &snapshot.entries {
        encode_commit(&mut bytes, receipt, state)?;
    }
    put_u64(&mut bytes, snapshot.tombstones.len() as u64)?;
    for receipt in &snapshot.tombstones {
        encode_tombstone(&mut bytes, receipt)?;
    }
    put_u64(&mut bytes, snapshot.active_heads.len() as u64)?;
    for (cell_id, head) in &snapshot.active_heads {
        put_id(&mut bytes, cell_id)?;
        extend_snapshot(&mut bytes, head.as_array())?;
    }
    if bytes.len() > MAX_BYTES {
        return Err(DurableStateError::TooLarge);
    }
    Ok(bytes)
}

fn encode_commit(
    bytes: &mut Vec<u8>,
    receipt: &StateCommitReceiptV1,
    state: &[u8],
) -> Result<(), DurableStateError> {
    put_id(bytes, &receipt.operation_id)?;
    put_id(bytes, &receipt.cell_id)?;
    put_u64(bytes, receipt.generation.get())?;
    for digest in [
        receipt.state_schema_digest,
        receipt.predecessor_state_digest,
        receipt.state_digest,
    ] {
        extend_snapshot(bytes, digest.as_array())?;
    }
    put_u64(bytes, receipt.encoded_size_bytes)?;
    put_u64(bytes, receipt.sequence.get())?;
    put_id(bytes, &receipt.owner_id)?;
    put_optional_digest(bytes, receipt.host_evidence_digest)?;
    put_optional_digest(bytes, receipt.observer_evidence_digest)?;
    extend_snapshot(bytes, receipt.receipt_digest.as_array())?;
    extend_snapshot(bytes, &receipt.signature)?;
    put_bytes(bytes, state)?;
    Ok(())
}

fn encode_tombstone(
    bytes: &mut Vec<u8>,
    receipt: &StateTombstoneReceiptV1,
) -> Result<(), DurableStateError> {
    put_id(bytes, &receipt.cell_id)?;
    put_u64(bytes, receipt.generation.get())?;
    extend_snapshot(bytes, receipt.reason_digest.as_array())?;
    put_id(bytes, &receipt.owner_id)?;
    put_optional_digest(bytes, receipt.host_evidence_digest)?;
    put_optional_digest(bytes, receipt.observer_evidence_digest)?;
    extend_snapshot(bytes, receipt.receipt_digest.as_array())?;
    extend_snapshot(bytes, &receipt.signature)?;
    Ok(())
}

fn decode(encoded: &[u8]) -> Result<StateCheckpointSnapshotV1, DurableStateError> {
    if encoded.len() > MAX_BYTES {
        return Err(DurableStateError::TooLarge);
    }
    let mut cursor = Cursor {
        bytes: encoded,
        offset: 0,
    };
    if cursor.take(MAGIC.len())? != MAGIC {
        return Err(DurableStateError::Corrupt);
    }
    let entry_count = cursor.count(MAX_ENTRIES)?;
    let mut entries = Vec::with_capacity(entry_count);
    for _ in 0..entry_count {
        entries.push(decode_commit(&mut cursor)?);
    }
    let tombstone_count = cursor.count(MAX_TOMBSTONES)?;
    let mut tombstones = Vec::with_capacity(tombstone_count);
    for _ in 0..tombstone_count {
        tombstones.push(decode_tombstone(&mut cursor)?);
    }
    let active_count = cursor.count(MAX_ENTRIES)?;
    let mut active_heads = Vec::with_capacity(active_count);
    for _ in 0..active_count {
        let cell_id = cursor.id()?;
        let head = cursor.digest()?;
        active_heads.push((cell_id, head));
    }
    if cursor.offset != encoded.len() {
        return Err(DurableStateError::Corrupt);
    }
    Ok(StateCheckpointSnapshotV1 {
        entries,
        tombstones,
        active_heads,
    })
}

fn decode_commit(
    cursor: &mut Cursor<'_>,
) -> Result<(StateCommitReceiptV1, Vec<u8>), DurableStateError> {
    let operation_id = cursor.id()?;
    let cell_id = cursor.id()?;
    let generation = Generation::new(cursor.u64()?).map_err(|_| DurableStateError::Corrupt)?;
    let state_schema_digest = cursor.digest()?;
    let predecessor_state_digest = cursor.digest()?;
    let state_digest = cursor.digest()?;
    let encoded_size_bytes = cursor.u64()?;
    let sequence = LogicalSequence::new(cursor.u64()?).map_err(|_| DurableStateError::Corrupt)?;
    let owner_id = cursor.id()?;
    let host_evidence_digest = cursor.optional_digest()?;
    let observer_evidence_digest = cursor.optional_digest()?;
    let receipt_digest = cursor.digest()?;
    let signature = cursor.signature()?;
    let state = cursor.bytes()?;
    Ok((
        StateCommitReceiptV1 {
            operation_id,
            cell_id,
            generation,
            state_schema_digest,
            predecessor_state_digest,
            state_digest,
            encoded_size_bytes,
            sequence,
            owner_id,
            host_evidence_digest,
            observer_evidence_digest,
            authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
            receipt_digest,
            signature,
        },
        state,
    ))
}

fn decode_tombstone(cursor: &mut Cursor<'_>) -> Result<StateTombstoneReceiptV1, DurableStateError> {
    let cell_id = cursor.id()?;
    let generation = Generation::new(cursor.u64()?).map_err(|_| DurableStateError::Corrupt)?;
    let reason_digest = cursor.digest()?;
    let owner_id = cursor.id()?;
    let host_evidence_digest = cursor.optional_digest()?;
    let observer_evidence_digest = cursor.optional_digest()?;
    let receipt_digest = cursor.digest()?;
    let signature = cursor.signature()?;
    Ok(StateTombstoneReceiptV1 {
        cell_id,
        generation,
        reason_digest,
        owner_id,
        host_evidence_digest,
        observer_evidence_digest,
        authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
        receipt_digest,
        signature,
    })
}

fn put_u64(bytes: &mut Vec<u8>, value: u64) -> Result<(), DurableStateError> {
    extend_snapshot(bytes, &value.to_be_bytes())
}

fn put_id(bytes: &mut Vec<u8>, id: &StableId) -> Result<(), DurableStateError> {
    put_bytes(bytes, id.as_str().as_bytes())
}

fn put_bytes(bytes: &mut Vec<u8>, value: &[u8]) -> Result<(), DurableStateError> {
    if value.len() > MAX_FIELD {
        return Err(DurableStateError::TooLarge);
    }
    put_u64(bytes, value.len() as u64)?;
    extend_snapshot(bytes, value)?;
    Ok(())
}

fn put_optional_digest(
    bytes: &mut Vec<u8>,
    value: Option<Digest32>,
) -> Result<(), DurableStateError> {
    extend_snapshot(bytes, &[u8::from(value.is_some())])?;
    if let Some(value) = value {
        extend_snapshot(bytes, value.as_array())?;
    }
    Ok(())
}

struct Cursor<'a> {
    bytes: &'a [u8],
    offset: usize,
}

impl Cursor<'_> {
    fn take(&mut self, count: usize) -> Result<&[u8], DurableStateError> {
        let end = self
            .offset
            .checked_add(count)
            .ok_or(DurableStateError::Corrupt)?;
        let value = self
            .bytes
            .get(self.offset..end)
            .ok_or(DurableStateError::Corrupt)?;
        self.offset = end;
        Ok(value)
    }
    fn u64(&mut self) -> Result<u64, DurableStateError> {
        let mut value = [0; 8];
        value.copy_from_slice(self.take(8)?);
        Ok(u64::from_be_bytes(value))
    }
    fn count(&mut self, maximum: usize) -> Result<usize, DurableStateError> {
        let value = usize::try_from(self.u64()?).map_err(|_| DurableStateError::TooLarge)?;
        if value > maximum {
            return Err(DurableStateError::TooLarge);
        }
        Ok(value)
    }
    fn bytes(&mut self) -> Result<Vec<u8>, DurableStateError> {
        let length = self.count(MAX_FIELD)?;
        Ok(self.take(length)?.to_vec())
    }
    fn id(&mut self) -> Result<StableId, DurableStateError> {
        let raw = self.bytes()?;
        let value = String::from_utf8(raw).map_err(|_| DurableStateError::Corrupt)?;
        StableId::new(value).map_err(|_| DurableStateError::Corrupt)
    }
    fn digest(&mut self) -> Result<Digest32, DurableStateError> {
        let mut value = [0; 32];
        value.copy_from_slice(self.take(32)?);
        Ok(Digest32::from_array(value))
    }
    fn optional_digest(&mut self) -> Result<Option<Digest32>, DurableStateError> {
        match self.take(1)?[0] {
            0 => Ok(None),
            1 => Ok(Some(self.digest()?)),
            _ => Err(DurableStateError::Corrupt),
        }
    }
    fn signature(&mut self) -> Result<[u8; 64], DurableStateError> {
        let mut value = [0; 64];
        value.copy_from_slice(self.take(64)?);
        Ok(value)
    }
}

#[cfg(test)]
#[path = "durable_state_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "durable_state_regression_tests.rs"]
mod regression_tests;
