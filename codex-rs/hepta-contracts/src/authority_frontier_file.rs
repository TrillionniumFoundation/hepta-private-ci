//! A private external CAS frontier for one host-owned authority.
//!
//! The host must keep this directory outside the local authority's rollback
//! domain and custody. This detects rollback of that local authority, not a
//! coordinated rollback of both stores or a malicious frontier administrator.
//! Frames detect damage; their hashes are not signatures or hardware attestation.

use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::sync::Mutex;

use rustix::fs::AtFlags;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use serde::Deserialize;
use serde::Serialize;
use serde::de::DeserializeOwned;
use sha2::Digest;
use sha2::Sha256;

use crate::AuthorityFrontierStore;
use crate::AuthorityTrustError as E;

const NAME: &str = "authority-frontier.v1";
const MAGIC: &[u8; 8] = b"HPTAFR01";
const DOMAIN: &[u8] = b"hepta.authority-frontier-file.frame.v1\0";
const MAX_FRAME: usize = 16 * 1024;
const MAX_FILE: usize = 16 * 1024 * 1024;

#[path = "authority_frontier_clock_bytes.rs"]
mod clock_bytes;
use clock_bytes::HistoryRevalidation;

/// One exclusive, bounded frontier history. F is the authority's complete
/// frontier value, not a lease, permission, clock, or source of new authority.
/// A failed persistence operation fences this instance; recovery reopens the
/// original directory and refuses incomplete frames instead of repairing them.
#[derive(Debug)]
pub struct FileAuthorityFrontierStoreV1<F> {
    owner_id: String,
    inner: Mutex<Store<F>>,
}

