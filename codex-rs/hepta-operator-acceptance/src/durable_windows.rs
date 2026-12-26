use std::fs::File;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::windows::ffi::OsStrExt;
use std::path::Path;
use std::path::PathBuf;

use codex_utils_path::PrivateFileAccess;
use codex_utils_path::PrivateStateSnapshot;
use codex_utils_path::create_new_private_state_child;
use codex_utils_path::create_private_publication_staging;
use codex_utils_path::discard_private_recovery_copy;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_existing_private_state_directory_for_sync;
use codex_utils_path::open_frozen_private_state_child;
use codex_utils_path::open_private_state_child;
use codex_utils_path::private_state_directory_snapshot;
use codex_utils_path::private_state_file_snapshot;
use codex_utils_path::replace_private_state_child;
use codex_utils_path::require_non_impersonating_thread;

use super::invalid;
use super::publication::PublicationAttempt;
use super::secure_read;
use super::sidecar_parent;
use crate::AcceptanceError;
use crate::ceremony::random_hex;
use windows_sys::Win32::Storage::FileSystem::MOVEFILE_REPLACE_EXISTING;
use windows_sys::Win32::Storage::FileSystem::MOVEFILE_WRITE_THROUGH;
use windows_sys::Win32::Storage::FileSystem::MoveFileExW;

const FILE_ATTRIBUTE_DIRECTORY: u64 = 0x0010;
const FILE_ATTRIBUTE_REPARSE_POINT: u64 = 0x0400;

/// Keep the strict, existing NTFS directory and its namespace pinned throughout
/// an operation. No read or write operation creates or repairs the directory.
pub(super) struct DirectoryGuard {
    file: File,
    path: PathBuf,
    identity: DirectoryIdentity,
}

#[derive(Debug, Eq, PartialEq)]
struct DirectoryIdentity {
    volume: u64,
    index: u64,
}

impl DirectoryIdentity {
    fn capture(file: &File) -> Result<Self, AcceptanceError> {
        let information = winapi_util::file::information(file)?;
        let attributes = information.file_attributes();
        if attributes & FILE_ATTRIBUTE_DIRECTORY == 0
            || attributes & FILE_ATTRIBUTE_REPARSE_POINT != 0
        {
            return Err(invalid("sidecar parent must be a retained real directory"));
        }
        Ok(Self {
            volume: information.volume_serial_number(),
            index: information.file_index(),
        })
    }
}

impl DirectoryGuard {
    pub(super) fn open(path: &Path, writable: bool) -> Result<Self, AcceptanceError> {
        require_non_impersonating_thread()?;
        let file = if writable {
            open_existing_private_state_directory_for_sync(path)?
        } else {
            open_existing_private_state_directory(path)?
        };
        private_state_directory_snapshot(&file)?;
        let identity = DirectoryIdentity::capture(&file)?;
        require_non_impersonating_thread()?;
        Ok(Self {
            file,
            path: path.to_path_buf(),
            identity,
        })
    }

    pub(super) fn verify(&self) -> Result<(), AcceptanceError> {
        require_non_impersonating_thread()?;
        // Recheck owner/DACL and both real handle identities. Directory mutation
        // timestamps may legitimately change when publishing a child.
        private_state_directory_snapshot(&self.file)?;
        let current = open_existing_private_state_directory(&self.path)?;
        if DirectoryIdentity::capture(&self.file)? != self.identity
            || DirectoryIdentity::capture(&current)? != self.identity
        {
            return Err(invalid("sidecar parent changed its retained identity"));
        }
        require_non_impersonating_thread()?;
        Ok(())
    }

    pub(super) fn sync_all(&self) -> Result<(), AcceptanceError> {
        self.verify()?;
        self.file.sync_all()?;
        self.verify()
    }

    pub(super) fn replace(&self, source: &Path, destination: &Path) -> Result<(), AcceptanceError> {
        if source.parent() != Some(self.path.as_path())
            || destination.parent() != Some(self.path.as_path())
        {
            return Err(invalid("replacement must remain in the retained directory"));
        }
        self.verify()?;
        // Retain the exact private staging object through native publication.
        // A later file with equal bytes must not satisfy its identity check.
        let replacement =
            open_private_state_child(&self.file, leaf(source)?, PrivateFileAccess::Read)?;
        let before = winapi_util::file::information(&replacement)?;
        replace_private_state_child(&self.file, leaf(source)?, leaf(destination)?)?;
        #[cfg(test)]
        if let Some(substitute) = REPLACEMENT_TEST_SUBSTITUTE.with(|slot| slot.borrow_mut().take())
        {
            replace_private_state_child(&self.file, leaf(&substitute)?, leaf(destination)?)?;
        }
        self.verify()?;
        let after = winapi_util::file::information(&replacement)?;
        if (
            before.file_attributes(),
            before.creation_time(),
            before.file_index(),
            before.last_write_time(),
            before.number_of_links(),
            before.file_size(),
            before.volume_serial_number(),
        ) != (
            after.file_attributes(),
            after.creation_time(),
            after.file_index(),
            after.last_write_time(),
            after.number_of_links(),
            after.file_size(),
            after.volume_serial_number(),
        ) {
            return Err(invalid(
                "replacement sidecar handle changed during publication",
            ));
        }
        // Rename may update native change time. Capture its complete current
        // private snapshot from the original handle, then require the published
        // pathname to resolve to that same object and unchanged snapshot.
        let published = FileSnapshot::capture(&replacement, "replacement sidecar")?;
        verify_unchanged(&replacement, destination, &published, "replacement sidecar")?;
        self.verify()
    }
}

