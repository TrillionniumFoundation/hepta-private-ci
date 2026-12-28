//! Directory synchronization for the host-owned snapshot namespace.
//!
//! The caller still protects parent traversal and holds its writer lease. A
//! successful open is not a publication acknowledgment: the actual directory
//! flush must succeed before the snapshot owner can report a durable result.

use std::fs::OpenOptions;
use std::io;
use std::path::Path;

pub(crate) fn sync_parent(path: &Path) -> io::Result<()> {
    let parent = path
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    sync_directory(parent)
}

/// Flush the admitted directory through the same platform-native handle.
pub(crate) fn sync_directory(path: &Path) -> io::Result<()> {
    // Match the current Unix host primitive at every directory synchronization.
    // Opening a symlink and checking its referent would lose this path refusal.
    #[cfg(unix)]
    if !std::fs::symlink_metadata(path)?.is_dir() {
        return Err(io::Error::new(
            io::ErrorKind::NotADirectory,
            "snapshot parent is not a real directory",
        ));
    }
    let mut options = OpenOptions::new();
    options.read(true);
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;

        // CreateFile needs BACKUP_SEMANTICS to open a directory, and
        // FlushFileBuffers requires a handle opened with write access.
        // OPEN_REPARSE_POINT keeps the final parent component inspectable.
        const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
        const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
        options
            .write(true)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT);
    }
    let directory = options.open(path)?;
    let metadata = directory.metadata()?;
    if !metadata.is_dir() {
        return Err(io::Error::new(
            io::ErrorKind::NotADirectory,
            "snapshot parent is not a directory",
        ));
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;

        const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0000_0400;
        if metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "snapshot parent is a reparse point",
            ));
        }
    }
    directory.sync_all()
}
