//! Read-only import of the historical planner.state envelope.
//!
//! HCPSTR01 here is the old digest-only envelope, not the current signed
//! active.hcp format with the same magic. Callers must select this interface
//! explicitly and retain their migration/owner fence while importing.
//! Successful decoding proves structural integrity, not signature or authority.
//! The Unix reader opens only planner.state relative to a private directory
//! handle and returns the original bytes without creating or replacing files.
//! The importer must retain lock_legacy_state's returned File until the signed
//! destination has durably committed; reading a snapshot alone is not migration.
//! Observed identity changes are rejected; this is not isolation from a hostile
//! process running with the same OS credentials.

use std::collections::BTreeSet;
use std::error::Error;
use std::fmt;
use std::fs::File;
use std::path::Path;

use codex_hepta_types::Digest32;

use crate::PlannerJournalError;
use crate::PlannerJournalV1;

const STORE_V1_MAGIC: &[u8; 8] = b"HCPSTR01";
const STORE_V2_MAGIC: &[u8; 8] = b"HCPSTR02";
#[cfg(unix)]
const STATE_FILE: &str = "planner.state";
#[cfg(unix)]
const LOCK_FILE: &str = "planner.lock";
const MAX_STORE_BYTES: usize = 2 * 1024 * 1024;
const MAX_REVOKED_DIGESTS: usize = 4096;
const DIGEST_BYTES: usize = 32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum LegacyPlannerStateSchema {
    V1,
    V2,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct LegacyPlannerState {
    pub(crate) schema: LegacyPlannerStateSchema,
    pub(crate) journal: PlannerJournalV1,
    pub(crate) original_bytes: Vec<u8>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum LegacyPlannerStateError {
    Unavailable,
    UnsafeStateDirectory,
    MissingState,
    MissingLock,
    StateLocked,
    CorruptState,
    UnsupportedSchema,
    LimitExceeded,
    RevocationRegression,
    ChangedDuringRead,
    Journal(PlannerJournalError),
}

impl fmt::Display for LegacyPlannerStateError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for LegacyPlannerStateError {}

impl From<PlannerJournalError> for LegacyPlannerStateError {
    fn from(error: PlannerJournalError) -> Self {
        Self::Journal(error)
    }
}

fn recovery_floor_set(
    recovery_floor: &[Digest32],
) -> Result<BTreeSet<Digest32>, LegacyPlannerStateError> {
    if recovery_floor.len() > MAX_REVOKED_DIGESTS {
        return Err(LegacyPlannerStateError::RevocationRegression);
    }
    let floor: BTreeSet<_> = recovery_floor.iter().copied().collect();
    if floor.len() != recovery_floor.len() {
        return Err(LegacyPlannerStateError::RevocationRegression);
    }
    Ok(floor)
}

/// Decode only the old planner.state envelope and validate the caller's
/// authoritative revocation floor before exposing the journal.
pub(crate) fn decode_legacy_state(
    bytes: Vec<u8>,
    recovery_floor: &[Digest32],
) -> Result<LegacyPlannerState, LegacyPlannerStateError> {
    let floor = recovery_floor_set(recovery_floor)?;
    if bytes.len() > MAX_STORE_BYTES {
        return Err(LegacyPlannerStateError::LimitExceeded);
    }
    if bytes.len() < 8 + 4 + DIGEST_BYTES {
        return Err(LegacyPlannerStateError::CorruptState);
    }
    let schema = if &bytes[..8] == STORE_V1_MAGIC {
        LegacyPlannerStateSchema::V1
    } else if &bytes[..8] == STORE_V2_MAGIC {
        LegacyPlannerStateSchema::V2
    } else {
        return Err(LegacyPlannerStateError::UnsupportedSchema);
    };
    let mut offset = 8;
    let journal_len = read_u32(&bytes, &mut offset)?;
    let revoked_len = match schema {
        LegacyPlannerStateSchema::V1 => 0,
        LegacyPlannerStateSchema::V2 => read_u32(&bytes, &mut offset)?,
    };
    if revoked_len > MAX_REVOKED_DIGESTS {
        return Err(LegacyPlannerStateError::LimitExceeded);
    }
    let expected_len = revoked_len
        .checked_mul(DIGEST_BYTES)
        .and_then(|length| length.checked_add(journal_len))
        .and_then(|length| length.checked_add(offset))
        .and_then(|length| length.checked_add(DIGEST_BYTES))
        .ok_or(LegacyPlannerStateError::CorruptState)?;
    if expected_len != bytes.len() {
        return Err(LegacyPlannerStateError::CorruptState);
    }
    let journal_end = offset
        .checked_add(journal_len)
        .ok_or(LegacyPlannerStateError::CorruptState)?;
    let journal_bytes = bytes
        .get(offset..journal_end)
        .ok_or(LegacyPlannerStateError::CorruptState)?;
    offset = journal_end;
    let mut revoked = Vec::with_capacity(revoked_len);
    for _ in 0..revoked_len {
        revoked.push(read_digest(&bytes, &mut offset)?);
    }
    let stored_digest = read_digest(&bytes, &mut offset)?;
    let expected_digest = match schema {
        LegacyPlannerStateSchema::V1 => digest_store_v1(journal_bytes),
        LegacyPlannerStateSchema::V2 => digest_store_v2(journal_bytes, &revoked),
    };
    if offset != bytes.len() || stored_digest != expected_digest {
        return Err(LegacyPlannerStateError::CorruptState);
    }
    let journal = PlannerJournalV1::reopen(journal_bytes)?;
    let actual_revoked = journal.revoked_digests();
    if schema == LegacyPlannerStateSchema::V2 && !actual_revoked.iter().copied().eq(revoked) {
        return Err(LegacyPlannerStateError::CorruptState);
    }
    if !actual_revoked.is_superset(&floor) {
        return Err(LegacyPlannerStateError::RevocationRegression);
    }
    Ok(LegacyPlannerState {
        schema,
        journal,
        original_bytes: bytes,
    })
}

/// Open an existing owner-private Unix directory without following its final
/// component. The host must control ancestors. Reads retain this handle even
/// if the pathname is later replaced.
#[cfg(unix)]
pub(crate) fn open_legacy_directory(root: &Path) -> Result<File, LegacyPlannerStateError> {
    let directory: File = rustix::fs::open(
        root,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::DIRECTORY
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::CLOEXEC,
        rustix::fs::Mode::empty(),
    )
    .map_err(|_| LegacyPlannerStateError::UnsafeStateDirectory)?
    .into();
    validate_directory(&directory)?;
    Ok(directory)
}

/// Read through a caller-retained private directory handle. Never reads
/// planner.next and never writes or upgrades the legacy envelope.
#[cfg(unix)]
pub(crate) fn read_legacy_state(
    directory: &File,
    recovery_floor: &[Digest32],
) -> Result<LegacyPlannerState, LegacyPlannerStateError> {
    use std::io::Read;

    let _ = recovery_floor_set(recovery_floor)?;
    let directory_before = validate_directory(directory)?;
    let mut file = open_private_file(directory, STATE_FILE, LegacyPlannerStateError::MissingState)?;
    let before = file
        .metadata()
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    if before.len() > MAX_STORE_BYTES as u64 {
        return Err(LegacyPlannerStateError::LimitExceeded);
    }
    same_directory_entry(directory, &file, STATE_FILE)?;
    let capacity =
        usize::try_from(before.len()).map_err(|_| LegacyPlannerStateError::LimitExceeded)?;
    let mut bytes = Vec::with_capacity(capacity);
    (&mut file)
        .take(before.len() + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    let after = file
        .metadata()
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    validate_read_snapshot(&before, &after, bytes.len())?;
    same_directory_entry(directory, &file, STATE_FILE)?;
    let directory_after = validate_directory(directory)?;
    if metadata_snapshot(&directory_before) != metadata_snapshot(&directory_after) {
        return Err(LegacyPlannerStateError::ChangedDuringRead);
    }
    decode_legacy_state(bytes, recovery_floor)
}

/// Hold the existing legacy writer lock for the entire explicit import.
/// Missing locks fail closed. This never creates, truncates or writes a lock.
#[cfg(unix)]
pub(crate) fn lock_legacy_state(directory: &File) -> Result<File, LegacyPlannerStateError> {
    let directory_before = validate_directory(directory)?;
    let file = open_private_file(directory, LOCK_FILE, LegacyPlannerStateError::MissingLock)?;
    let before = file
        .metadata()
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    match file.try_lock() {
        Ok(()) => {}
        Err(std::fs::TryLockError::WouldBlock) => return Err(LegacyPlannerStateError::StateLocked),
        Err(std::fs::TryLockError::Error(_)) => return Err(LegacyPlannerStateError::Unavailable),
    }
    let after = file
        .metadata()
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    if metadata_snapshot(&before) != metadata_snapshot(&after) {
        return Err(LegacyPlannerStateError::ChangedDuringRead);
    }
    same_directory_entry(directory, &file, LOCK_FILE)?;
    let directory_after = validate_directory(directory)?;
    if metadata_snapshot(&directory_before) != metadata_snapshot(&directory_after) {
        return Err(LegacyPlannerStateError::ChangedDuringRead);
    }
    Ok(file)
}

#[cfg(unix)]
fn open_private_file(
    directory: &File,
    name: &str,
    missing: LegacyPlannerStateError,
) -> Result<File, LegacyPlannerStateError> {
    use std::os::unix::fs::MetadataExt;

    let file: File = rustix::fs::openat(
        directory,
        name,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::NONBLOCK
            | rustix::fs::OFlags::CLOEXEC,
        rustix::fs::Mode::empty(),
    )
    .map_err(|error| match error {
        rustix::io::Errno::NOENT => missing,
        rustix::io::Errno::LOOP => LegacyPlannerStateError::UnsafeStateDirectory,
        _ => LegacyPlannerStateError::Unavailable,
    })?
    .into();
    let metadata = file
        .metadata()
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    if !metadata.is_file()
        || metadata.mode() & 0o077 != 0
        || metadata.nlink() != 1
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(LegacyPlannerStateError::UnsafeStateDirectory);
    }
    same_directory_entry(directory, &file, name)?;
    Ok(file)
}

#[cfg(not(unix))]
pub(crate) fn lock_legacy_state(_directory: &File) -> Result<File, LegacyPlannerStateError> {
    Err(LegacyPlannerStateError::UnsafeStateDirectory)
}

#[cfg(unix)]
fn validate_directory(directory: &File) -> Result<std::fs::Metadata, LegacyPlannerStateError> {
    use std::os::unix::fs::MetadataExt;

    let metadata = directory
        .metadata()
        .map_err(|_| LegacyPlannerStateError::Unavailable)?;
    if !metadata.is_dir()
        || metadata.mode() & 0o077 != 0
        || metadata.nlink() == 0
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(LegacyPlannerStateError::UnsafeStateDirectory);
    }
    Ok(metadata)
}

#[cfg(unix)]
fn same_directory_entry(
    directory: &File,
    file: &File,
    name: &str,
) -> Result<(), LegacyPlannerStateError> {
    let opened = rustix::fs::fstat(file).map_err(|_| LegacyPlannerStateError::Unavailable)?;
    let named = rustix::fs::statat(directory, name, rustix::fs::AtFlags::SYMLINK_NOFOLLOW)
        .map_err(|_| LegacyPlannerStateError::ChangedDuringRead)?;
    if opened.st_dev != named.st_dev
        || opened.st_ino != named.st_ino
        || opened.st_mode != named.st_mode
    {
        return Err(LegacyPlannerStateError::ChangedDuringRead);
    }
    Ok(())
}

#[cfg(unix)]
#[derive(Eq, PartialEq)]
struct MetadataSnapshot {
    device: u64,
    inode: u64,
    mode: u32,
    uid: u32,
    gid: u32,
    links: u64,
    bytes: u64,
    modified: (i64, i64),
    changed: (i64, i64),
}

#[cfg(unix)]
fn metadata_snapshot(metadata: &std::fs::Metadata) -> MetadataSnapshot {
    use std::os::unix::fs::MetadataExt;

    MetadataSnapshot {
        device: metadata.dev(),
        inode: metadata.ino(),
        mode: metadata.mode(),
        uid: metadata.uid(),
        gid: metadata.gid(),
        links: metadata.nlink(),
        bytes: metadata.len(),
        modified: (metadata.mtime(), metadata.mtime_nsec()),
        changed: (metadata.ctime(), metadata.ctime_nsec()),
    }
}

#[cfg(unix)]
fn validate_read_snapshot(
    before: &std::fs::Metadata,
    after: &std::fs::Metadata,
    bytes_read: usize,
) -> Result<(), LegacyPlannerStateError> {
    if metadata_snapshot(before) != metadata_snapshot(after)
        || u64::try_from(bytes_read).ok() != Some(before.len())
    {
        return Err(LegacyPlannerStateError::ChangedDuringRead);
    }
    Ok(())
}

#[cfg(not(unix))]
pub(crate) fn open_legacy_directory(_root: &Path) -> Result<File, LegacyPlannerStateError> {
    Err(LegacyPlannerStateError::UnsafeStateDirectory)
}

#[cfg(not(unix))]
pub(crate) fn read_legacy_state(
    _directory: &File,
    _recovery_floor: &[Digest32],
) -> Result<LegacyPlannerState, LegacyPlannerStateError> {
    Err(LegacyPlannerStateError::UnsafeStateDirectory)
}

fn digest_store_v1(journal_bytes: &[u8]) -> Digest32 {
    let mut bytes = b"hepta.control.planner-store.v1\0".to_vec();
    bytes.extend_from_slice(journal_bytes);
    Digest32::of_bytes(&bytes)
}

fn digest_store_v2(journal_bytes: &[u8], revoked: &[Digest32]) -> Digest32 {
    let mut bytes = b"hepta.control.planner-store.v2\0".to_vec();
    bytes.extend_from_slice(journal_bytes);
    bytes.extend_from_slice(&(revoked.len() as u32).to_be_bytes());
    for digest in revoked {
        bytes.extend_from_slice(digest.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn read_u32(bytes: &[u8], offset: &mut usize) -> Result<usize, LegacyPlannerStateError> {
    let end = (*offset)
        .checked_add(4)
        .ok_or(LegacyPlannerStateError::CorruptState)?;
    let value = u32::from_be_bytes(
        bytes
            .get(*offset..end)
            .ok_or(LegacyPlannerStateError::CorruptState)?
            .try_into()
            .map_err(|_| LegacyPlannerStateError::CorruptState)?,
    );
    *offset = end;
    usize::try_from(value).map_err(|_| LegacyPlannerStateError::CorruptState)
}

fn read_digest(bytes: &[u8], offset: &mut usize) -> Result<Digest32, LegacyPlannerStateError> {
    let end = (*offset)
        .checked_add(DIGEST_BYTES)
        .ok_or(LegacyPlannerStateError::CorruptState)?;
    let value: [u8; DIGEST_BYTES] = bytes
        .get(*offset..end)
        .ok_or(LegacyPlannerStateError::CorruptState)?
        .try_into()
        .map_err(|_| LegacyPlannerStateError::CorruptState)?;
    *offset = end;
    Ok(Digest32::from_array(value))
}

#[cfg(test)]
#[path = "planner_legacy_state_tests.rs"]
mod tests;
