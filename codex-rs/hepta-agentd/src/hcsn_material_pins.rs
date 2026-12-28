//! Unix, create-only persistence of independently selected public material pins.
//! This file is neither CURRENT nor an authority frontier or activation record.

use std::fs;
use std::fs::File;
use std::fs::Metadata;
use std::fs::TryLockError;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use rustix::fs::AtFlags;
use rustix::fs::Mode;
use rustix::fs::OFlags;

use crate::HcsnCellInputErrorV1;
use crate::HcsnCellMaterialBindingV1;

#[path = "hcsn_material_pins_codec.rs"]
mod codec;

const NAME: &str = "hcsn-cell-material-pins.v1.json";
const MAX_RECORD_BYTES: usize = 4096;

/// The trusted host supplies the actual, existing namespaces. They must be
/// separate from pins_root; these paths cannot be supplied by Cell.
/// Canonical paths and root identities cannot prove independent administrative,
/// mount, physical-storage or backup custody.
pub struct HcsnMaterialPinNamespacesV1<'a> {
    pub pins_root: &'a Path,
    pub cell_owner_root: &'a Path,
    pub restored_payload_root: &'a Path,
    pub artifact_owner_root: &'a Path,
}

#[derive(Debug, thiserror::Error)]
pub enum HcsnMaterialPinsErrorV1 {
    #[error("HCSN material pins: {0}")]
    Invalid(&'static str),
    #[error("HCSN material binding: {0}")]
    Binding(#[from] HcsnCellInputErrorV1),
    #[error("HCSN material pin file: {0}")]
    Io(#[from] io::Error),
    #[error("HCSN material pin encoding: {0}")]
    Encoding(#[from] serde_json::Error),
    #[error("material pin persistence is indeterminate; preserve original file: {0}")]
    PersistenceIndeterminate(#[source] Box<HcsnMaterialPinsErrorV1>),
}

/// One canonical immutable data record, prepared or read from its original file.
/// Retain digest() independently before persistence. This object grants no use;
/// the caller still supplies the real manifest, CURRENT floor and Replay owner.
pub struct HcsnCellMaterialPinRecordV1 {
    binding: HcsnCellMaterialBindingV1,
    bytes: Vec<u8>,
    digest: Digest32,
}

impl HcsnCellMaterialPinRecordV1 {
    pub fn prepare(binding: HcsnCellMaterialBindingV1) -> Result<Self, HcsnMaterialPinsErrorV1> {
        let bytes = codec::encode(&binding)?;
        let digest = Digest32::of_bytes(&bytes);
        Ok(Self {
            binding,
            bytes,
            digest,
        })
    }

    pub fn binding(&self) -> &HcsnCellMaterialBindingV1 {
        &self.binding
    }

    pub fn digest(&self) -> Digest32 {
        self.digest
    }

    /// Persist once in an existing private, independently controlled directory.
    /// Success follows file and parent sync plus same-file readback. Any failure
    /// after create is indeterminate; no partial file is removed or overwritten.
    pub fn persist_new(
        &self,
        namespaces: HcsnMaterialPinNamespacesV1<'_>,
    ) -> Result<(), HcsnMaterialPinsErrorV1> {
        let root = PrivateRoot::open(namespaces.pins_root)?;
        for source in [
            namespaces.cell_owner_root,
            namespaces.restored_payload_root,
            namespaces.artifact_owner_root,
        ] {
            let source = canonical_directory(source)?;
            let identity = fs::metadata(&source)?;
            if root.path.starts_with(&source)
                || source.starts_with(&root.path)
                || (identity.dev(), identity.ino()) == root.identity
            {
                return Err(HcsnMaterialPinsErrorV1::Invalid(
                    "pin namespace overlaps material or owner",
                ));
            }
        }
        root.check()?;
        let mut file: File = rustix::fs::openat(
            &root.file,
            NAME,
            OFlags::RDWR
                | OFlags::CREATE
                | OFlags::EXCL
                | OFlags::NOFOLLOW
                | OFlags::NONBLOCK
                | OFlags::CLOEXEC,
            Mode::RUSR | Mode::WUSR,
        )
        .map_err(io::Error::from)?
        .into();
        let persisted = (|| {
            lock(&file, RecordLock::Exclusive)?;
            let initial = file.metadata()?;
            if initial.len() != 0 {
                return Err(HcsnMaterialPinsErrorV1::Invalid(
                    "new material pin file must be empty",
                ));
            }
            check_file(&root.file, &file, &initial)?;
            file.write_all(&self.bytes)?;
            file.sync_all()?;
            root.file.sync_all()?;
            let metadata = file.metadata()?;
            if read_bytes(&mut file, &metadata, self.digest)? != self.bytes {
                return Err(HcsnMaterialPinsErrorV1::Invalid(
                    "persisted material pin bytes",
                ));
            }
            check_file(&root.file, &file, &metadata)?;
            root.check()
        })();
        persisted
            .map_err(|error| HcsnMaterialPinsErrorV1::PersistenceIndeterminate(Box::new(error)))
    }

    /// Read only an existing exact record using an independently retained digest.
    /// Complete bytes are re-synced to acknowledge a prior uncertain sync; there
    /// is no initialization, truncation, replacement or recovery from Cell data.
    /// The source namespaces need not survive in order to read these retained pins.
    pub fn read_existing(
        pins_root: &Path,
        expected: Digest32,
    ) -> Result<Self, HcsnMaterialPinsErrorV1> {
        if expected.is_zero() {
            return Err(HcsnMaterialPinsErrorV1::Invalid(
                "independent record digest required",
            ));
        }
        let root = PrivateRoot::open(pins_root)?;
        let mut file: File = rustix::fs::openat(
            &root.file,
            NAME,
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(io::Error::from)?
        .into();
        lock(&file, RecordLock::Shared)?;
        let metadata = file.metadata()?;
        check_file(&root.file, &file, &metadata)?;
        let bytes = read_bytes(&mut file, &metadata, expected)?;
        let binding = codec::decode(&bytes)?;
        file.sync_all()?;
        root.file.sync_all()?;
        check_file(&root.file, &file, &metadata)?;
        root.check()?;
        Ok(Self {
            binding,
            bytes,
            digest: expected,
        })
    }
}

fn read_bytes(
    file: &mut File,
    metadata: &Metadata,
    expected: Digest32,
) -> Result<Vec<u8>, HcsnMaterialPinsErrorV1> {
    // The metadata bound precedes allocation, reading and JSON decoding.
    if !(1..=MAX_RECORD_BYTES as u64).contains(&metadata.len()) {
        return Err(HcsnMaterialPinsErrorV1::Invalid("material pin record size"));
    }
    file.rewind()?;
    let mut bytes = vec![0; metadata.len() as usize];
    file.read_exact(&mut bytes)?;
    let mut excess = [0];
    if file.read(&mut excess)? != 0 || Digest32::of_bytes(&bytes) != expected {
        return Err(HcsnMaterialPinsErrorV1::Invalid(
            "exact material pin record digest",
        ));
    }
    Ok(bytes)
}

enum RecordLock {
    Shared,
    Exclusive,
}

fn lock(file: &File, kind: RecordLock) -> Result<(), HcsnMaterialPinsErrorV1> {
    let result = match kind {
        RecordLock::Shared => file.try_lock_shared(),
        RecordLock::Exclusive => file.try_lock(),
    };
    result.map_err(|error| match error {
        TryLockError::WouldBlock => io::Error::new(io::ErrorKind::WouldBlock, "material pins busy"),
        TryLockError::Error(error) => error,
    })?;
    Ok(())
}

struct PrivateRoot {
    path: PathBuf,
    file: File,
    identity: (u64, u64),
}

impl PrivateRoot {
    fn open(path: &Path) -> Result<Self, HcsnMaterialPinsErrorV1> {
        let path = canonical_directory(path)?;
        let file: File = rustix::fs::open(
            &path,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(io::Error::from)?
        .into();
        let metadata = file.metadata()?;
        let root = Self {
            path,
            file,
            identity: (metadata.dev(), metadata.ino()),
        };
        root.check()?;
        Ok(root)
    }

    fn check(&self) -> Result<(), HcsnMaterialPinsErrorV1> {
        canonical_directory(&self.path)?;
        for metadata in [self.file.metadata()?, fs::symlink_metadata(&self.path)?] {
            if !metadata.is_dir()
                || metadata.mode() & 0o7777 != 0o700
                || metadata.uid() != rustix::process::geteuid().as_raw()
                || (metadata.dev(), metadata.ino()) != self.identity
            {
                return Err(HcsnMaterialPinsErrorV1::Invalid(
                    "private pin root identity",
                ));
            }
        }
        Ok(())
    }
}

fn canonical_directory(path: &Path) -> Result<PathBuf, HcsnMaterialPinsErrorV1> {
    if !path.is_absolute() || !fs::symlink_metadata(path)?.is_dir() || path.canonicalize()? != path
    {
        return Err(HcsnMaterialPinsErrorV1::Invalid(
            "canonical existing directory required",
        ));
    }
    Ok(path.to_path_buf())
}

fn check_file(
    root: &File,
    file: &File,
    expected: &Metadata,
) -> Result<(), HcsnMaterialPinsErrorV1> {
    let actual = file.metadata()?;
    let named =
        rustix::fs::statat(root, NAME, AtFlags::SYMLINK_NOFOLLOW).map_err(io::Error::from)?;
    if !actual.is_file()
        || actual.mode() & 0o7777 != 0o600
        || actual.nlink() != 1
        || actual.uid() != rustix::process::geteuid().as_raw()
        || (
            actual.dev(),
            actual.ino(),
            actual.len(),
            actual.mtime(),
            actual.mtime_nsec(),
            actual.ctime(),
            actual.ctime_nsec(),
        ) != (
            expected.dev(),
            expected.ino(),
            expected.len(),
            expected.mtime(),
            expected.mtime_nsec(),
            expected.ctime(),
            expected.ctime_nsec(),
        )
        || named.st_dev as u64 != actual.dev()
        || named.st_ino as u64 != actual.ino()
        || named.st_mode as u32 != actual.mode()
        || named.st_nlink as u64 != actual.nlink()
    {
        return Err(HcsnMaterialPinsErrorV1::Invalid(
            "original material pin file identity",
        ));
    }
    Ok(())
}

#[cfg(test)]
#[path = "hcsn_material_pins_tests.rs"]
mod tests;
