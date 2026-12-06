use std::fs::OpenOptions;
use std::io::Read;
use std::path::Path;

use sha2::Digest;
use sha2::Sha256;

use crate::AcceptanceError;

use super::MAX_ARTIFACT_BYTES;
use super::invalid;
use super::same_file_snapshot;
use super::verify_regular_metadata;
use super::verify_secure_directory;
#[cfg(windows)]
use super::windows;

/// Hash actual on-disk bytes with the same inode/permission/path continuity
/// checks as secure_hash, but reject oversized child-state files BEFORE any
/// bulk read. Memory use stays bounded by one 128 KiB streaming buffer.
pub(crate) fn secure_hash_bounded(
    path: &Path,
    max_bytes: u64,
) -> Result<(String, u64), AcceptanceError> {
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
    }
    #[cfg(windows)]
    windows::configure_open(&mut options);
    let mut file = options.open(path)?;
    let before = file.metadata()?;
    verify_regular_metadata(&before, "manifest artifact")?;
    #[cfg(windows)]
    let windows_before = windows::FileSnapshot::capture(&file, "manifest artifact")?;
    if before.len() > MAX_ARTIFACT_BYTES {
        return Err(invalid("manifest artifact exceeds the 2 GiB bound"));
    }
    if before.len() > max_bytes {
        return Err(invalid("manifest artifact exceeds its byte bound"));
    }
    let mut hasher = Sha256::new();
    let mut buffer = [0_u8; 128 * 1024];
    loop {
        let count = file.read(&mut buffer)?;
        if count == 0 {
            break;
        }
        hasher.update(&buffer[..count]);
    }
    #[cfg(windows)]
    windows::verify_unchanged(&file, path, &windows_before, "manifest artifact")?;
    let after_fd = file.metadata()?;
    let after_path = std::fs::metadata(path)?;
    let after_link = std::fs::symlink_metadata(path)?;
    if after_link.file_type().is_symlink()
        || !same_file_snapshot(&before, &after_fd)
        || !same_file_snapshot(&before, &after_path)
    {
        return Err(invalid("manifest artifact changed while it was hashed"));
    }
    Ok((format!("{:x}", hasher.finalize()), before.len()))
}

/// A missing lock path does not mean an owner namespace is new. In particular,
/// the previous writer may still hold a detached inode after an unlink. Before
/// creating a replacement lock, reject recognizable immutable owner state.
/// Call again after acquiring the new lock to fence races with path creation.
/// Whole-root rollback still needs an independently retained witness.
pub(crate) fn reject_recreated_sidecar_for_owner_history(
    root: &Path,
    original_lock_present: bool,
    owned_filenames: &[&str],
    owned_prefixes: &[&str],
) -> Result<(), AcceptanceError> {
    if original_lock_present {
        return Ok(());
    }
    verify_secure_directory(root, "sidecar owner directory")?;
    for entry in std::fs::read_dir(root)? {
        let filename = entry?.file_name();
        let name = filename
            .to_str()
            .ok_or_else(|| invalid("non-UTF8 entry in owner directory"))?;
        if owned_filenames.contains(&name)
            || owned_prefixes
                .iter()
                .any(|prefix| name.starts_with(*prefix))
        {
            return Err(invalid(
                "initialized durable owner lost its original sidecar writer lock",
            ));
        }
    }
    Ok(())
}
