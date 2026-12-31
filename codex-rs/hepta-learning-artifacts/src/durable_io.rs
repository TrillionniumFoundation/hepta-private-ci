//! Synchronize owner-held files through the selected descriptor implementation.
//! Publication order, handle lifetime and recovery remain with each caller.

use std::fs::File;
use std::io;

pub(crate) fn sync_all(file: &File) -> io::Result<()> {
    #[cfg(feature = "hia-native")]
    {
        codex_utils_hia_native::fd_sync::sync_all(file)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        file.sync_all()
    }
}
