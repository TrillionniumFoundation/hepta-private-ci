//! Same-directory durable publication for callers that own their staging files.

use std::io;
use std::path::Path;

/// Publish a closed, already-synchronized staging file in its current directory.
///
/// The caller owns the parent and entries and is responsible for permission,
/// identity and authorization checks. This function grants no such authority.
/// Unix renames then synchronizes the parent; Windows reuses the existing
/// write-through replacement helper. No cross-volume or delayed fallback is used.
/// An I/O error can occur after replacement; it must not be acknowledged as a
/// durable commit or treated as proof that the previous destination survived.
pub fn publish_synced_file(staging: &Path, destination: &Path) -> io::Result<()> {
    let parent = staging.parent().ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "durable staging has no parent")
    })?;
    if destination.parent() != Some(parent) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "durable replacement must remain in the staging directory",
        ));
    }
    publish_same_directory(staging, destination)
}

#[cfg(unix)]
fn publish_same_directory(staging: &Path, destination: &Path) -> io::Result<()> {
    std::fs::rename(staging, destination)?;
    let parent = destination.parent().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "durable destination has no parent",
        )
    })?;
    let parent = if parent.as_os_str().is_empty() {
        Path::new(".")
    } else {
        parent
    };
    std::fs::File::open(parent)?.sync_all()
}

#[cfg(windows)]
fn publish_same_directory(staging: &Path, destination: &Path) -> io::Result<()> {
    let parent = staging.parent().ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "durable staging has no parent")
    })?;
    let parent = if parent.as_os_str().is_empty() {
        Path::new(".")
    } else {
        parent
    }
    .canonicalize()?;
    let staging_name = staging.file_name().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "durable staging has no file name",
        )
    })?;
    let destination_name = destination.file_name().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            "durable destination has no file name",
        )
    })?;
    let staging = parent.join(staging_name);
    let destination = parent.join(destination_name);
    // Preserve the original publication API's bound without allocating a
    // second pair of native buffers. The existing helper owns the Win32 call.
    validate_windows_path(&staging)?;
    validate_windows_path(&destination)?;
    crate::replace_synced_file(&staging, &destination)
}

#[cfg(windows)]
fn validate_windows_path(path: &Path) -> io::Result<()> {
    use std::os::windows::ffi::OsStrExt;

    for (index, unit) in path.as_os_str().encode_wide().enumerate() {
        if unit == 0 || index >= 32_766 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "durable path contains NUL or exceeds the Windows path limit",
            ));
        }
    }
    Ok(())
}

#[cfg(not(any(unix, windows)))]
fn publish_same_directory(_staging: &Path, _destination: &Path) -> io::Result<()> {
    Err(io::Error::new(
        io::ErrorKind::Unsupported,
        "durable publication is unsupported on this platform",
    ))
}

#[cfg(test)]
#[path = "durable_publish_tests.rs"]
mod tests;
