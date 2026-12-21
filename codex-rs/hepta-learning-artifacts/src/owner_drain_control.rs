//! Durable admission stop under the existing artifact owner writer fence.

#[cfg(unix)]
use std::fs;
#[cfg(unix)]
use std::fs::File;
use std::io::ErrorKind;
#[cfg(unix)]
use std::os::unix::fs::MetadataExt;
use std::path::Path;

use codex_hepta_types::Digest32;

use super::ArtifactOwnerHostError;
use super::LearningArtifactOwnerHost;
#[cfg(unix)]
use super::file_boundary::read_locked_small_record;
#[cfg(unix)]
use super::open_owner_file_read_only;
#[cfg(unix)]
use super::pending_retirement::write_retirement_atomically_or_exact;
use super::read_small_record;
#[cfg(unix)]
use super::sync_owner_directory;
#[cfg(unix)]
use super::sync_recovered_owner_file;
#[cfg(unix)]
use super::verify_owner_file;
use crate::storage::resolve_beneath_trusted_root;

const DRAIN_RECORD: &str = "writer/DRAIN.v1";
const MAX_DRAIN_RECORD_BYTES: usize = 4096;

impl LearningArtifactOwnerHost {
    fn durable_drain_record(&self, storage_binding: Digest32) -> String {
        let registry = &self.verifier.trust.registry_id;
        let scope = self.verifier.trust.withdrawal_scope_digest;
        format!("HEPTA-ARTIFACT-DRAIN-V1\n{registry}\n{scope}\n{storage_binding}\n")
    }

    pub(crate) fn has_durable_drain(
        &self,
        storage_binding: Digest32,
    ) -> Result<bool, ArtifactOwnerHostError> {
        let path = resolve_beneath_trusted_root(&self.root, Path::new(DRAIN_RECORD))?;
        let expected = self.durable_drain_record(storage_binding);
        #[cfg(unix)]
        self.recover_drain_staging(&path, expected.as_bytes())?;
        match read_small_record(&path, MAX_DRAIN_RECORD_BYTES) {
            Ok(record) if record == expected.as_bytes() => Ok(true),
            Ok(_) => Err(ArtifactOwnerHostError::IdentityConflict),
            Err(ArtifactOwnerHostError::Io(ErrorKind::NotFound)) => Ok(false),
            Err(error) => Err(error),
        }
    }

    pub(crate) fn persist_durable_drain(
        &self,
        storage_binding: Digest32,
    ) -> Result<(), ArtifactOwnerHostError> {
        #[cfg(not(unix))]
        {
            let _ = storage_binding;
            Err(ArtifactOwnerHostError::Io(ErrorKind::Unsupported))
        }
        #[cfg(unix)]
        {
            let path = resolve_beneath_trusted_root(&self.root, Path::new(DRAIN_RECORD))?;
            let record = self.durable_drain_record(storage_binding);
            if record.len() > MAX_DRAIN_RECORD_BYTES {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            self.recover_drain_staging(&path, record.as_bytes())?;
            write_retirement_atomically_or_exact(&path, record.as_bytes())?;
            sync_owner_directory(&self.root)
        }
    }

    /// Recover only the reserved staging record while this host retains its
    /// original lifetime writer fence. Staging bytes never establish a drain.
    #[cfg(unix)]
    fn recover_drain_staging(
        &self,
        path: &Path,
        expected: &[u8],
    ) -> Result<(), ArtifactOwnerHostError> {
        let staging = path.with_extension("retiring");
        match fs::symlink_metadata(&staging) {
            Err(error) if error.kind() == ErrorKind::NotFound => return Ok(()),
            Err(error) => return Err(error.into()),
            Ok(_) => {}
        }
        verify_owner_file(
            &self.writer_fence.file,
            &self.root.join("writer/owner.lock"),
        )?;
        let owner_uid = self.writer_fence.file.metadata()?.uid();
        let parent = path.parent().ok_or(ArtifactOwnerHostError::PathBoundary)?;
        let directory = fs::symlink_metadata(parent)?;
        if !directory.is_dir() || directory.uid() != owner_uid || directory.mode() & 0o022 != 0 {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        let (staging_file, staging_metadata, staged) =
            open_drain_recovery_record(&staging, owner_uid)?;
        if !expected.starts_with(staged.as_slice()) {
            return Err(ArtifactOwnerHostError::IdentityConflict);
        }
        let installed = match open_drain_recovery_record(path, owner_uid) {
            Ok(record) => Some(record),
            Err(ArtifactOwnerHostError::Io(ErrorKind::NotFound)) => None,
            Err(error) => return Err(error),
        };
        match &installed {
            Some((file, metadata, bytes)) => {
                if bytes.as_slice() != expected {
                    return Err(ArtifactOwnerHostError::IdentityConflict);
                }
                let same_inode = staging_metadata.dev() == metadata.dev()
                    && staging_metadata.ino() == metadata.ino();
                let complete_installation = same_inode
                    && staging_metadata.nlink() == 2
                    && metadata.nlink() == 2
                    && staged.as_slice() == expected;
                let separate_staging =
                    !same_inode && staging_metadata.nlink() == 1 && metadata.nlink() == 1;
                if !complete_installation && !separate_staging {
                    return Err(ArtifactOwnerHostError::PathBoundary);
                }
                sync_recovered_owner_file(file, path)?;
                if !same_drain_recovery_file(metadata, &fs::symlink_metadata(path)?)
                    || !same_drain_recovery_file(metadata, &file.metadata()?)
                {
                    return Err(ArtifactOwnerHostError::PathBoundary);
                }
            }
            None if staging_metadata.nlink() != 1 => {
                return Err(ArtifactOwnerHostError::PathBoundary);
            }
            None => {}
        }
        if !same_drain_recovery_file(&staging_metadata, &fs::symlink_metadata(&staging)?)
            || !same_drain_recovery_file(&staging_metadata, &staging_file.metadata()?)
        {
            return Err(ArtifactOwnerHostError::PathBoundary);
        }
        fs::remove_file(staging)?;
        sync_owner_directory(parent)
    }
}

#[cfg(unix)]
fn open_drain_recovery_record(
    path: &Path,
    owner_uid: u32,
) -> Result<(File, fs::Metadata, Vec<u8>), ArtifactOwnerHostError> {
    let admitted = fs::symlink_metadata(path)?;
    if !admitted.is_file()
        || admitted.uid() != owner_uid
        || admitted.mode() & 0o077 != 0
        || !(1..=2).contains(&admitted.nlink())
        || admitted.len() > MAX_DRAIN_RECORD_BYTES as u64
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let (file, bytes) =
        read_locked_small_record(open_owner_file_read_only(path)?, MAX_DRAIN_RECORD_BYTES)?;
    let held = file.metadata()?;
    let named = fs::symlink_metadata(path)?;
    if held.len() != bytes.len() as u64
        || !same_drain_recovery_file(&admitted, &held)
        || !same_drain_recovery_file(&held, &named)
    {
        return Err(ArtifactOwnerHostError::PathBoundary);
    }
    let _ = file.unlock();
    Ok((file, held, bytes))
}

#[cfg(unix)]
fn same_drain_recovery_file(expected: &fs::Metadata, observed: &fs::Metadata) -> bool {
    expected.is_file()
        && observed.is_file()
        && expected.dev() == observed.dev()
        && expected.ino() == observed.ino()
        && expected.uid() == observed.uid()
        && expected.mode() == observed.mode()
        && expected.nlink() == observed.nlink()
        && expected.len() == observed.len()
}
