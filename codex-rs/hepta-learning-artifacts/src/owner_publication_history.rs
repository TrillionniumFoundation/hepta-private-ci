//! Immutable original publication material under the artifact owner's fence.
//!
//! These bytes are historical claims. They do not acknowledge a transaction,
//! authenticate CURRENT, renew a permission, or select or activate a model.
//! The host's cumulative artifact-root quota must include pending and temporary
//! files; the per-record bound and operation ceiling are not a byte quota.

use std::collections::BTreeMap;
use std::fs;
use std::fs::OpenOptions;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Write;
use std::path::PathBuf;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ArtifactOwnerHostError as Error;
use super::LearningArtifactOwnerHost;
use super::ensure_real_directory;
use super::parse_digest;
use super::sync_owner_directory;
use super::sync_recovered_owner_file;
use super::verify_owner_file;

pub const MAX_PUBLICATION_HISTORY_BYTES_V1: usize = 16 * 1024 * 1024;
const HISTORY_DIRECTORY: &str = "publication-history";
const HISTORY_FILE: &str = "material.hrt";
const PENDING_FILE: &str = ".publication.pending";

/// The immutable namespace of one original operation's historical claims.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationHistoryBindingV1 {
    pub agent_id: AgentId,
    pub policy_id: Sha256Digest,
    pub operation_id: StableId,
}

/// An untrusted history material read from the original artifact owner.
/// Consumers must still decode and revalidate their original typed claims.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactPublicationHistoryV1 {
    binding: ArtifactPublicationHistoryBindingV1,
    bytes: Vec<u8>,
}

impl ArtifactPublicationHistoryV1 {
    pub fn binding(&self) -> &ArtifactPublicationHistoryBindingV1 {
        &self.binding
    }

    pub fn bytes(&self) -> &[u8] {
        &self.bytes
    }
}

pub(super) type HistoryReservation = (AgentId, Sha256Digest, PathBuf);

pub(super) fn operation_digest(operation: &StableId) -> Digest32 {
    Digest32::of_bytes(operation.as_str().as_bytes())
}

