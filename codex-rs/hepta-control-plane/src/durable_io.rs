//! Synchronize owner-held files at their existing acknowledgement points.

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