fn parent(path: &Path) -> Result<&Path, AcceptanceError> {
    path.parent()
        .ok_or_else(|| invalid("private artifact has no parent"))
}

fn leaf(path: &Path) -> Result<&str, AcceptanceError> {
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| invalid("private artifact needs one literal Unicode leaf"))?;
    if name.is_empty()
        || name.encode_utf16().count() > 255
        || matches!(name, "." | "..")
        || name.ends_with('.')
        || name.ends_with(' ')
        || name
            .chars()
            .any(|value| matches!(value, '\0' | '/' | '\\' | ':'))
    {
        return Err(invalid("private artifact needs one literal normal leaf"));
    }
    Ok(name)
}

/// Immutable inputs refuse concurrent write/delete sharing while bytes are read.
/// Both the file and parent remain held until the caller completes verification.
pub(super) fn open_input(path: &Path) -> Result<(File, DirectoryGuard), AcceptanceError> {
    let directory = DirectoryGuard::open(parent(path)?, /*writable*/ false)?;
    let file = open_frozen_private_state_child(&directory.file, leaf(path)?)?;
    directory.verify()?;
    Ok((file, directory))
}

pub(super) fn create_new(path: &Path) -> Result<(File, DirectoryGuard), AcceptanceError> {
    let directory = DirectoryGuard::open(parent(path)?, /*writable*/ true)?;
    let file = create_new_private_state_child(&directory.file, leaf(path)?)?;
    directory.verify()?;
    Ok((file, directory))
}