impl LearningArtifactOwnerHost {
    /// Every operation directory reserves a slot, including an empty directory
    /// or one containing only interrupted .pending files. No checkpoint is
    /// synthesized from a reservation and no pending file is lookup input.
    pub(super) fn history_reservations(
        &self,
    ) -> Result<BTreeMap<Digest32, HistoryReservation>, Error> {
        let root = self.root.join(HISTORY_DIRECTORY);
        match fs::symlink_metadata(&root) {
            Ok(metadata) if metadata.is_dir() && !metadata.file_type().is_symlink() => {}
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Ok(BTreeMap::new());
            }
            Ok(_) => return Err(Error::PathBoundary),
            Err(error) => return Err(error.into()),
        }
        let mut reservations = BTreeMap::new();
        for entry in fs::read_dir(root)? {
            let entry = entry?;
            let metadata = fs::symlink_metadata(entry.path())?;
            if !metadata.is_dir() || metadata.file_type().is_symlink() {
                return Err(Error::PathBoundary);
            }
            let name = entry.file_name();
            let fields = name
                .to_str()
                .ok_or(Error::PathBoundary)?
                .split("--")
                .collect::<Vec<_>>();
            if fields.len() != 3 {
                return Err(Error::PathBoundary);
            }
            let operation = parse_digest(fields[0])?;
            let agent_id = AgentId::parse(fields[1]).map_err(|_| Error::PathBoundary)?;
            let policy_id = Sha256Digest::parse(fields[2]).map_err(|_| Error::PathBoundary)?;
            if format!("{operation}--{}--{}", agent_id.as_str(), policy_id.as_str())
                != name.to_str().ok_or(Error::PathBoundary)?
            {
                return Err(Error::PathBoundary);
            }
            orphan_staging(&entry.path())?;
            if reservations
                .insert(operation, (agent_id, policy_id, entry.path()))
                .is_some()
            {
                return Err(Error::IdentityConflict);
            }
            if reservations.len() > crate::MAX_DURABLE_ARTIFACT_RECORDS {
                return Err(Error::Capacity);
            }
        }
        Ok(reservations)
    }

    pub(crate) fn publication_history(
        &self,
        operation_id: &StableId,
    ) -> Result<Option<ArtifactPublicationHistoryV1>, Error> {
        let reservations = self.history_reservations()?;
        let Some((agent_id, policy_id, directory)) =
            reservations.get(&operation_digest(operation_id))
        else {
            return Ok(None);
        };
        let path = directory.join(HISTORY_FILE);
        match fs::symlink_metadata(&path) {
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(error) => return Err(error.into()),
            Ok(_) => {}
        }
        let (_, bytes) = open_history_record(&path)?;
        if bytes.is_empty() {
            return Err(Error::Capacity);
        }
        Ok(Some(ArtifactPublicationHistoryV1 {
            binding: ArtifactPublicationHistoryBindingV1 {
                agent_id: agent_id.clone(),
                policy_id: policy_id.clone(),
                operation_id: operation_id.clone(),
            },
            bytes,
        }))
    }

    /// Called only after the service has checked the original live request and
    /// the shared operation budget, while this same owner still holds its fence.
    pub(crate) fn retain_publication_history(
        &self,
        binding: &ArtifactPublicationHistoryBindingV1,
        bytes: &[u8],
    ) -> Result<(), Error> {
        if bytes.is_empty() || bytes.len() > MAX_PUBLICATION_HISTORY_BYTES_V1 {
            return Err(Error::Capacity);
        }
        let digest = operation_digest(&binding.operation_id);
        let reservations = self.history_reservations()?;
        if let Some((agent_id, policy_id, _)) = reservations.get(&digest)
            && (agent_id != &binding.agent_id || policy_id != &binding.policy_id)
        {
            return Err(Error::IdentityConflict);
        }
        ensure_real_directory(&self.root, HISTORY_DIRECTORY)?;
        let root = self.root.join(HISTORY_DIRECTORY);
        let name = format!(
            "{digest}--{}--{}",
            binding.agent_id.as_str(),
            binding.policy_id.as_str()
        );
        ensure_real_directory(&root, &name)?;
        let directory = root.join(name);
        let path = directory.join(HISTORY_FILE);
        // One fixed temporary name is recoverable garbage; the final name is
        // never removed, overwritten or rebuilt from a partial staging file.
        let orphan = orphan_staging(&directory)?;
        match fs::symlink_metadata(&path) {
            Ok(_) => {
                let (file, existing) = open_history_record(&path)?;
                if existing != bytes {
                    return Err(Error::IdentityConflict);
                }
                sync_recovered_owner_file(&file, &path)?;
                sync_owner_directory(&directory)?;
                if let Some(orphan) = orphan {
                    fs::remove_file(orphan)?;
                }
                verify_owner_file(&file, &path)?;
                return sync_owner_directory(&directory);
            }
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
            Err(error) => return Err(error.into()),
        }
        if let Some(orphan) = orphan {
            fs::remove_file(orphan)?;
            sync_owner_directory(&directory)?;
        }
        let temporary = directory.join(PENDING_FILE);
        let mut options = OpenOptions::new();
        options.read(true).write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        let mut file = options.open(&temporary)?;
        #[cfg(test)]
        if INTERRUPT_STAGE.with(|flag| flag.replace(false)) {
            file.write_all(&bytes[..bytes.len() / 2])?;
            file.sync_all()?;
            sync_owner_directory(&directory)?;
            return Err(Error::Indeterminate);
        }
        file.write_all(bytes)
            .and_then(|()| file.sync_all())
            .map_err(|_| Error::Indeterminate)?;
        verify_history_file(&file, &temporary)?;
        // This atomic no-overwrite operation publishes only already-synced bytes.
        // Unsupported filesystems return their actual I/O error; no overwrite or
        // copy fallback can turn a partial formal file into a published history.
        fs::hard_link(&temporary, &path)?;
        verify_history_file(&file, &path)?;
        sync_recovered_owner_file(&file, &path)?;
        sync_owner_directory(&directory)?;
        let (_, published) = open_history_record(&path)?;
        if published != bytes {
            return Err(Error::IdentityConflict);
        }
        fs::remove_file(&temporary)?;
        verify_owner_file(&file, &path)?;
        sync_owner_directory(&directory)?;
        Ok(())
    }
}

