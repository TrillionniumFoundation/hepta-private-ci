//! Identity checks never open the database: closing an inspection descriptor
//! could release another SQLite namespace's process-scoped POSIX locks.

use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;

use sqlx::Error;

use super::refused;
use crate::cognitive_path::canonical_path_without_redirection;

#[derive(Clone, Debug, Eq, Hash, PartialEq)]
pub(super) struct Identity {
    #[cfg(unix)]
    device: u64,
    #[cfg(unix)]
    inode: u64,
    // The private native namespace is Linux-only. Other platforms retain the
    // canonical path interlock; they cannot use it to admit that namespace.
    #[cfg(not(unix))]
    path: PathBuf,
}

impl Identity {
    pub(super) fn inspect(path: &Path) -> Result<(Self, PathBuf), Error> {
        let canonical = canonical_path_without_redirection(path)?
            .ok_or_else(|| refused("database path redirects"))?;
        let metadata = std::fs::symlink_metadata(&canonical)?;
        if !metadata.is_file() {
            return Err(refused("database is not a regular file"));
        }
        #[cfg(unix)]
        let identity = {
            use std::os::unix::fs::MetadataExt;
            if metadata.nlink() != 1 {
                return Err(refused("database has hard-link aliases"));
            }
            Self {
                device: metadata.dev(),
                inode: metadata.ino(),
            }
        };
        #[cfg(not(unix))]
        let identity = Self {
            path: canonical.clone(),
        };
        Ok((identity, canonical))
    }

    pub(super) fn revalidate(&self, path: &Path) -> Result<(), Error> {
        let (actual, canonical) = Self::inspect(path)?;
        if actual != *self || canonical != path {
            return Err(refused("database identity changed"));
        }
        Ok(())
    }
}

pub(super) enum Fence {
    Admission,
    Activity,
}

pub(super) fn open_fence(database: &Path, fence: Fence) -> Result<File, Error> {
    let mut name = database
        .file_name()
        .ok_or_else(|| refused("database has no filename"))?
        .to_os_string();
    name.push(match fence {
        Fence::Admission => ".hia-admission.lock",
        Fence::Activity => ".hia-provider.lock",
    });
    let path = database.with_file_name(name);
    let mut options = OpenOptions::new();
    options.read(true).write(true).create(true).truncate(false);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options
            .mode(0o600)
            .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW);
    }
    let file = options.open(&path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() {
        return Err(refused("provider fence is not a regular file"));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let named = std::fs::symlink_metadata(path)?;
        if metadata.nlink() != 1
            || metadata.mode() & 0o7777 != 0o600
            || metadata.dev() != named.dev()
            || metadata.ino() != named.ino()
        {
            return Err(refused("provider fence identity is not private and stable"));
        }
    }
    Ok(file)
}
