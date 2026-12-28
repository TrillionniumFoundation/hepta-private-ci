//! Bounded reads of owner-protected authority documents.
//!
//! Validation and reading use one opened file descriptor. This does not freeze
//! a trusted owner's later writes or establish a lease on ancestor directories.

use std::error::Error as StdError;
use std::path::Path;

use serde::de::DeserializeOwned;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;

/// Read one absolute, owner-only JSON file without following a final symlink.
/// Non-Unix hosts reject this operation because no equivalent owner policy is
/// implemented here.
pub fn read_owner_only_json<T: DeserializeOwned>(
    path: &Path,
    label: &str,
    maximum_bytes: u64,
) -> Result<T> {
    let bytes = read_document(path, label, maximum_bytes)?;
    Ok(serde_json::from_slice(&bytes)?)
}

#[cfg(unix)]
fn read_document(path: &Path, label: &str, maximum_bytes: u64) -> Result<Vec<u8>> {
    use std::io::Read;
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;

    if !path.is_absolute() {
        return Err(format!("{label} path must be absolute").into());
    }
    if maximum_bytes == 0 || maximum_bytes > 1024 * 1024 {
        return Err("authority document limit must be within 1..=1048576 bytes".into());
    }
    let mut file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)?;
    let metadata = file.metadata()?;
    let owner = rustix::process::geteuid().as_raw();
    if !metadata.is_file()
        || metadata.nlink() != 1
        || metadata.mode() & 0o077 != 0
        || (metadata.uid() != 0 && metadata.uid() != owner)
    {
        return Err(format!("{label} must be an owner-only root/owner regular file").into());
    }
    if metadata.len() == 0 || metadata.len() > maximum_bytes {
        return Err(format!("{label} size is outside the accepted bound").into());
    }
    let mut bytes = Vec::new();
    file.by_ref()
        .take(maximum_bytes + 1)
        .read_to_end(&mut bytes)?;
    if bytes.is_empty() || bytes.len() as u64 > maximum_bytes {
        return Err(format!("{label} size is outside the accepted bound").into());
    }
    Ok(bytes)
}

#[cfg(not(unix))]
fn read_document(_path: &Path, _label: &str, _maximum_bytes: u64) -> Result<Vec<u8>> {
    Err("owner-protected authority documents require Unix".into())
}

#[cfg(all(test, unix))]
#[path = "private_documents_tests.rs"]
mod tests;
