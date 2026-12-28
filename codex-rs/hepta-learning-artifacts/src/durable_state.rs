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
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Read;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::Component;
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
    Durability(crate::HostDurabilityError),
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

impl From<crate::HostDurabilityError> for DurableStateError {
    fn from(error: crate::HostDurabilityError) -> Self {
        match error {
            crate::HostDurabilityError::Indeterminate(source) => Self::Indeterminate {
                source,
                snapshot_digest: None,
            },
            error @ (crate::HostDurabilityError::InvalidPath
            | crate::HostDurabilityError::ExistingTarget
            | crate::HostDurabilityError::DirectorySyncUnsupported
            | crate::HostDurabilityError::Io(_)) => Self::Durability(error),
        }
    }
}

impl From<ProductionOwnerError> for DurableStateError {
    fn from(value: ProductionOwnerError) -> Self {
        Self::Owner(value)
    }
}

/// Snapshot persistence used under the host's exclusive writer lease.
///
/// Protect parent traversal and retain the lease across construction, comparison,
/// publication and recovery. These path APIs neither acquire that lease nor
/// authenticate CURRENT, and they grant no route or effect authority.
///
/// Unix retains the existing private-root provisioning and 0600 file contract.
/// Windows accepts an already protected parent only after its actual directory
/// flush succeeds; it does not enable the generic host provisioning profile or
/// create a missing owner root. Unsupported synchronization remains an error.
///
/// Reopen authenticates the signed state and synchronizes the retained file and
/// its parent. Uncertain staging files are never adopted, removed or retried
/// automatically. A successful flush is not a physical power-loss qualification.
#[derive(Clone, Copy, Debug, Default)]
pub struct DurableStateOwnerV1;

impl DurableStateOwnerV1 {
    /// Compatibility snapshot replacement. It is not an inter-process CAS.
    /// Lifecycle owners should use the fenced methods while holding the host lease.
    pub fn persist(
        path: impl AsRef<Path>,
        snapshot: &StateCheckpointSnapshotV1,
    ) -> Result<Digest32, DurableStateError> {
        // Complete bounded encoding before any persistence is attempted.
        let encoded = encode(snapshot)?;
        let path = if path.as_ref().is_absolute() {
            path.as_ref().to_path_buf()
        } else {
            std::env::current_dir()?.join(path.as_ref())
        };
        let parent = path.parent().ok_or(DurableStateError::Corrupt)?;
        if path.file_name().is_none()
            || path
                .components()
                .any(|component| matches!(component, Component::ParentDir | Component::CurDir))
        {
            return Err(crate::HostDurabilityError::InvalidPath.into());
        }
        let snapshot_digest = Digest32::of_bytes(&encoded);
        let temporary =
            path.with_extension(format!("tmp-{}-{snapshot_digest}", std::process::id()));
        if temporary == path || temporary.parent() != Some(parent) {
            return Err(crate::HostDurabilityError::InvalidPath.into());
        }
        #[cfg(unix)]
        crate::provision_private_root_v1(parent)?;
        #[cfg(windows)]
        match fs::symlink_metadata(parent) {
            Ok(_) => {}
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                // Keep the existing no-provisioning refusal on this platform.
                crate::provision_private_root_v1(parent)?;
            }
            Err(error) => return Err(error.into()),
        }
        #[cfg(not(any(unix, windows)))]
        crate::provision_private_root_v1(parent)?;
        reject_snapshot_path(&path)?;
        crate::snapshot_directory::sync_directory(parent)?;
        reject_snapshot_path(&temporary)?;
        let result = (|| -> io::Result<()> {
            let mut options = OpenOptions::new();
            options.create_new(true).write(true);
            #[cfg(unix)]
            options.mode(/*mode*/ 0o600);
            let mut file = options.open(&temporary)?;
            file.write_all(&encoded)?;
            file.sync_all()?;
            drop(file);
            fs::rename(&temporary, &path)?;
            sync_parent(&path)
        })();
        result.map_err(|source| DurableStateError::Indeterminate {
            source,
            snapshot_digest: Some(snapshot_digest),
        })?;
        Ok(snapshot_digest)
    }

    /// Return the complete encoded file digest after bounded format validation.
    /// This is a predecessor identity, not signed-state or product authorization.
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

    /// Bind a persisted transition to this owner's complete confirmed snapshot.
    /// An absent file permits initial publication under the exclusive host lease.
    /// An existing file must match the exact owner before-image; observing an
    /// arbitrary newer file digest is not permission to overwrite it.
    pub fn predecessor_for_snapshot(
        path: impl AsRef<Path>,
        snapshot: &StateCheckpointSnapshotV1,
    ) -> Result<Option<Digest32>, DurableStateError> {
        let expected = Digest32::of_bytes(&encode(snapshot)?);
        let actual = Self::snapshot_digest(path)?;
        if actual.is_some_and(|digest| digest != expected) {
            return Err(DurableStateError::PredecessorMismatch {
                expected: Some(expected),
                actual,
            });
        }
        Ok(actual)
    }

    /// Compare and replace while the caller holds the exclusive host lease.
    /// None expects absence. This comparison is not a lock or an authenticated
    /// CURRENT observation. The complete snapshot is encoded before file mutation.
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

    /// Decode bounded bytes. Use reopen to authenticate the signed owner state.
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

