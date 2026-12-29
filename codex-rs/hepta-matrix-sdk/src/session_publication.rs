//! Same-directory publication for the private Matrix session owner.

use std::io;
use std::path::Path;

/// Publish a closed, already-synchronized staging file in its current directory.
///
/// The session owner retains responsibility for permissions, identity, and
/// authorization. Unix synchronizes the parent after rename; Windows uses the
/// existing write-through replacement primitive without a copy fallback.
/// An error may occur after replacement, so it cannot prove that the previous
/// destination survived or be acknowledged as a durable commit.
pub(super) fn publish_synced_file(staging: &Path, destination: &Path) -> io::Result<()> {
    let parent = staging.parent().ok_or_else(|| {
        io::Error::new(io::ErrorKind::InvalidInput, "durable staging has no parent")
    })?;
    if destination.parent() != Some(parent) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "durable replacement must remain in the staging directory",
        ));
    }

    #[cfg(unix)]
    {
        std::fs::rename(staging, destination)?;
        let parent = if parent.as_os_str().is_empty() {
            Path::new(".")
        } else {
            parent
        };
        std::fs::File::open(parent)?.sync_all()
    }
    #[cfg(windows)]
    {
        codex_utils_path::replace_synced_file(staging, destination)
    }
    #[cfg(not(any(unix, windows)))]
    {
        Err(io::Error::new(
            io::ErrorKind::Unsupported,
            "durable publication is unsupported on this platform",
        ))
    }
}

#[cfg(test)]
#[path = "session_publication_tests.rs"]
mod tests;