#[derive(Debug)]
struct Store<F> {
    directory: File,
    file: File,
    identity: (u64, u64),
    snapshot: Snapshot<F>,
    // Enabled only by the u64-specific constructors, never generic F.
    clock_bytes: Option<Vec<u8>>,
    poisoned: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct Snapshot<F> {
    value: F,
    sequence: u64,
    digest: [u8; 32],
    bytes: usize,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Record<F> {
    schema_version: u32,
    owner_id: String,
    sequence: u64,
    previous: [u8; 32],
    value: F,
}

impl<F: Serialize + DeserializeOwned + Clone + Eq + Send> FileAuthorityFrontierStoreV1<F> {
    /// Conservative pure capacity check using the original complete record
    /// encoder. This grants no authority and creates/advances no store. The
    /// caller must supply an upper bound on its value's encoded size; maximum
    /// sequence/digest widths cover every later frame's envelope.
    pub fn validate_record_capacity(owner_id: &str, value: &F) -> Result<(), E> {
        validate_owner(owner_id)?;
        let record = Record {
            schema_version: 1,
            owner_id: owner_id.to_owned(),
            sequence: u64::MAX,
            previous: [u8::MAX; 32],
            value,
        };
        encode_frame(&record)?;
        Ok(())
    }

    /// Initialize only an absent named file in an already private directory.
    /// The trusted host supplies the genuine initial frontier for a new scope.
    /// Existing files, including empty or incomplete ones, are never replaced.
    pub fn create(directory: File, owner_id: String, initial: F) -> Result<Self, E> {
        Self::create_revalidated(
            directory,
            owner_id,
            initial,
            HistoryRevalidation::FullRecords,
        )
    }

    fn create_revalidated(
        directory: File,
        owner_id: String,
        initial: F,
        revalidation: HistoryRevalidation,
    ) -> Result<Self, E> {
        validate_owner(&owner_id)?;
        check_directory(&directory)?;
        let record = Record {
            schema_version: 1,
            owner_id: owner_id.clone(),
            sequence: 0,
            previous: [0; 32],
            value: &initial,
        };
        let (frame, digest) = encode_frame(&record)?;
        let mut file: File = rustix::fs::openat(
            &directory,
            NAME,
            OFlags::RDWR
                | OFlags::CREATE
                | OFlags::EXCL
                | OFlags::NOFOLLOW
                | OFlags::CLOEXEC
                | OFlags::NONBLOCK,
            Mode::RUSR | Mode::WUSR,
        )
        .map_err(|error| match error {
            rustix::io::Errno::EXIST => E::Conflict,
            _ => E::Unavailable,
        })?
        .into();
        file.try_lock().map_err(|_| E::Conflict)?;
        let metadata = file.metadata().map_err(|_| E::Unavailable)?;
        let identity = (metadata.dev(), metadata.ino());
        check_file(&directory, &file, identity, /*expected_bytes*/ 0)?;
        file.write_all(MAGIC).map_err(|_| E::Unavailable)?;
        file.write_all(&frame).map_err(|_| E::Unavailable)?;
        file.sync_all().map_err(|_| E::Unavailable)?;
        directory.sync_all().map_err(|_| E::Unavailable)?;
        let bytes = MAGIC.len() + frame.len();
        check_file(&directory, &file, identity, bytes)?;
        Ok(Self {
            owner_id,
            inner: Mutex::new(Store {
                directory,
                file,
                identity,
                snapshot: Snapshot {
                    value: initial,
                    sequence: 0,
                    digest,
                    bytes,
                },
                clock_bytes: match revalidation {
                    HistoryRevalidation::FullRecords => None,
                    HistoryRevalidation::ClockBytes => Some([MAGIC.as_slice(), &frame].concat()),
                },
                poisoned: false,
            }),
        })
    }

    /// Reopen the exact existing frontier. Absence is an error, never genesis.
    /// No acknowledged tail is truncated, repaired, or replaced on this path.
    pub fn open(directory: File, owner_id: String) -> Result<Self, E> {
        Self::open_revalidated(directory, owner_id, HistoryRevalidation::FullRecords)
    }

    fn open_revalidated(
        directory: File,
        owner_id: String,
        revalidation: HistoryRevalidation,
    ) -> Result<Self, E> {
        validate_owner(&owner_id)?;
        check_directory(&directory)?;
        let mut file: File = rustix::fs::openat(
            &directory,
            NAME,
            OFlags::RDWR | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
            Mode::empty(),
        )
        .map_err(|_| E::Unavailable)?
        .into();
        file.try_lock().map_err(|_| E::Conflict)?;
        let metadata = file.metadata().map_err(|_| E::Unavailable)?;
        let identity = (metadata.dev(), metadata.ino());
        let bytes = usize::try_from(metadata.len()).map_err(|_| E::Invalid)?;
        check_file(&directory, &file, identity, bytes)?;
        let history = read_history(&mut file)?;
        let snapshot = read_snapshot(&history, &owner_id)?;
        check_file(&directory, &file, identity, snapshot.bytes)?;
        // A complete tail may have been written before a failed or missing
        // prior sync acknowledgement. Establish durability before any load or
        // no-op CAS can acknowledge this recovered external frontier.
        file.sync_all().map_err(|_| E::Unavailable)?;
        directory.sync_all().map_err(|_| E::Unavailable)?;
        check_file(&directory, &file, identity, snapshot.bytes)?;
        Ok(Self {
            owner_id,
            inner: Mutex::new(Store {
                directory,
                file,
                identity,
                snapshot,
                clock_bytes: match revalidation {
                    HistoryRevalidation::FullRecords => None,
                    HistoryRevalidation::ClockBytes => Some(history),
                },
                poisoned: false,
            }),
        })
    }
}

impl<F: Serialize + DeserializeOwned + Clone + Eq + Send> AuthorityFrontierStore<F>
    for FileAuthorityFrontierStoreV1<F>
{
    fn load(&self, owner_id: &str) -> Result<F, E> {
        if owner_id != self.owner_id {
            return Err(E::Invalid);
        }
        let mut store = self.inner.lock().map_err(|_| E::Unavailable)?;
        store.check(&self.owner_id)?;
        Ok(store.snapshot.value.clone())
    }

    fn compare_and_set(&self, owner_id: &str, expected: &F, next: &F) -> Result<(), E> {
        if owner_id != self.owner_id {
            return Err(E::Invalid);
        }
        let mut store = self.inner.lock().map_err(|_| E::Unavailable)?;
        store.check(&self.owner_id)?;
        if &store.snapshot.value != expected {
            return Err(E::Conflict);
        }
        if next == expected {
            return Ok(());
        }
        let sequence = store.snapshot.sequence.checked_add(1).ok_or(E::Invalid)?;
        let record = Record {
            schema_version: 1,
            owner_id: self.owner_id.clone(),
            sequence,
            previous: store.snapshot.digest,
            value: next,
        };
        let (frame, digest) = encode_frame(&record)?;
        let bytes = store
            .snapshot
            .bytes
            .checked_add(frame.len())
            .ok_or(E::Invalid)?;
        if bytes > MAX_FILE {
            return Err(E::Unavailable);
        }
        // The caller's local authority must not commit until this CAS returns.
        // Any ambiguous write/sync leaves this original instance unavailable.
        store.poisoned = true;
        if let Some(history) = &mut store.clock_bytes {
            // Reserve before any write; acknowledged bytes advance only below.
            history
                .try_reserve_exact(frame.len())
                .map_err(|_| E::Unavailable)?;
        }
        store
            .file
            .seek(SeekFrom::End(0))
            .map_err(|_| E::Unavailable)?;
        store.file.write_all(&frame).map_err(|_| E::Unavailable)?;
        store.file.sync_all().map_err(|_| E::Unavailable)?;
        store.directory.sync_all().map_err(|_| E::Unavailable)?;
        check_file(&store.directory, &store.file, store.identity, bytes)?;
        if let Some(history) = &mut store.clock_bytes {
            history.extend_from_slice(&frame);
        }
        store.snapshot = Snapshot {
            value: next.clone(),
            sequence,
            digest,
            bytes,
        };
        store.poisoned = false;
        Ok(())
    }
}

impl<F: DeserializeOwned + Eq> Store<F> {
    fn check(&mut self, owner_id: &str) -> Result<(), E> {
        if self.poisoned {
            return Err(E::Unavailable);
        }
        self.poisoned = true;
        check_file(
            &self.directory,
            &self.file,
            self.identity,
            self.snapshot.bytes,
        )?;
        // Detect in-place damage as well as replacement/truncation. Cost is
        // bounded by MAX_FILE and is outside any numerical training budget.
        let history = read_history(&mut self.file)?;
        if let Some(verified) = &self.clock_bytes {
            if &history != verified {
                // Preserve parser error priority using this very same read.
                read_snapshot::<F>(&history, owner_id)?;
                return Err(E::Unavailable);
            }
        } else if read_snapshot(&history, owner_id)? != self.snapshot {
            return Err(E::Unavailable);
        }
        check_file(
            &self.directory,
            &self.file,
            self.identity,
            self.snapshot.bytes,
        )?;
        self.poisoned = false;
        Ok(())
    }
}

fn validate_owner(owner_id: &str) -> Result<(), E> {
    if owner_id.is_empty()
        || owner_id.len() > 256
        || !owner_id.bytes().all(|byte| (33..=126).contains(&byte))
    {
        return Err(E::Invalid);
    }
    Ok(())
}

fn check_directory(directory: &File) -> Result<(), E> {
    let metadata = directory.metadata().map_err(|_| E::Unavailable)?;
    if !metadata.is_dir()
        || metadata.nlink() == 0
        || metadata.mode() & 0o077 != 0
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(E::Invalid);
    }
    Ok(())
}

fn check_file(
    directory: &File,
    file: &File,
    identity: (u64, u64),
    expected_bytes: usize,
) -> Result<(), E> {
    check_directory(directory)?;
    let metadata = file.metadata().map_err(|_| E::Unavailable)?;
    let named = rustix::fs::statat(directory, NAME, AtFlags::SYMLINK_NOFOLLOW)
        .map_err(|_| E::Unavailable)?;
    if !metadata.is_file()
        || metadata.uid() != rustix::process::geteuid().as_raw()
        || metadata.mode() & 0o7777 != 0o600
        || metadata.nlink() != 1
        || (metadata.dev(), metadata.ino()) != identity
        || (named.st_dev as u64, named.st_ino as u64) != identity
        || metadata.len() != expected_bytes as u64
        || expected_bytes > MAX_FILE
    {
        return Err(E::Unavailable);
    }
    Ok(())
}

struct BoundedBytes(Vec<u8>);
impl Write for BoundedBytes {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > MAX_FRAME - self.0.len() {
            return Err(std::io::Error::other("authority frontier frame capacity"));
        }
        self.0.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

fn encode_frame<F: Serialize>(record: &Record<F>) -> Result<(Vec<u8>, [u8; 32]), E> {
    let mut payload = BoundedBytes(Vec::new());
    serde_json::to_writer(&mut payload, record).map_err(|_| E::Invalid)?;
    let mut hash = Sha256::new();
    hash.update(DOMAIN);
    hash.update(&payload.0);
    let digest: [u8; 32] = hash.finalize().into();
    let mut frame = Vec::with_capacity(4 + payload.0.len() + 32);
    frame.extend_from_slice(
        &u32::try_from(payload.0.len())
            .map_err(|_| E::Invalid)?
            .to_be_bytes(),
    );
    frame.extend_from_slice(&payload.0);
    frame.extend_from_slice(&digest);
    Ok((frame, digest))
}

fn read_history(file: &mut File) -> Result<Vec<u8>, E> {
    file.seek(SeekFrom::Start(0)).map_err(|_| E::Unavailable)?;
    let mut bytes = Vec::new();
    file.take((MAX_FILE + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|_| E::Unavailable)?;
    if bytes.len() > MAX_FILE || !bytes.starts_with(MAGIC) {
        return Err(E::Invalid);
    }
    Ok(bytes)
}

fn read_snapshot<F: DeserializeOwned>(bytes: &[u8], owner_id: &str) -> Result<Snapshot<F>, E> {
    let mut offset = MAGIC.len();
    let mut expected_sequence = 0;
    let mut previous = [0; 32];
    let mut last = None;
    while offset < bytes.len() {
        let prefix: [u8; 4] = bytes
            .get(offset..offset + 4)
            .ok_or(E::Invalid)?
            .try_into()
            .map_err(|_| E::Invalid)?;
        let size = usize::try_from(u32::from_be_bytes(prefix)).map_err(|_| E::Invalid)?;
        if size == 0 || size > MAX_FRAME {
            return Err(E::Invalid);
        }
        offset += 4;
        let payload = bytes.get(offset..offset + size).ok_or(E::Invalid)?;
        offset += size;
        let digest: [u8; 32] = bytes
            .get(offset..offset + 32)
            .ok_or(E::Invalid)?
            .try_into()
            .map_err(|_| E::Invalid)?;
        offset += 32;
        let mut hash = Sha256::new();
        hash.update(DOMAIN);
        hash.update(payload);
        if <[u8; 32]>::from(hash.finalize()) != digest {
            return Err(E::Invalid);
        }
        let record: Record<F> = serde_json::from_slice(payload).map_err(|_| E::Invalid)?;
        if record.schema_version != 1
            || record.owner_id != owner_id
            || record.sequence != expected_sequence
            || record.previous != previous
        {
            return Err(E::Invalid);
        }
        last = Some(Snapshot {
            value: record.value,
            sequence: record.sequence,
            digest,
            bytes: offset,
        });
        previous = digest;
        expected_sequence = expected_sequence.checked_add(1).ok_or(E::Invalid)?;
    }
    last.ok_or(E::Invalid)
}

#[cfg(test)]
#[path = "authority_frontier_file_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "authority_frontier_clock_bytes_tests.rs"]
mod clock_bytes_tests;
