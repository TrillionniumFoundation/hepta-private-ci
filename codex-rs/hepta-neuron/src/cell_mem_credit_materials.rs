//! Immutable bounded material sidecar. The companion owner holds its write lock.
//! File and directory synchronization are required; unsupported filesystems fail
//! closed. Version 1 admits only Unix hosts; unsupported platforms reject before
//! this component opens or creates STORE. This is a trusted host directory, not
//! an untrusted path resolver.
use crate::CellExecutionError;
use crate::journal_lock::LockedFile;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;

pub(crate) const MAX_MATERIAL_BYTES: usize = 96 * 1024;
const MAX_FILES: usize = 4096;
const STORE_MAGIC: &[u8; 8] = b"HPTAMB01";

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct BlobRef {
    pub(crate) digest: [u8; 32],
    pub(crate) bytes: u32,
}
impl BlobRef {
    fn for_bytes(bytes: &[u8]) -> Self {
        Self {
            digest: *Digest32::of_bytes(bytes).as_array(),
            bytes: bytes.len() as u32,
        }
    }
    fn name(&self) -> String {
        format!("{}.bin", Digest32::from_array(self.digest))
    }
}

/// The caller supplies an exclusive task-owned directory and an immutable ID.
/// The credit log binds this ID and checks every referenced file's complete bytes.
/// Orphans remain charged; this version performs no deletion or compaction.
/// This durable profile requires Unix directory synchronization. A non-Unix
/// caller receives OwnerUnavailable before any STORE or sidecar is opened.
pub struct CellMemCreditMaterialsV1 {
    root: PathBuf,
    identity: Digest32,
    max_bytes: u64,
    _marker: LockedFile,
}
impl CellMemCreditMaterialsV1 {
    pub fn open(
        root: PathBuf,
        identity: Digest32,
        max_bytes: u64,
    ) -> Result<Self, CellExecutionError> {
        require_supported_platform()?;
        if identity.is_zero() || !(40..=64 * 1024 * 1024).contains(&max_bytes) {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let metadata =
            fs::symlink_metadata(&root).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        if !metadata.is_dir() || metadata.file_type().is_symlink() {
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let mut header = STORE_MAGIC.to_vec();
        header.extend_from_slice(identity.as_array());
        let marker = root.join("STORE");
        if marker
            .try_exists()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            && fs::symlink_metadata(&marker)
                .map_err(|_| CellExecutionError::OwnerUnavailable)?
                .file_type()
                .is_symlink()
        {
            return Err(CellExecutionError::OwnerUnavailable);
        }
        let file = OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(&marker)
            .map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let mut file =
            LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let size = file
            .metadata()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
            .len();
        if size == 0 {
            file.write_all(&header)
                .and_then(|()| file.sync_all())
                .map_err(|_| CellExecutionError::CommitUncertain)?;
            sync_directory(&root)?;
        } else {
            if size != 40 {
                return Err(CellExecutionError::JournalCorrupt);
            }
            let mut actual = [0; 40];
            file.seek(SeekFrom::Start(0))
                .and_then(|_| file.read_exact(&mut actual))
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            if actual.as_slice() != header {
                return Err(CellExecutionError::JournalCorrupt);
            }
        }
        let result = Self {
            root,
            identity,
            max_bytes,
            _marker: file,
        };
        result.measure()?;
        Ok(result)
    }
    pub fn identity(&self) -> Digest32 {
        self.identity
    }
    pub fn retained_bytes(&self) -> Result<u64, CellExecutionError> {
        Ok(self.measure()?.0)
    }
    pub(crate) fn max_bytes(&self) -> u64 {
        self.max_bytes
    }
    pub(crate) fn reserve(&self, bytes: u64, files: usize) -> Result<(), CellExecutionError> {
        let (used, count) = self.measure()?;
        if used.checked_add(bytes).is_none_or(|n| n > self.max_bytes)
            || count.checked_add(files).is_none_or(|n| n > MAX_FILES)
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(())
    }

    pub(crate) fn put(&mut self, bytes: &[u8]) -> Result<BlobRef, CellExecutionError> {
        if bytes.is_empty() || bytes.len() > MAX_MATERIAL_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let reference = BlobRef::for_bytes(bytes);
        let path = self.root.join(reference.name());
        if path
            .try_exists()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
        {
            if self.get(reference)? != bytes {
                return Err(CellExecutionError::JournalCorrupt);
            }
            return Ok(reference);
        }
        self.reserve(bytes.len() as u64, 1)?;
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        file.write_all(bytes)
            .and_then(|()| file.sync_all())
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        sync_directory(&self.root)?;
        Ok(reference)
    }
    /// Durable operation alias closes the result-file -> log-reference crash window.
    pub(crate) fn put_envelope(
        &mut self,
        operation: Digest32,
        bytes: &[u8],
    ) -> Result<BlobRef, CellExecutionError> {
        if bytes.len() > 32 * 1024 {
            return Err(CellExecutionError::CapacityExceeded);
        }
        let reference = self.put(bytes)?;
        if let Some(old) = self.find_envelope(operation)? {
            return if old == reference {
                Ok(old)
            } else {
                Err(CellExecutionError::OperationConflict)
            };
        }
        self.reserve(36, 1)?;
        let mut raw = reference.digest.to_vec();
        raw.extend_from_slice(&reference.bytes.to_be_bytes());
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(self.root.join(format!("e{operation}.ref")))
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        file.write_all(&raw)
            .and_then(|()| file.sync_all())
            .map_err(|_| CellExecutionError::CommitUncertain)?;
        sync_directory(&self.root)?;
        Ok(reference)
    }
    pub(crate) fn find_envelope(
        &self,
        operation: Digest32,
    ) -> Result<Option<BlobRef>, CellExecutionError> {
        let path = self.root.join(format!("e{operation}.ref"));
        if !path
            .try_exists()
            .map_err(|_| CellExecutionError::OwnerUnavailable)?
        {
            return Ok(None);
        }
        let raw = read_exact_bounded(&path, 36)?;
        let digest = raw[..32]
            .try_into()
            .map_err(|_| CellExecutionError::JournalCorrupt)?;
        let bytes = u32::from_be_bytes(
            raw[32..]
                .try_into()
                .map_err(|_| CellExecutionError::JournalCorrupt)?,
        );
        let reference = BlobRef { digest, bytes };
        self.get(reference)?;
        Ok(Some(reference))
    }
    pub(crate) fn get(&self, reference: BlobRef) -> Result<Vec<u8>, CellExecutionError> {
        if reference.bytes == 0 || reference.bytes as usize > MAX_MATERIAL_BYTES {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let bytes =
            read_exact_bounded(&self.root.join(reference.name()), reference.bytes as usize)?;
        if Digest32::of_bytes(&bytes).as_array() != &reference.digest {
            return Err(CellExecutionError::JournalCorrupt);
        }
        Ok(bytes)
    }
    fn measure(&self) -> Result<(u64, usize), CellExecutionError> {
        let mut total = 0_u64;
        let mut count = 0_usize;
        for entry in fs::read_dir(&self.root).map_err(|_| CellExecutionError::OwnerUnavailable)? {
            let entry = entry.map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let metadata = fs::symlink_metadata(entry.path())
                .map_err(|_| CellExecutionError::OwnerUnavailable)?;
            let name = entry.file_name();
            let name = name.to_str().ok_or(CellExecutionError::JournalCorrupt)?;
            let blob_name = name.len() == 68
                && name.ends_with(".bin")
                && name.as_bytes()[..64]
                    .iter()
                    .copied()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b));
            let envelope_name = name.len() == 69
                && name.starts_with('e')
                && name.ends_with(".ref")
                && name.as_bytes()[1..65]
                    .iter()
                    .copied()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b));
            if !metadata.is_file()
                || metadata.file_type().is_symlink()
                || (name != "STORE" && !blob_name && !envelope_name)
                || metadata.len() > MAX_MATERIAL_BYTES as u64
            {
                return Err(CellExecutionError::JournalCorrupt);
            }
            total = total
                .checked_add(metadata.len())
                .ok_or(CellExecutionError::CapacityExceeded)?;
            count = count
                .checked_add(1)
                .ok_or(CellExecutionError::CapacityExceeded)?;
            if total > self.max_bytes || count > MAX_FILES {
                return Err(CellExecutionError::CapacityExceeded);
            }
        }
        Ok((total, count))
    }
}
fn read_exact_bounded(path: &Path, size: usize) -> Result<Vec<u8>, CellExecutionError> {
    let metadata =
        fs::symlink_metadata(path).map_err(|_| CellExecutionError::AcknowledgedHistoryMissing)?;
    if !metadata.is_file() || metadata.file_type().is_symlink() || metadata.len() != size as u64 {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let file = File::open(path).map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if !file
        .metadata()
        .map_err(|_| CellExecutionError::OwnerUnavailable)?
        .is_file()
    {
        return Err(CellExecutionError::JournalCorrupt);
    }
    let mut bytes = Vec::new();
    bytes
        .try_reserve_exact(size)
        .map_err(|_| CellExecutionError::CapacityExceeded)?;
    file.take(size as u64 + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| CellExecutionError::OwnerUnavailable)?;
    if bytes.len() != size {
        return Err(CellExecutionError::JournalCorrupt);
    }
    Ok(bytes)
}
fn sync_directory(path: &Path) -> Result<(), CellExecutionError> {
    File::open(path)
        .and_then(|directory| directory.sync_all())
        .map_err(|_| CellExecutionError::CommitUncertain)
}

/// Platform admission precedes every component-owned durable write. A successful
/// Unix admission still requires each actual file and directory sync to succeed.
pub(crate) fn require_supported_platform() -> Result<(), CellExecutionError> {
    if !cfg!(unix) {
        return Err(CellExecutionError::OwnerUnavailable);
    }
    Ok(())
}

#[cfg(all(test, not(unix)))]
mod unsupported_platform_tests {
    use super::*;
    use crate::cell_test_support::checked;

    struct TestDirectory(std::path::PathBuf);
    impl TestDirectory {
        fn new() -> Self {
            static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
            let sequence = NEXT.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
            let path = std::env::temp_dir().join(format!(
                "hepta-credit-materials-unsupported-{}-{sequence}",
                std::process::id()
            ));
            checked(std::fs::create_dir(&path));
            Self(path)
        }
        fn path(&self) -> &std::path::Path {
            &self.0
        }
    }
    impl Drop for TestDirectory {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.0);
        }
    }

    #[test]
    fn credit_materials_reject_unsupported_platform_before_store_or_log_creation() {
        let root = TestDirectory::new();
        let result = CellMemCreditMaterialsV1::open(
            root.path().to_path_buf(),
            Digest32::of_bytes(b"unsupported-platform-test"),
            4096,
        );
        assert!(matches!(result, Err(CellExecutionError::OwnerUnavailable)));
        let retained = checked(std::fs::read_dir(root.path())).collect::<std::io::Result<Vec<_>>>();
        assert!(
            checked(retained).is_empty(),
            "no STORE, sidecar or companion log was created"
        );
    }
}
