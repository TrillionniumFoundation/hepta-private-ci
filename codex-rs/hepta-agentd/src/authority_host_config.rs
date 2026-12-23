//! Original Root-only bounded configuration reader.
use std::fs::OpenOptions;
use std::io;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

use codex_hepta_contracts::RootAuthorityDirectory;

pub(super) fn read_root_json<T: serde::de::DeserializeOwned>(path: &Path) -> io::Result<T> {
    RootAuthorityDirectory::open(
        path.parent()
            .ok_or_else(|| io::Error::other("missing parent"))?,
    )
    .map_err(io::Error::other)?;
    let mut file = OpenOptions::new()
        .read(true)
        // Validate the opened descriptor below without first blocking on a
        // substituted FIFO. Async callers cannot time out a synchronous open.
        .custom_flags(libc::O_NOFOLLOW | libc::O_CLOEXEC | libc::O_NONBLOCK)
        .open(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.uid() != 0
        || metadata.mode() & 0o777 != 0o600
        || metadata.nlink() != 1
    {
        return Err(io::Error::other(
            "configuration must be root0600 regular single-link file",
        ));
    }
    let mut bytes = Vec::new();
    file.by_ref().take(65_537).read_to_end(&mut bytes)?;
    if bytes.is_empty() || bytes.len() > 65_536 {
        return Err(io::Error::other("configuration too large"));
    }
    serde_json::from_slice(&bytes).map_err(io::Error::other)
}
