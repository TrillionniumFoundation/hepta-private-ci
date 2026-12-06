//! Create-only snapshots and candidate payloads over host-authorized targets.
//! The host authenticates target paths, receipts, current revocations and selection.

#[path = "storage_capability.rs"]
mod capability;
#[path = "storage_codec.rs"]
mod codec;

pub use capability::CreateOnlyArtifactFile;
pub(crate) use capability::resolve_beneath_trusted_root;
use codec::decode_event;
use codec::decode_head_witness;
pub(crate) use codec::encode_head_witness;
pub(crate) use codec::encode_snapshot;

use std::error::Error;
use std::fmt;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::ArtifactEvent;
use crate::ArtifactKind;
use crate::ArtifactManifest;
use crate::ArtifactRegistry;
use crate::RegistryAppendDisposition;
use crate::RegistryHeadRequirementV1;
use crate::RegistryHeadWitnessV1;
use crate::StateChange;
use crate::limits::MAX_DURABLE_ARTIFACT_RECORDS;

const MAX_SNAPSHOT: usize = 8 * 1024 * 1024;
const MAX_PAYLOAD: usize = 64 * 1024 * 1024;
const MAX_HEAD: usize = 4096;
const MAGIC: &str = "HEPTAR01";
const HEAD_MAGIC: &str = "HEPTAH01";

/// Exact bytes and history witness. This is not a signature or acceptance.
/// Retain and authenticate it outside the suspect file; never derive an expected
/// receipt from the file being checked. The host enforces latest revocation state.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RegistrySnapshotReceipt {
    pub binding: Digest32,
    pub head_digest: Digest32,
    pub file_digest: Digest32,
    pub records: usize,
    pub encoded_bytes: usize,
}

/// Exact bytes and validation witness for the host-published current registry
/// head.  The file is only a distribution channel: the caller still supplies
/// an independently authenticated witness and requirement, and this crate
/// grants no selection, activation or release authority.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct RegistryHeadWitnessReceipt {
    pub binding: Digest32,
    pub witness_digest: Digest32,
    pub file_digest: Digest32,
    pub encoded_bytes: usize,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ArtifactStorageError {
    InvalidBinding,
    InvalidPath,
    PathEscape,
    Unscoped,
    ScopeMismatch,
    InvalidReceipt,
    InvalidHeadWitness,
    HeadWitnessMismatch,
    Busy,
    NotRegular,
    AlreadyExists,
    Capacity,
    Corrupt,
    Semantic,
    Unavailable,
    PayloadMismatch,
    Indeterminate,
    Io(io::ErrorKind),
}

impl fmt::Display for ArtifactStorageError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for ArtifactStorageError {}
impl From<io::Error> for ArtifactStorageError {
    fn from(value: io::Error) -> Self {
        Self::Io(value.kind())
    }
}

/// Validate and encode a registry snapshot before creating its final path.
/// This avoids a zero-length orphan when semantic validation fails.
pub fn write_registry_snapshot_beneath(
    root: impl AsRef<Path>,
    relative: impl AsRef<Path>,
    registry: &ArtifactRegistry,
    binding: Digest32,
) -> Result<RegistrySnapshotReceipt, ArtifactStorageError> {
    if binding.is_zero() {
        return Err(ArtifactStorageError::InvalidBinding);
    }
    let bytes = encode_snapshot(registry, binding)?;
    let receipt = RegistrySnapshotReceipt {
        binding,
        head_digest: registry.snapshot().head_digest,
        file_digest: Digest32::of_bytes(&bytes),
        records: registry.records().len(),
        encoded_bytes: bytes.len(),
    };
    write_new(
        CreateOnlyArtifactFile::create_beneath_trusted_root(root, relative)?,
        &bytes,
    )?;
    Ok(receipt)
}

