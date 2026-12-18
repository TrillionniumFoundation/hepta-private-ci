//! Retained private output custody with write-through publication.
//!
//! A failed check after publication can leave the new destination visible.
//! Cleanup is limited to failures before entering a publication attempt.

use std::ffi::OsStr;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::windows::ffi::OsStrExt;
use std::path::Path;

use codex_utils_path::PrivateStateSnapshot;
use codex_utils_path::create_private_publication_staging;
use codex_utils_path::discard_private_recovery_copy;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::private_state_snapshot;
use codex_utils_path::require_non_impersonating_thread;

use super::FILE_ATTRIBUTE_DIRECTORY;
use super::FILE_ATTRIBUTE_REPARSE_POINT;
use super::FileSnapshot;
use super::invalid;
use super::publish;
use super::verify_path;
use super::verify_unchanged;
use crate::AcceptanceError;
use crate::ceremony::random_hex;
use crate::durable::publication::PublicationAttempt;
use crate::durable::secure_read;

#[derive(Debug)]
struct DirectoryIdentity {
    custody: PrivateStateSnapshot,
}

impl DirectoryIdentity {
    fn capture(file: &File) -> Result<Self, AcceptanceError> {
        require_non_impersonating_thread()?;
        let custody = private_state_snapshot(file)?;
        if !custody.is_directory() {
            return Err(invalid("sidecar parent must be a private directory"));
        }
        let information = winapi_util::file::information(file)?;
        let attributes = information.file_attributes();
        if attributes & FILE_ATTRIBUTE_DIRECTORY == 0
            || attributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
        {
            return Err(invalid("sidecar parent must be an unredirected directory"));
        }
        Ok(Self { custody })
    }
}

pub(in crate::durable) struct OutputParent {
    file: File,
    identity: DirectoryIdentity,
}

impl OutputParent {
    pub(in crate::durable) fn open(path: &Path) -> Result<Self, AcceptanceError> {
        require_non_impersonating_thread()?;
        let file = open_existing_private_state_directory(path)?;
        let identity = DirectoryIdentity::capture(&file)?;
        Ok(Self { file, identity })
    }

    pub(in crate::durable) fn verify(&self, path: &Path) -> Result<(), AcceptanceError> {
        let retained = DirectoryIdentity::capture(&self.file)?;
        let current = open_existing_private_state_directory(path)?;
        let current = DirectoryIdentity::capture(&current)?;
        // Creating and publishing a child legitimately changes parent metadata.
        // Compare identity and separately revalidate current private ownership.
        if !retained.custody.same_file_identity(&self.identity.custody)
            || !current.custody.same_file_identity(&self.identity.custody)
        {
            return Err(invalid("sidecar parent changed during durable write"));
        }
        require_non_impersonating_thread()?;
        Ok(())
    }
}

pub(in crate::durable) fn verify_directory(path: &Path) -> Result<(), AcceptanceError> {
    require_non_impersonating_thread()?;
    let directory = open_existing_private_state_directory(path)?;
    DirectoryIdentity::capture(&directory)?;
    require_non_impersonating_thread()?;
    Ok(())
}

pub(in crate::durable) fn write_private_new(
    path: &Path,
    bytes: &[u8],
) -> Result<(), AcceptanceError> {
    let parent = path
        .parent()
        .ok_or_else(|| invalid("sidecar artifact has no parent"))?;
    checked_name(path)?;
    let staging = parent.join(format!(".operator-write-{}.tmp", random_hex::<16>()?));
    write_published(path, &staging, bytes, /*replace*/ false)
}

pub(in crate::durable) fn write_private_atomic_replace(
    path: &Path,
    staging: &Path,
    bytes: &[u8],
) -> Result<(), AcceptanceError> {
    write_published(path, staging, bytes, /*replace*/ true)
}

fn checked_name(path: &Path) -> Result<&OsStr, AcceptanceError> {
    let name = path
        .file_name()
        .ok_or_else(|| invalid("sidecar artifact has no name"))?;
    if name
        .encode_wide()
        .any(|unit| matches!(unit, 0 | 47 | 58 | 92))
    {
        return Err(invalid("sidecar name contains a separator or stream name"));
    }
    Ok(name)
}

fn write_published(
    path: &Path,
    staging: &Path,
    bytes: &[u8],
    replace: bool,
) -> Result<(), AcceptanceError> {
    let parent = path
        .parent()
        .ok_or_else(|| invalid("sidecar artifact has no parent"))?;
    if staging.parent() != Some(parent) || staging == path {
        return Err(invalid(
            "atomic sidecar temporary path must be a distinct sibling",
        ));
    }
    checked_name(path)?;
    let staging_name = checked_name(staging)?;
    let custody = OutputParent::open(parent)?;
    custody.verify(parent)?;
    if replace {
        match std::fs::symlink_metadata(path) {
            Ok(_) => verify_path(path, "replaced sidecar artifact")?,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
    }
    // A protected DACL is supplied at FILE_CREATE, relative to the retained
    // parent. DELETE access supports exact-handle cleanup; delete sharing allows
    // the existing write-through rename while this same file stays retained.
    let mut file = create_private_publication_staging(&custody.file, staging_name)?;
    let mut publication = PublicationAttempt::default();
    let result = (|| {
        FileSnapshot::capture(&file, "new sidecar staging artifact")?;
        file.write_all(bytes)?;
        file.sync_all()?;
        let before_publication = FileSnapshot::capture(&file, "sidecar staging artifact")?;
        verify_bytes(&mut file, bytes)?;
        verify_unchanged(
            &file,
            staging,
            &before_publication,
            "sidecar staging artifact",
        )?;
        #[cfg(test)]
        tests::before_publication(parent);
        custody.verify(parent)?;
        // Windows commits the already flushed file's name through the actual
        // MoveFileExW write-through path; no ordinary directory flush is claimed.
        publication.run(|| publish(staging, path, replace))?;
        custody.verify(parent)?;
        // Rename can legitimately change metadata. Capture a new snapshot on
        // the same retained object and compare it to the published pathname.
        let after_publication = FileSnapshot::capture(&file, "published sidecar artifact")?;
        verify_bytes(&mut file, bytes)?;
        verify_unchanged(
            &file,
            path,
            &after_publication,
            "published sidecar artifact",
        )?;
        if secure_read(path, bytes.len())? != bytes {
            return Err(invalid(
                "sidecar artifact differs after durable publication",
            ));
        }
        custody.verify(parent)?;
        require_non_impersonating_thread()?;
        Ok(())
    })();
    publication.finish(result, || {
        // This is reachable only before a publication attempt. The native call
        // may have changed the namespace even when it returns an error.
        discard_private_recovery_copy(&file)?;
        Ok(())
    })
}

fn verify_bytes(file: &mut File, expected: &[u8]) -> Result<(), AcceptanceError> {
    file.seek(SeekFrom::Start(0))?;
    let mut persisted = Vec::with_capacity(expected.len());
    (&mut *file)
        .take(expected.len().saturating_add(1) as u64)
        .read_to_end(&mut persisted)?;
    if persisted != expected {
        return Err(invalid("sidecar staging bytes differ after file flush"));
    }
    Ok(())
}

#[cfg(test)]
#[path = "durable_windows_output_tests.rs"]
mod tests;
