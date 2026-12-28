//! Explicit private export of an observed turn; a file is not a live capability.

use std::fs::File;
use std::io::Write;
use std::path::Component;
use std::path::Path;
use std::path::PathBuf;

use serde::Serialize;
use tempfile::NamedTempFile;

use super::NativeObservedTurnV1;
use super::Result;
use super::wire;

/// Preflight one new file in an existing private, canonical owner directory.
/// Nothing is captured implicitly and no Memory, Replay or training grant is made.
/// The owner must keep this directory stable. The identity recheck is not full
/// directory-descriptor isolation from malicious processes with the same UID.
pub struct NativeTurnRecordDestinationV1 {
    path: PathBuf,
    parent: PathBuf,
    directory: File,
    pending: NamedTempFile,
}

/// Metadata only. The record contains sensitive input/output and stays private.
#[derive(Debug, Serialize)]
pub struct NativeTurnRecordReceiptV1 {
    pub profile: &'static str,
    pub path: PathBuf,
    pub bytes: usize,
    pub record_sha256: String,
    pub observation_digest: String,
}

impl NativeTurnRecordDestinationV1 {
    pub fn prepare(path: PathBuf) -> Result<Self> {
        if !path.is_absolute()
            || path.file_name().is_none()
            || path
                .components()
                .any(|part| matches!(part, Component::ParentDir | Component::CurDir))
        {
            return Err("capture record requires an absolute normalized file path".into());
        }
        let parent = path.parent().ok_or("capture record parent")?.to_path_buf();
        let directory = private_directory(&parent)?;
        match std::fs::symlink_metadata(&path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
            Ok(_) => return Err("capture record destination already exists".into()),
        }
        let pending = NamedTempFile::new_in(&parent)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            pending
                .as_file()
                .set_permissions(std::fs::Permissions::from_mode(0o600))?;
        }
        Ok(Self {
            path,
            parent,
            directory,
            pending,
        })
    }

    /// Publish only from a live owner-produced observation. Serialization keeps
    /// the original 64 KiB and context-source rejection rules. No import exists.
    pub fn publish(mut self, observed: &NativeObservedTurnV1) -> Result<NativeTurnRecordReceiptV1> {
        let content = wire::document(observed)?;
        require_same_directory(&self.directory, &private_directory(&self.parent)?)?;
        self.pending.write_all(content.as_bytes())?;
        self.pending.as_file().sync_all()?;
        // The final operation also refuses a destination created after preflight,
        // including a symlink. It never opens or overwrites that destination.
        self.pending.persist_noclobber(&self.path)?;
        // A failure here leaves the published file in place and returns no
        // success receipt. Never delete it or rerun inference to hide that state.
        self.directory.sync_all()?;
        Ok(NativeTurnRecordReceiptV1 {
            profile: "hepta.native.observed-turn-export.v1",
            path: self.path,
            bytes: content.len(),
            record_sha256: codex_hepta_types::Digest32::of_bytes(content.as_bytes()).to_string(),
            observation_digest: observed.digest().to_string(),
        })
    }
}

#[cfg(unix)]
fn private_directory(path: &Path) -> Result<File> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;

    if path.canonicalize()? != path {
        return Err("capture record parent must be canonical without symlinks".into());
    }
    let directory = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_DIRECTORY | libc::O_NOFOLLOW | libc::O_CLOEXEC)
        .open(path)?;
    let metadata = directory.metadata()?;
    if !metadata.is_dir()
        || metadata.uid() != rustix::process::geteuid().as_raw()
        || metadata.mode() & 0o7777 != 0o700
    {
        return Err("capture record parent must be an owner-held mode 0700 directory".into());
    }
    Ok(directory)
}

#[cfg(unix)]
fn require_same_directory(expected: &File, actual: &File) -> Result<()> {
    use std::os::unix::fs::MetadataExt;

    let expected = expected.metadata()?;
    let actual = actual.metadata()?;
    if (expected.dev(), expected.ino()) != (actual.dev(), actual.ino()) {
        return Err("capture record parent changed since preflight".into());
    }
    Ok(())
}

#[cfg(not(unix))]
fn private_directory(_path: &Path) -> Result<File> {
    Err("native turn record export requires Unix private-file semantics".into())
}

#[cfg(not(unix))]
fn require_same_directory(_expected: &File, _actual: &File) -> Result<()> {
    Err("native turn record export requires Unix private-file semantics".into())
}