/// Validate a current-head witness before creating its final path.
pub fn write_registry_head_witness_beneath(
    root: impl AsRef<Path>,
    relative: impl AsRef<Path>,
    witness: &RegistryHeadWitnessV1,
    requirement: &RegistryHeadRequirementV1,
    binding: Digest32,
) -> Result<RegistryHeadWitnessReceipt, ArtifactStorageError> {
    if binding.is_zero() {
        return Err(ArtifactStorageError::InvalidBinding);
    }
    let validated = crate::validate_registry_head_witness(witness, requirement)
        .map_err(|_| ArtifactStorageError::InvalidHeadWitness)?;
    let bytes = encode_head_witness(witness, binding)?;
    let receipt = RegistryHeadWitnessReceipt {
        binding,
        witness_digest: validated.witness_digest,
        file_digest: Digest32::of_bytes(&bytes),
        encoded_bytes: bytes.len(),
    };
    write_new(
        CreateOnlyArtifactFile::create_beneath_trusted_root(root, relative)?,
        &bytes,
    )?;
    Ok(receipt)
}

/// Validate candidate eligibility, exact length and content digest before the
/// final path exists. Write/sync failures remain indeterminate and require host
/// reconciliation, but rejected bytes do not leave validation orphans.
pub fn write_candidate_payload_beneath(
    root: impl AsRef<Path>,
    relative: impl AsRef<Path>,
    registry: &ArtifactRegistry,
    artifact: &StableId,
    bytes: &[u8],
) -> Result<Digest32, ArtifactStorageError> {
    let manifest = eligible_manifest(registry, artifact)?;
    validate_payload(manifest, bytes)?;
    write_new(
        CreateOnlyArtifactFile::create_beneath_trusted_root(root, relative)?,
        bytes,
    )?;
    Ok(manifest.content_digest)
}

/// Write a new immutable snapshot; an existing file is never overwritten.
/// Directory durability, witness publication, retention and selection are host work.
pub fn write_registry_snapshot(
    file: CreateOnlyArtifactFile,
    registry: &ArtifactRegistry,
    binding: Digest32,
) -> Result<RegistrySnapshotReceipt, ArtifactStorageError> {
    if binding.is_zero() {
        return Err(ArtifactStorageError::InvalidBinding);
    }
    let bytes = encode_snapshot(registry, binding)?;
    let receipt = RegistrySnapshotReceipt {
        binding,
        head_digest: registry.snapshot().head_digest,
        file_digest: Digest32::of_bytes(&bytes),
        records: registry.records().len(),
        encoded_bytes: bytes.len(),
    };
    write_new(file, &bytes)?;
    Ok(receipt)
}

/// Publish one validated current-head witness through a create-only file.
/// Validation happens before bytes are written; a stale or malformed witness
/// therefore cannot become a current-head distribution record by accident.
pub fn write_registry_head_witness(
    file: CreateOnlyArtifactFile,
    witness: &RegistryHeadWitnessV1,
    requirement: &RegistryHeadRequirementV1,
    binding: Digest32,
) -> Result<RegistryHeadWitnessReceipt, ArtifactStorageError> {
    if binding.is_zero() {
        return Err(ArtifactStorageError::InvalidBinding);
    }
    let validated = crate::validate_registry_head_witness(witness, requirement)
        .map_err(|_| ArtifactStorageError::InvalidHeadWitness)?;
    let bytes = encode_head_witness(witness, binding)?;
    let receipt = RegistryHeadWitnessReceipt {
        binding,
        witness_digest: validated.witness_digest,
        file_digest: Digest32::of_bytes(&bytes),
        encoded_bytes: bytes.len(),
    };
    write_new(file, &bytes)?;
    Ok(receipt)
}

/// Read and revalidate a distributed current-head witness.  The caller must
/// retain the receipt independently of the file and provide the current
/// requirement; an old self-consistent file is rejected by that requirement.
pub fn read_registry_head_witness(
    file: File,
    expected: RegistryHeadWitnessReceipt,
    requirement: &RegistryHeadRequirementV1,
) -> Result<RegistryHeadWitnessV1, ArtifactStorageError> {
    if expected.binding.is_zero()
        || expected.witness_digest.is_zero()
        || expected.file_digest.is_zero()
        || expected.encoded_bytes == 0
        || expected.encoded_bytes > MAX_HEAD
    {
        return Err(ArtifactStorageError::InvalidReceipt);
    }
    let bytes = read_bounded(
        file,
        MAX_HEAD,
        expected.encoded_bytes as u64,
        ArtifactStorageError::Corrupt,
    )?;
    if bytes.len() != expected.encoded_bytes || Digest32::of_bytes(&bytes) != expected.file_digest {
        return Err(ArtifactStorageError::Corrupt);
    }
    let witness = decode_head_witness(&bytes, expected.binding)?;
    let validated = crate::validate_registry_head_witness(&witness, requirement)
        .map_err(|_| ArtifactStorageError::HeadWitnessMismatch)?;
    if validated.witness_digest != expected.witness_digest
        || encode_head_witness(&witness, expected.binding)? != bytes
    {
        return Err(ArtifactStorageError::HeadWitnessMismatch);
    }
    Ok(witness)
}

