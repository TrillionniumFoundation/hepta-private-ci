//! Owned directory for the explicitly selected checkpointed objective host.
//! No caller-supplied journal path can select the default history namespace.

use std::fs::DirBuilder;
use std::fs::File;
use std::fs::OpenOptions;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::DirBuilderExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_learning_ledger::checkpointed_run_start::RunStartStoreError;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::authbus_trust::invalid;

pub(super) const DIRECTORY: &str = "checkpointed-objective-run-start-v1";
const DEFAULT_DIRECTORY: &str = "objective-run-start-v1";
const BINDING_DOMAIN: &[u8] = b"hepta:agentd:checkpointed-objective-owned-root:v1\0";

pub(super) struct ObjectiveRunStartOwnedRoot {
    path: PathBuf,
    home_path: PathBuf,
    binding: Digest32,
    owner_uid: u32,
    // Retained directory descriptors bind all checkpoint reads and transitions.
    directory: File,
    home: File,
}

impl ObjectiveRunStartOwnedRoot {
    pub(super) fn open(
        identity: &AgentdIdentity,
        profile_digest: Digest32,
    ) -> Result<Self, AgentdError> {
        let home_path = identity.home_root.clone();
        if !home_path.is_absolute() || home_path.canonicalize()? != home_path {
            return Err(invalid("checkpointed objective home must be canonical"));
        }
        let home = open_directory(&home_path)?;
        let home_metadata = home.metadata()?;
        let owner_uid = home_metadata.uid();
        verify_directory(&home_path, &home, owner_uid).map_err(root_error)?;
        let path = home_path.join(DIRECTORY);
        match DirBuilder::new().mode(0o700).create(&path) {
            Ok(()) => home.sync_all()?,
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => {}
            Err(error) => return Err(error.into()),
        }
        let directory = open_directory(&path)?;
        let root = Self {
            binding: binding(identity, profile_digest, &path)?,
            path,
            home_path,
            owner_uid,
            directory,
            home,
        };
        root.check().map_err(root_error)?;
        Ok(root)
    }

    pub(super) fn path(&self) -> &Path {
        &self.path
    }

    pub(super) fn binding(&self) -> Digest32 {
        self.binding
    }

    pub(super) fn require_identity(
        &self,
        identity: &AgentdIdentity,
        profile_digest: Digest32,
    ) -> Result<(), AgentdError> {
        self.check().map_err(root_error)?;
        if identity.home_root != self.home_path
            || identity.layout.home_root() != self.home_path.as_path()
            || binding(identity, profile_digest, &self.path)? != self.binding
        {
            return Err(invalid(
                "checkpointed objective owned root identity changed",
            ));
        }
        Ok(())
    }

    pub(super) fn check(&self) -> Result<(), RunStartStoreError> {
        verify_directory(&self.home_path, &self.home, self.owner_uid)?;
        verify_directory(&self.path, &self.directory, self.owner_uid)?;
        let owned = self.directory.metadata()?;
        let home = self.home.metadata()?;
        if (owned.dev(), owned.ino()) == (home.dev(), home.ino()) {
            return Err(RunStartStoreError::BindingMismatch);
        }
        match std::fs::symlink_metadata(self.home_path.join(DEFAULT_DIRECTORY)) {
            Ok(default) if (owned.dev(), owned.ino()) == (default.dev(), default.ino()) => {
                return Err(RunStartStoreError::BindingMismatch);
            }
            Ok(_) => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
        // The kernel's legacy migration is deliberately unavailable to this
        // product host. It cannot rename or adopt a default journal.bin.
        match std::fs::symlink_metadata(self.path.join("journal.bin")) {
            Ok(_) => Err(RunStartStoreError::BindingMismatch),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
            Err(error) => Err(error.into()),
        }
    }
}

fn open_directory(path: &Path) -> Result<File, std::io::Error> {
    OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_DIRECTORY)
        .open(path)
}

fn verify_directory(
    path: &Path,
    retained: &File,
    owner_uid: u32,
) -> Result<(), RunStartStoreError> {
    let linked = std::fs::symlink_metadata(path)?;
    let opened = retained.metadata()?;
    if !linked.is_dir()
        || linked.file_type().is_symlink()
        || !opened.is_dir()
        || linked.uid() != owner_uid
        || opened.uid() != owner_uid
        || linked.mode() & 0o077 != 0
        || opened.mode() & 0o077 != 0
        || linked.nlink() == 0
        || opened.nlink() == 0
        || (linked.dev(), linked.ino()) != (opened.dev(), opened.ino())
    {
        return Err(RunStartStoreError::NotRegular);
    }
    Ok(())
}

fn binding(
    identity: &AgentdIdentity,
    profile_digest: Digest32,
    path: &Path,
) -> Result<Digest32, AgentdError> {
    if profile_digest.is_zero() {
        return Err(invalid("checkpointed objective profile digest is empty"));
    }
    let mut bytes = BINDING_DOMAIN.to_vec();
    for field in [
        identity.agent_id.as_str().as_bytes(),
        path.as_os_str().as_bytes(),
    ] {
        let length = u64::try_from(field.len())
            .map_err(|_| invalid("checkpointed objective binding is too large"))?;
        bytes.extend_from_slice(&length.to_be_bytes());
        bytes.extend_from_slice(field);
    }
    bytes.extend_from_slice(profile_digest.as_array());
    Ok(Digest32::of_bytes(&bytes))
}

fn root_error(error: RunStartStoreError) -> AgentdError {
    invalid(&format!("checkpointed objective owned root: {error}"))
}

#[cfg(test)]
#[path = "checkpointed_objective_root_tests.rs"]
mod tests;