pub(super) fn open_lock(
    root: &Path,
    create: bool,
) -> Result<(File, DirectoryGuard), AcceptanceError> {
    let directory = DirectoryGuard::open(root, create)?;
    let name = ".operator-acceptance.lock";
    if create {
        let created = open_private_state_child(&directory.file, name, PrivateFileAccess::Create)?;
        created.sync_all()?;
        drop(created);
        directory.sync_all()?;
    }
    // No delete sharing: another process cannot replace the lock's pathname
    // while the returned handle owns the exclusive OS lock.
    let file = open_frozen_private_state_child(&directory.file, name).map_err(|error| {
        if !create && error.kind() == std::io::ErrorKind::NotFound {
            invalid("read-only receipt verification requires the existing sidecar lock")
        } else {
            error.into()
        }
    })?;
    directory.verify()?;
    Ok((file, directory))
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct FileSnapshot {
    private: PrivateStateSnapshot,
}

impl FileSnapshot {
    pub(super) fn capture(file: &File, _label: &str) -> Result<Self, AcceptanceError> {
        require_non_impersonating_thread()?;
        // This exact handle is checked for owner/DACL, one-link regular-file
        // identity, reparse attributes, mutation metadata and deletion state.
        Ok(Self {
            private: private_state_file_snapshot(file)?,
        })
    }
}

pub(super) fn verify_unchanged(
    file: &File,
    path: &Path,
    before: &FileSnapshot,
    label: &str,
) -> Result<(), AcceptanceError> {
    let after_handle = FileSnapshot::capture(file, label)?;
    let directory = DirectoryGuard::open(parent(path)?, /*writable*/ false)?;
    // Verification is also used by a retained CREATE_NEW writer. It must not
    // conflict with that writer's own handle; public reads use frozen handles.
    let current_path =
        open_private_state_child(&directory.file, leaf(path)?, PrivateFileAccess::Read)?;
    let after_path = FileSnapshot::capture(&current_path, label)?;
    directory.verify()?;
    if before != &after_handle || before != &after_path {
        return Err(invalid(format!(
            "{label} handle or path changed during verification"
        )));
    }
    Ok(())
}

pub(super) fn verify_path(path: &Path, label: &str) -> Result<(), AcceptanceError> {
    let (file, _directory) = open_input(path)?;
    let before = FileSnapshot::capture(&file, label)?;
    verify_unchanged(&file, path, &before, label)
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
fn open_without_following(path: &Path) -> Result<File, AcceptanceError> {
    use std::os::windows::fs::OpenOptionsExt;
    use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;
    require_non_impersonating_thread()?;
    // Native test fixtures must be able to open an unsafe object before the
    // real FileSnapshot checker rejects it. Production still uses open_input.
    Ok(std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT)
        .open(path)?)
}

pub(super) fn write_new(path: &Path, bytes: &[u8]) -> Result<(), AcceptanceError> {
    leaf(path)?;
    let parent = sidecar_parent(path)?;
    let directory = DirectoryGuard::open(parent, /*writable*/ true)?;
    let staging = parent.join(format!(".operator-write-{}.tmp", random_hex::<16>()?));
    let mut file =
        create_private_publication_staging(&directory.file, std::ffi::OsStr::new(leaf(&staging)?))?;
    let mut publication = PublicationAttempt::default();
    let result = (|| -> Result<(File, FileSnapshot), AcceptanceError> {
        FileSnapshot::capture(&file, "new sidecar staging artifact")?;
        file.write_all(bytes)?;
        file.sync_all()?;
        let staged = FileSnapshot::capture(&file, "sidecar staging artifact")?;
        verify_bytes(&mut file, bytes)?;
        verify_unchanged(&file, &staging, &staged, "sidecar staging artifact")?;
        #[cfg(test)]
        output_tests::before_publication(parent);
        directory.verify()?;
        publication.run(|| publish(&staging, path, /*replace*/ false))?;
        directory.verify()?;
        let published = FileSnapshot::capture(&file, "published sidecar artifact")?;
        verify_bytes(&mut file, bytes)?;
        verify_unchanged(&file, path, &published, "published sidecar artifact")?;
        // Transfer identity to an existing read-only handle before dropping the
        // original writer, so the modern frozen readback can acquire its share.
        let retained =
            open_private_state_child(&directory.file, leaf(path)?, PrivateFileAccess::Read)?;
        verify_unchanged(&retained, path, &published, "published sidecar artifact")?;
        Ok((retained, published))
    })();
    match result {
        Err(error) => publication.finish(Err(error), || {
            // Only a pre-publication failure may delete this exact owned file.
            // Native errors and postchecks never authorize pathname cleanup.
            discard_private_recovery_copy(&file)?;
            Ok(())
        }),
        Ok((retained, published)) => {
            drop(file);
            if secure_read(path, bytes.len())? != bytes {
                return Err(invalid(
                    "sidecar artifact differs after durable publication",
                ));
            }
            verify_unchanged(&retained, path, &published, "published sidecar artifact")?;
            directory.verify()
        }
    }
}

pub(super) fn publish(staging: &Path, destination: &Path, replace: bool) -> io::Result<()> {
    let absolute = std::path::absolute(staging)?;
    let parent = absolute
        .parent()
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "durable path has no parent"))?;
    let canonical_parent = parent.canonicalize()?;
    let staging = wide_leaf(&canonical_parent, staging)?;
    let destination = wide_leaf(&canonical_parent, destination)?;
    let flags = if replace {
        MOVEFILE_WRITE_THROUGH | MOVEFILE_REPLACE_EXISTING
    } else {
        MOVEFILE_WRITE_THROUGH
    };
    // SAFETY: Both buffers are NUL-terminated UTF-16 paths and outlive the call.
    if unsafe { MoveFileExW(staging.as_ptr(), destination.as_ptr(), flags) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

fn wide_leaf(canonical_parent: &Path, path: &Path) -> io::Result<Vec<u16>> {
    // Do not canonicalize through the leaf: it may not exist yet.
    let name = path.file_name().ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "durable path has no file name")
    })?;
    let mut wide = canonical_parent
        .join(name)
        .as_os_str()
        .encode_wide()
        .collect::<Vec<_>>();
    if wide.contains(&0) || wide.len() > 32_766 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "durable path contains NUL or exceeds the Windows path limit",
        ));
    }
    wide.push(0);
    Ok(wide)
}

#[cfg(test)]
#[path = "durable_windows_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "durable_windows_private_tests.rs"]
mod private_tests;

#[cfg(test)]
std::thread_local! {
    static REPLACEMENT_TEST_SUBSTITUTE: std::cell::RefCell<Option<PathBuf>> =
        const { std::cell::RefCell::new(None) };
}

#[cfg(test)]
#[path = "durable_windows_replacement_tests.rs"]
mod replacement_tests;

#[cfg(test)]
#[path = "durable_windows_custody_tests.rs"]
pub(super) mod custody_tests;

#[cfg(test)]
#[path = "durable_windows_output_tests.rs"]
mod output_tests;