/// Rebuild the same canonical registry and revocation lineage from exact bytes.
/// Accepts a read-only file and uses a shared lock, never a writer recovery path.
/// There is no repair, initialization, old-snapshot fallback or selected pointer.
pub fn read_registry_snapshot(
    file: File,
    expected: RegistrySnapshotReceipt,
) -> Result<ArtifactRegistry, ArtifactStorageError> {
    if expected.binding.is_zero()
        || expected.file_digest.is_zero()
        || expected.records > MAX_DURABLE_ARTIFACT_RECORDS
        || expected.encoded_bytes > MAX_SNAPSHOT
        || expected.encoded_bytes == 0
        || (expected.records == 0) != expected.head_digest.is_zero()
    {
        return Err(ArtifactStorageError::InvalidReceipt);
    }
    let bytes = read_bounded(
        file,
        MAX_SNAPSHOT,
        expected.encoded_bytes as u64,
        ArtifactStorageError::Corrupt,
    )?;
    if bytes.len() != expected.encoded_bytes || Digest32::of_bytes(&bytes) != expected.file_digest {
        return Err(ArtifactStorageError::Corrupt);
    }
    let text = std::str::from_utf8(&bytes).map_err(|_| ArtifactStorageError::Corrupt)?;
    let mut lines = text.lines();
    if lines.next() != Some(MAGIC)
        || lines.next() != Some(expected.binding.to_string().as_str())
        || lines.next() != Some(expected.records.to_string().as_str())
    {
        return Err(ArtifactStorageError::Corrupt);
    }
    let mut registry = ArtifactRegistry::new();
    for line in lines {
        if registry.records().len() >= expected.records || line.len() > 2048 {
            return Err(ArtifactStorageError::Corrupt);
        }
        let receipt = registry
            .append(decode_event(line)?)
            .map_err(|_| ArtifactStorageError::Semantic)?;
        if receipt.disposition != RegistryAppendDisposition::Appended {
            return Err(ArtifactStorageError::Corrupt);
        }
    }
    if registry.records().len() != expected.records
        || registry.snapshot().head_digest != expected.head_digest
        || encode_snapshot(&registry, expected.binding)? != bytes
    {
        return Err(ArtifactStorageError::Corrupt);
    }
    Ok(registry)
}

/// Persist exactly the bytes of a currently eligible candidate, never select it.
pub fn write_candidate_payload(
    file: CreateOnlyArtifactFile,
    registry: &ArtifactRegistry,
    artifact: &StableId,
    bytes: &[u8],
) -> Result<Digest32, ArtifactStorageError> {
    let manifest = eligible_manifest(registry, artifact)?;
    validate_payload(manifest, bytes)?;
    write_new(file, bytes)?;
    Ok(manifest.content_digest)
}

/// Load candidate bytes using a CURRENT host-authenticated registry snapshot.
/// A read-only handle is sufficient. Successful loading is not authority to
/// execute, install or select the bytes, nor proof of continued revocation freshness.
pub fn read_candidate_payload(
    file: File,
    registry: &ArtifactRegistry,
    artifact: &StableId,
) -> Result<Vec<u8>, ArtifactStorageError> {
    let manifest = eligible_manifest(registry, artifact)?;
    let bytes = read_bounded(
        file,
        MAX_PAYLOAD,
        manifest.encoded_size_bytes,
        ArtifactStorageError::PayloadMismatch,
    )?;
    validate_payload(manifest, &bytes)?;
    Ok(bytes)
}

fn eligible_manifest<'a>(
    registry: &'a ArtifactRegistry,
    artifact: &StableId,
) -> Result<&'a ArtifactManifest, ArtifactStorageError> {
    if !registry.is_eligible(artifact) {
        return Err(ArtifactStorageError::Unavailable);
    }
    registry
        .manifest(artifact)
        .ok_or(ArtifactStorageError::Unavailable)
}