// History alone can retain the exact two-name publication window after a crash.
// Reading it never reclaims staging or relaxes the owner's ordinary file checks.
fn open_history_record(path: &std::path::Path) -> Result<(fs::File, Vec<u8>), Error> {
    let before = fs::symlink_metadata(path)?;
    if before.file_type().is_symlink()
        || !before.is_file()
        || before.len() > MAX_PUBLICATION_HISTORY_BYTES_V1 as u64
    {
        return Err(Error::Capacity);
    }
    let mut file = fs::File::open(path)?;
    verify_history_file(&file, path)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let opened = file.metadata()?;
        if (before.dev(), before.ino()) != (opened.dev(), opened.ino()) {
            return Err(Error::IdentityConflict);
        }
    }
    match file.try_lock_shared() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => return Err(Error::WriterFenceBusy),
        Err(TryLockError::Error(error)) => return Err(error.into()),
    }
    let mut bytes = Vec::new();
    (&mut file)
        .take(MAX_PUBLICATION_HISTORY_BYTES_V1 as u64 + 1)
        .read_to_end(&mut bytes)?;
    let _ = file.unlock();
    verify_history_file(&file, path)?;
    if bytes.len() > MAX_PUBLICATION_HISTORY_BYTES_V1 {
        return Err(Error::Capacity);
    }
    Ok((file, bytes))
}

fn verify_history_file(file: &fs::File, path: &std::path::Path) -> Result<(), Error> {
    let located = fs::symlink_metadata(path)?;
    let opened = file.metadata()?;
    if !located.is_file() || located.file_type().is_symlink() || !opened.is_file() {
        return Err(Error::PathBoundary);
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if (located.dev(), located.ino()) != (opened.dev(), opened.ino()) {
            return Err(Error::IdentityConflict);
        }
        if located.nlink() != opened.nlink()
            || located.mode() & 0o077 != 0
            || opened.mode() & 0o077 != 0
        {
            return Err(Error::PathBoundary);
        }
        match opened.nlink() {
            1 => {}
            2 if path.file_name() == Some(std::ffi::OsStr::new(HISTORY_FILE)) => {
                let pending = match fs::symlink_metadata(path.with_file_name(PENDING_FILE)) {
                    Ok(metadata) => metadata,
                    Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                        return Err(Error::PathBoundary);
                    }
                    Err(error) => return Err(error.into()),
                };
                if !pending.is_file()
                    || pending.file_type().is_symlink()
                    || (pending.dev(), pending.ino()) != (opened.dev(), opened.ino())
                    || pending.nlink() != 2
                    || pending.mode() & 0o077 != 0
                {
                    return Err(Error::PathBoundary);
                }
            }
            _ => return Err(Error::PathBoundary),
        }
    }
    Ok(())
}

fn orphan_staging(directory: &std::path::Path) -> Result<Option<PathBuf>, Error> {
    let mut pending = None;
    for entry in fs::read_dir(directory)? {
        let entry = entry?;
        let name = entry.file_name();
        let name = name.to_str().ok_or(Error::PathBoundary)?;
        let metadata = fs::symlink_metadata(entry.path())?;
        if !metadata.is_file()
            || metadata.file_type().is_symlink()
            || metadata.len() > MAX_PUBLICATION_HISTORY_BYTES_V1 as u64
        {
            return Err(Error::PathBoundary);
        }
        if name == HISTORY_FILE {
            if metadata.len() == 0 {
                return Err(Error::Capacity);
            }
        } else if name == PENDING_FILE {
            pending = Some(entry.path());
        } else {
            return Err(Error::PathBoundary);
        }
    }
    Ok(pending)
}

#[cfg(test)]
std::thread_local! {
    static INTERRUPT_STAGE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}

#[cfg(test)]
#[path = "owner_publication_history_tests.rs"]
mod tests;