fn reject_snapshot_path(path: &Path) -> Result<(), DurableStateError> {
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
    reject_snapshot_path(path)?;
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
        value.copy_from_slice(self.take(/*count*/ 8)?);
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
        value.copy_from_slice(self.take(/*count*/ 32)?);
        Ok(Digest32::from_array(value))
    }
    fn optional_digest(&mut self) -> Result<Option<Digest32>, DurableStateError> {
        match self.take(/*count*/ 1)?[0] {
            0 => Ok(None),
            1 => Ok(Some(self.digest()?)),
            _ => Err(DurableStateError::Corrupt),
        }
    }
    fn signature(&mut self) -> Result<[u8; 64], DurableStateError> {
        let mut value = [0; 64];
        value.copy_from_slice(self.take(/*count*/ 64)?);
        Ok(value)
    }
}

#[cfg(all(test, any(unix, windows)))]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;
    #[test]
    fn snapshot_round_trip_reopens_signed_bytes_and_active_head() {
        let key = SigningKey::from_bytes(&[31; 32]);
        let owner_id = StableId::new("durable.state.owner").expect("id");
        let cell_id = StableId::new("cell.durable").expect("id");
        let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
        let receipt = owner
            .commit(
                StableId::new("operation.durable.1").expect("id"),
                cell_id.clone(),
                Generation::new(/*value*/ 1).expect("generation"),
                Digest32::of_bytes(b"schema"),
                Digest32::ZERO,
                b"real-state".to_vec(),
                /*host_evidence_digest*/ None,
                /*observer_evidence_digest*/ None,
            )
            .expect("commit");
        let directory = crate::test_support::artifact_test_dir().keep();
        let path = directory.join("state.snapshot");
        let digest = DurableStateOwnerV1::persist(&path, &owner.snapshot()).expect("persist");
        assert!(!digest.is_zero());
        let reopened = DurableStateOwnerV1::reopen(&path, owner_id, key).expect("reopen");
        assert_eq!(
            reopened.reload(&cell_id, &receipt).expect("reload"),
            b"real-state"
        );
        std::fs::remove_dir_all(directory).expect("cleanup");
    }

    #[test]
    fn tampering_with_state_bytes_or_tombstone_receipt_is_rejected() {
        let key = SigningKey::from_bytes(&[32; 32]);
        let owner_id = StableId::new("durable.state.owner.tamper").expect("id");
        let cell_id = StableId::new("cell.durable.tamper").expect("id");
        let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
        owner
            .commit(
                StableId::new("operation.durable.tamper").expect("id"),
                cell_id.clone(),
                Generation::new(/*value*/ 1).expect("generation"),
                Digest32::of_bytes(b"schema"),
                Digest32::ZERO,
                b"state".to_vec(),
                /*host_evidence_digest*/ None,
                /*observer_evidence_digest*/ None,
            )
            .expect("commit");
        owner
            .tombstone(
                cell_id,
                Generation::new(/*value*/ 2).expect("generation"),
                Digest32::of_bytes(b"retire"),
            )
            .expect("tombstone");
        let directory = crate::test_support::artifact_test_dir().keep();
        let path = directory.join("state.snapshot");
        DurableStateOwnerV1::persist(&path, &owner.snapshot()).expect("persist");
        let mut bytes = std::fs::read(&path).expect("read");
        let index = bytes.len().saturating_sub(80);
        bytes[index] ^= 1;
        std::fs::write(&path, bytes).expect("tamper");
        assert!(DurableStateOwnerV1::reopen(&path, owner_id, key).is_err());
        std::fs::remove_dir_all(directory).expect("cleanup");
    }

    #[test]
    fn fenced_snapshot_persist_rejects_stale_predecessor() {
        let key = SigningKey::from_bytes(&[34; 32]);
        let owner_id = StableId::new("durable.state.owner.fence").expect("id");
        let cell_id = StableId::new("cell.durable.fence").expect("id");
        let mut owner = StateCheckpointOwnerV1::new(owner_id, key).expect("owner");
        owner
            .commit(
                StableId::new("operation.durable.fence.1").expect("id"),
                cell_id.clone(),
                Generation::new(/*value*/ 1).expect("generation"),
                Digest32::of_bytes(b"schema"),
                Digest32::ZERO,
                b"first".to_vec(),
                /*host_evidence_digest*/ None,
                /*observer_evidence_digest*/ None,
            )
            .expect("commit");
        let directory = crate::test_support::artifact_test_dir().keep();
        let path = directory.join("state.snapshot");
        let first_digest = DurableStateOwnerV1::persist_if_digest(
            &path,
            &owner.snapshot(),
            /*expected_digest*/ None,
        )
        .expect("initial fenced persist");
        assert_eq!(
            DurableStateOwnerV1::snapshot_digest(&path).expect("digest"),
            Some(first_digest)
        );

        let mut successor = owner.clone();
        let first = successor
            .snapshot()
            .entries
            .first()
            .map(|(receipt, _)| receipt.clone())
            .expect("first receipt");
        successor
            .commit(
                StableId::new("operation.durable.fence.2").expect("id"),
                cell_id,
                Generation::new(/*value*/ 1).expect("generation"),
                Digest32::of_bytes(b"schema"),
                first.state_digest,
                b"second".to_vec(),
                /*host_evidence_digest*/ None,
                /*observer_evidence_digest*/ None,
            )
            .expect("successor");
        let second_digest = DurableStateOwnerV1::persist_if_digest(
            &path,
            &successor.snapshot(),
            Some(first_digest),
        )
        .expect("successor fenced persist");
        assert_ne!(first_digest, second_digest);

        let stale =
            DurableStateOwnerV1::persist_if_digest(&path, &owner.snapshot(), Some(first_digest));
        assert!(matches!(
            stale,
            Err(DurableStateError::PredecessorMismatch {
                expected: Some(expected),
                actual: Some(actual),
            }) if expected == first_digest && actual == second_digest
        ));
        std::fs::remove_dir_all(directory).expect("cleanup");
    }

    #[test]
    fn snapshot_without_active_head_is_rejected_on_reopen() {
        let key = SigningKey::from_bytes(&[33; 32]);
        let owner_id = StableId::new("durable.state.owner.active-head").expect("id");
        let cell_id = StableId::new("cell.durable.active-head").expect("id");
        let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
        owner
            .commit(
                StableId::new("operation.durable.active-head").expect("id"),
                cell_id,
                Generation::new(/*value*/ 1).expect("generation"),
                Digest32::of_bytes(b"schema"),
                Digest32::ZERO,
                b"state".to_vec(),
                /*host_evidence_digest*/ None,
                /*observer_evidence_digest*/ None,
            )
            .expect("commit");
        let mut snapshot = owner.snapshot();
        snapshot.active_heads.clear();
        let directory = crate::test_support::artifact_test_dir().keep();
        let path = directory.join("state.snapshot");
        DurableStateOwnerV1::persist(&path, &snapshot).expect("persist");
        assert!(DurableStateOwnerV1::reopen(&path, owner_id, key).is_err());
        std::fs::remove_dir_all(directory).expect("cleanup");
    }
}

#[cfg(all(test, not(unix)))]
#[test]
fn unsupported_checkpoint_writer_leaves_no_owner_root() {
    let temp = tempfile::tempdir().expect("fixture directory");
    let root = temp.path().join("uncreated-owner");
    let path = root.join("state.snapshot");
    let snapshot = StateCheckpointSnapshotV1 {
        entries: Vec::new(),
        tombstones: Vec::new(),
        active_heads: Vec::new(),
    };
    assert!(matches!(
        DurableStateOwnerV1::persist(&path, &snapshot),
        Err(DurableStateError::Durability(
            crate::HostDurabilityError::DirectorySyncUnsupported
        ))
    ));
    assert!(!root.exists());
}

#[cfg(all(test, any(unix, windows)))]
#[path = "durable_state_bounds_tests.rs"]
mod bounds_tests;