fn validate_payload(manifest: &ArtifactManifest, bytes: &[u8]) -> Result<(), ArtifactStorageError> {
    if bytes.is_empty() || bytes.len() > MAX_PAYLOAD {
        return Err(ArtifactStorageError::Capacity);
    }
    if bytes.len() as u64 != manifest.encoded_size_bytes
        || Digest32::of_bytes(bytes) != manifest.content_digest
    {
        return Err(ArtifactStorageError::PayloadMismatch);
    }
    Ok(())
}

enum LockKind {
    Shared,
    Exclusive,
}

struct LockedFile(File);

impl Drop for LockedFile {
    fn drop(&mut self) {
        // Normal close alone can leave a lock on a transient inherited open
        // description. Release only the lock this guard successfully acquired.
        // This is not a commit acknowledgement or a forced-exit guarantee.
        let _ = self.0.unlock();
    }
}

fn lock(file: File, kind: LockKind) -> Result<LockedFile, ArtifactStorageError> {
    if !file.metadata()?.is_file() {
        return Err(ArtifactStorageError::NotRegular);
    }
    let result = match kind {
        LockKind::Shared => file.try_lock_shared(),
        LockKind::Exclusive => file.try_lock(),
    };
    match result {
        Ok(()) => Ok(LockedFile(file)),
        Err(TryLockError::WouldBlock) => Err(ArtifactStorageError::Busy),
        Err(TryLockError::Error(error)) => Err(error.into()),
    }
}

pub(crate) fn write_new(
    file: CreateOnlyArtifactFile,
    bytes: &[u8],
) -> Result<(), ArtifactStorageError> {
    let CreateOnlyArtifactFile {
        file,
        parent_directory,
    } = file;
    let mut guard = lock(file, LockKind::Exclusive)?;
    if guard.0.metadata()?.len() != 0 {
        // Atomic creation already proved the target did not exist. Bytes appearing
        // before the guarded write are interference, so completion is unknown.
        return Err(ArtifactStorageError::Indeterminate);
    }
    guard.0.seek(SeekFrom::Start(0))?;
    guard
        .0
        .write_all(bytes)
        .and_then(|()| guard.0.sync_all())
        .map_err(|_| ArtifactStorageError::Indeterminate)?;
    if let Some(parent) = parent_directory {
        parent
            .sync_all()
            .map_err(|_| ArtifactStorageError::Indeterminate)?;
    }
    Ok(())
}

pub(crate) fn read_bounded(
    file: File,
    limit: usize,
    expected_bytes: u64,
    mismatch: ArtifactStorageError,
) -> Result<Vec<u8>, ArtifactStorageError> {
    if expected_bytes > limit as u64 {
        return Err(ArtifactStorageError::Capacity);
    }
    let mut guard = lock(file, LockKind::Shared)?;
    let observed_bytes = guard.0.metadata()?.len();
    // A tiny pin must not force a full global-quota read of a different file.
    // Check under the shared lock before seeking, allocating or hashing bytes.
    validate_read_length(observed_bytes, expected_bytes, limit, mismatch)?;
    guard.0.seek(SeekFrom::Start(0))?;
    let mut bytes = Vec::new();
    (&mut guard.0)
        .take(expected_bytes + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err(ArtifactStorageError::Capacity);
    }
    // Locks are advisory on some hosts. Refuse observed growth/truncation too;
    // the caller still verifies the full digest against its independent pin.
    validate_read_length(guard.0.metadata()?.len(), expected_bytes, limit, mismatch)?;
    if bytes.len() as u64 != expected_bytes {
        return Err(mismatch);
    }
    Ok(bytes)
}

fn validate_read_length(
    observed_bytes: u64,
    expected_bytes: u64,
    limit: usize,
    mismatch: ArtifactStorageError,
) -> Result<(), ArtifactStorageError> {
    if observed_bytes > limit as u64
        || (observed_bytes == 0 && mismatch == ArtifactStorageError::PayloadMismatch)
    {
        return Err(ArtifactStorageError::Capacity);
    }
    if observed_bytes != expected_bytes {
        return Err(mismatch);
    }
    Ok(())
}

#[cfg(test)]
#[path = "storage_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "storage_lock_tests.rs"]
mod lock_tests;

#[cfg(test)]
#[path = "storage_budget_tests.rs"]
mod budget_tests;
