//! Transfer and synchronize durable bytes through the selected descriptor implementation.
//! The caller retains its file, lock, synchronization and publication ordering.

use std::fs::File;
use std::io;
#[cfg(not(feature = "hia-native"))]
use std::io::Read;
#[cfg(not(feature = "hia-native"))]
use std::io::Write;

pub(crate) fn write_all(file: &mut File, contents: &[u8]) -> io::Result<()> {
    #[cfg(feature = "hia-native")]
    {
        codex_utils_hia_native::fd_transfer::write_all(file, contents)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        file.write_all(contents)
    }
}

pub(crate) fn read_exact(file: &mut File, contents: &mut [u8]) -> io::Result<()> {
    #[cfg(feature = "hia-native")]
    {
        codex_utils_hia_native::fd_transfer::read_exact(file, contents)
    }
    #[cfg(not(feature = "hia-native"))]
    {
        file.read_exact(contents)
    }
}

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
