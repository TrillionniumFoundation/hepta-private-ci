//! Path normalization, symlink resolution, and atomic writes shared across Codex crates.

mod durable_publish;
pub(crate) mod env;
pub use durable_publish::publish_synced_file;
pub use env::is_wsl;

#[cfg(windows)]
mod file_identity_windows;
#[cfg(windows)]
pub use file_identity_windows::same_file_handles;

#[cfg(windows)]
mod private_file_identity_windows;
#[cfg(windows)]
pub use private_file_identity_windows::PrivateFileIdentity;
#[cfg(windows)]
pub use private_file_identity_windows::PrivateFileKind;
#[cfg(windows)]
pub use private_file_identity_windows::PrivateSecurityIdentity;
#[cfg(windows)]
pub use private_file_identity_windows::WindowsFileId;

#[cfg(windows)]
mod private_child_name_windows;
#[cfg(windows)]
pub use private_child_name_windows::validate_private_windows_child_name;
#[cfg(windows)]
mod private_artifacts_windows;
#[cfg(windows)]
pub use private_artifacts_windows::PrivateFile;
#[cfg(windows)]
pub use private_artifacts_windows::RetainedPrivateDirectory;

#[cfg(windows)]
mod private_state_windows;
#[cfg(windows)]
mod private_state_windows_read;
#[cfg(windows)]
pub use private_state_windows::PrivateFileAccess;
#[cfg(windows)]
pub use private_state_windows::PrivateStateSnapshot;
#[cfg(windows)]
pub use private_state_windows::canonical_existing_path_without_reparse;
#[cfg(windows)]
pub use private_state_windows::create_new_private_state_child;
#[cfg(windows)]
pub use private_state_windows::create_private_publication_staging;
#[cfg(windows)]
pub use private_state_windows::create_private_recovery_copy;
#[cfg(windows)]
pub use private_state_windows::create_private_state_child;
#[cfg(windows)]
pub use private_state_windows::create_private_state_directory;
#[cfg(windows)]
pub use private_state_windows::discard_private_recovery_copy;
#[cfg(windows)]
pub use private_state_windows::open_existing_private_state_directory;
#[cfg(windows)]
pub use private_state_windows::open_existing_private_state_directory_for_sync;
#[cfg(windows)]
pub use private_state_windows::open_frozen_private_state_child;
#[cfg(windows)]
pub use private_state_windows::open_private_recovery_source;
#[cfg(windows)]
pub use private_state_windows::open_private_state_child;
#[cfg(windows)]
pub use private_state_windows::open_private_state_directory;
#[cfg(windows)]
pub use private_state_windows::private_state_child_exists;
#[cfg(windows)]
pub use private_state_windows::private_state_directory_snapshot;
#[cfg(windows)]
pub use private_state_windows::private_state_file_snapshot;
#[cfg(windows)]
pub use private_state_windows::private_state_snapshot;
#[cfg(windows)]
pub use private_state_windows::replace_private_state_child;
#[cfg(windows)]
pub use private_state_windows::replace_synced_file;
#[cfg(windows)]
pub use private_state_windows::require_non_impersonating_thread;
#[cfg(windows)]
pub use private_state_windows_read::read_private_state_child;

use codex_utils_absolute_path::AbsolutePathBuf;
use std::collections::HashSet;
use std::io;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use tempfile::NamedTempFile;

pub fn normalize_for_path_comparison(path: impl AsRef<Path>) -> std::io::Result<PathBuf> {
    let canonical = path.as_ref().canonicalize()?;
    Ok(normalize_for_wsl(canonical))
}

/// Compare paths after applying Codex's filesystem normalization.
///
/// If either path cannot be normalized, this falls back to direct path equality.
pub fn paths_match_after_normalization(left: impl AsRef<Path>, right: impl AsRef<Path>) -> bool {
    if let (Ok(left), Ok(right)) = (
        normalize_for_path_comparison(left.as_ref()),
        normalize_for_path_comparison(right.as_ref()),
    ) {
        return left == right;
    }
    left.as_ref() == right.as_ref()
}

pub fn normalize_for_native_workdir(path: impl AsRef<Path>) -> PathBuf {
    normalize_for_native_workdir_with_flag(path.as_ref().to_path_buf(), cfg!(windows))
}

pub struct SymlinkWritePaths {
    pub read_path: Option<PathBuf>,
    pub write_path: PathBuf,
}

