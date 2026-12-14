//! Directory synchronization for definition and state snapshot persistence.
//!
//! Callers retain their exclusive host writer lease and protect all parent
//! paths. Synchronization errors propagate; this helper does not establish
//! a writer fence, authenticate a path's ancestors, or qualify a filesystem.

use std::io;
use std::path::Path;

/// Synchronize the directory through a handle opened for that platform.
/// Windows validates the final opened object before flushing the same handle.
pub(crate) fn sync_directory(path: &Path) -> io::Result<()> {
    #[cfg(windows)]
    {
        use std::fs::OpenOptions;
        use std::os::windows::fs::MetadataExt;
        use std::os::windows::fs::OpenOptionsExt;

        const FILE_FLAG_BACKUP_SEMANTICS: u32 = 0x0200_0000;
        const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000;
        const FILE_ATTRIBUTE_REPARSE_POINT: u32 = 0x0000_0400;

        let directory = OpenOptions::new()
            .read(/*read*/ true)
            .write(/*write*/ true)
            .custom_flags(FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT)
            .open(path)?;
        let metadata = directory.metadata()?;
        if !metadata.is_dir() || metadata.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0 {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "snapshot parent is not a non-reparse directory",
            ));
        }
        directory.sync_all()
    }
    #[cfg(not(windows))]
    {
        std::fs::File::open(path)?.sync_all()
    }
}