/// Resolve the final filesystem target for `path` while retaining a safe write path.
///
/// This follows symlink chains (including relative symlink targets) until it reaches a
/// non-symlink path. If the chain cycles or any metadata/link resolution fails, it
/// returns `read_path: None` and uses the original absolute path as `write_path`.
/// There is no fixed max-resolution count; cycles are detected via a visited set.
pub fn resolve_symlink_write_paths(path: &Path) -> io::Result<SymlinkWritePaths> {
    let root = AbsolutePathBuf::from_absolute_path(path)
        .map(AbsolutePathBuf::into_path_buf)
        .unwrap_or_else(|_| path.to_path_buf());
    let mut current = root.clone();
    let mut visited = HashSet::new();

    // Follow symlink chains while guarding against cycles.
    loop {
        let meta = match std::fs::symlink_metadata(&current) {
            Ok(meta) => meta,
            Err(err) if err.kind() == io::ErrorKind::NotFound => {
                return Ok(SymlinkWritePaths {
                    read_path: Some(current.clone()),
                    write_path: current,
                });
            }
            Err(_) => {
                return Ok(SymlinkWritePaths {
                    read_path: None,
                    write_path: root,
                });
            }
        };

        if !meta.file_type().is_symlink() {
            return Ok(SymlinkWritePaths {
                read_path: Some(current.clone()),
                write_path: current,
            });
        }

        // If we've already seen this path, the chain cycles.
        if !visited.insert(current.clone()) {
            return Ok(SymlinkWritePaths {
                read_path: None,
                write_path: root,
            });
        }

        let target = match std::fs::read_link(&current) {
            Ok(target) => target,
            Err(_) => {
                return Ok(SymlinkWritePaths {
                    read_path: None,
                    write_path: root,
                });
            }
        };

        let next = if target.is_absolute() {
            AbsolutePathBuf::from_absolute_path(&target)
        } else if let Some(parent) = current.parent() {
            Ok(AbsolutePathBuf::resolve_path_against_base(&target, parent))
        } else {
            return Ok(SymlinkWritePaths {
                read_path: None,
                write_path: root,
            });
        };

        let next = match next {
            Ok(path) => path.into_path_buf(),
            Err(_) => {
                return Ok(SymlinkWritePaths {
                    read_path: None,
                    write_path: root,
                });
            }
        };

        current = next;
    }
}

#[derive(Debug, Clone, Copy)]
pub enum AtomicWriteStage {
    ResolveParent,
    CreateDirectory,
    CreateTemporaryFile,
    WriteTemporaryFile,
    Persist,
}

#[derive(Debug)]
pub struct AtomicWriteError {
    pub stage: AtomicWriteStage,
    pub error: io::Error,
}

pub fn write_atomically(write_path: &Path, contents: &str) -> io::Result<()> {
    write_atomically_with_error_stage(write_path, contents).map_err(|failure| failure.error)
}

/// Preserve the original I/O error while identifying the failing atomic-write stage.
pub fn write_atomically_with_error_stage(
    write_path: &Path,
    contents: &str,
) -> Result<(), AtomicWriteError> {
    let parent = write_path.parent().ok_or_else(|| AtomicWriteError {
        stage: AtomicWriteStage::ResolveParent,
        error: io::Error::new(
            io::ErrorKind::InvalidInput,
            format!("path {} has no parent directory", write_path.display()),
        ),
    })?;
    std::fs::create_dir_all(parent).map_err(|error| AtomicWriteError {
        stage: AtomicWriteStage::CreateDirectory,
        error,
    })?;
    let mut tmp = NamedTempFile::new_in(parent).map_err(|error| AtomicWriteError {
        stage: AtomicWriteStage::CreateTemporaryFile,
        error,
    })?;
    tmp.write_all(contents.as_bytes())
        .map_err(|error| AtomicWriteError {
            stage: AtomicWriteStage::WriteTemporaryFile,
            error,
        })?;
    tmp.persist(write_path).map_err(|error| AtomicWriteError {
        stage: AtomicWriteStage::Persist,
        error: error.into(),
    })?;
    Ok(())
}

fn normalize_for_wsl(path: PathBuf) -> PathBuf {
    normalize_for_wsl_with_flag(path, env::is_wsl())
}

fn normalize_for_native_workdir_with_flag(path: PathBuf, is_windows: bool) -> PathBuf {
    if is_windows {
        dunce::simplified(&path).to_path_buf()
    } else {
        path
    }
}

fn normalize_for_wsl_with_flag(path: PathBuf, is_wsl: bool) -> PathBuf {
    if !is_wsl {
        return path;
    }

    if !is_wsl_case_insensitive_path(&path) {
        return path;
    }

    lower_ascii_path(path)
}

fn is_wsl_case_insensitive_path(path: &Path) -> bool {
    #[cfg(target_os = "linux")]
    {
        use std::os::unix::ffi::OsStrExt;
        use std::path::Component;

        let mut components = path.components();
        let Some(Component::RootDir) = components.next() else {
            return false;
        };
        let Some(Component::Normal(mnt)) = components.next() else {
            return false;
        };
        if !ascii_eq_ignore_case(mnt.as_bytes(), b"mnt") {
            return false;
        }
        let Some(Component::Normal(drive)) = components.next() else {
            return false;
        };
        let drive_bytes = drive.as_bytes();
        drive_bytes.len() == 1 && drive_bytes[0].is_ascii_alphabetic()
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = path;
        false
    }
}

#[cfg(target_os = "linux")]
fn ascii_eq_ignore_case(left: &[u8], right: &[u8]) -> bool {
    left.len() == right.len()
        && left
            .iter()
            .zip(right)
            .all(|(lhs, rhs)| lhs.to_ascii_lowercase() == *rhs)
}

#[cfg(target_os = "linux")]
fn lower_ascii_path(path: PathBuf) -> PathBuf {
    use std::ffi::OsString;
    use std::os::unix::ffi::OsStrExt;
    use std::os::unix::ffi::OsStringExt;

    // WSL mounts Windows drives under /mnt/<drive>, which are case-insensitive.
    let bytes = path.as_os_str().as_bytes();
    let mut lowered = Vec::with_capacity(bytes.len());
    for byte in bytes {
        lowered.push(byte.to_ascii_lowercase());
    }
    PathBuf::from(OsString::from_vec(lowered))
}

#[cfg(not(target_os = "linux"))]
fn lower_ascii_path(path: PathBuf) -> PathBuf {
    path
}

#[cfg(test)]
#[path = "path_utils_tests.rs"]
mod tests;
