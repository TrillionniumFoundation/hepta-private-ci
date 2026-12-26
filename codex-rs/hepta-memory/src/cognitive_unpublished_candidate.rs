//! Retained filesystem identity for one known, not-yet-published generation.
//!
//! The caller holds the exclusive owner fence and either created this candidate
//! in this attempt or obtained its exact locator from an authenticated retained
//! transition. This token is not current-cut or publication authority.

use std::fs::File;
use std::io;
use std::path::Path;
use std::path::PathBuf;

use super::valid_recovered_database_filename;

pub(super) struct UnpublishedRecoveryCandidate {
    root: PathBuf,
    path: PathBuf,
    directory: File,
    database: File,
}

#[derive(Clone, Copy)]
pub(super) enum ActiveDatabaseResolution<'a> {
    Strict,
    ExcludingUnpublished(&'a UnpublishedRecoveryCandidate),
}

impl UnpublishedRecoveryCandidate {
    pub(super) fn retain(root: &Path, path: &Path) -> io::Result<Self> {
        if path.parent() != Some(root)
            || !path
                .file_name()
                .and_then(|name| name.to_str())
                .is_some_and(valid_recovered_database_filename)
        {
            return Err(io::Error::other(
                "unpublished candidate must be one generation in its private root",
            ));
        }
        let directory = open_directory(root)?;
        let database = open_database(&directory, path)?;
        let candidate = Self {
            root: root.to_path_buf(),
            path: path.to_path_buf(),
            directory,
            database,
        };
        candidate.revalidate(root)?;
        Ok(candidate)
    }

    pub(super) fn path(&self) -> &Path {
        &self.path
    }

    pub(super) fn revalidate(&self, root: &Path) -> io::Result<()> {
        if root != self.root {
            return Err(io::Error::other("unpublished candidate root changed"));
        }
        let directory = open_directory(root)?;
        let database = open_database(&self.directory, &self.path)?;
        if !same_file(&self.directory, &directory)? || !same_file(&self.database, &database)? {
            return Err(io::Error::other("unpublished candidate identity changed"));
        }
        Ok(())
    }
}

#[cfg(unix)]
fn open_directory(root: &Path) -> io::Result<File> {
    use std::os::unix::fs::MetadataExt;
    use std::os::unix::fs::OpenOptionsExt;

    if crate::cognitive_path::canonical_path_without_redirection(root)?.as_deref() != Some(root) {
        return Err(io::Error::other("unpublished candidate root is redirected"));
    }
    let directory = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_DIRECTORY)
        .open(root)?;
    let metadata = directory.metadata()?;
    if metadata.mode() & 0o7777 != 0o700 || metadata.uid() != rustix::process::geteuid().as_raw() {
        return Err(io::Error::other(
            "unpublished candidate root is not private",
        ));
    }
    Ok(directory)
}

#[cfg(unix)]
fn open_database(directory: &File, path: &Path) -> io::Result<File> {
    use std::os::unix::fs::MetadataExt;

    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    let name = path
        .file_name()
        .ok_or_else(|| io::Error::other("candidate name is missing"))?;
    let descriptor = rustix::fs::openat(
        directory,
        name,
        OFlags::RDONLY | OFlags::CLOEXEC | OFlags::NOFOLLOW | OFlags::NONBLOCK,
        Mode::empty(),
    )
    .map_err(io::Error::from)?;
    let file = File::from(descriptor);
    let metadata = file.metadata()?;
    if !metadata.is_file()
        || metadata.nlink() != 1
        || metadata.mode() & 0o7777 != 0o600
        || metadata.uid() != rustix::process::geteuid().as_raw()
    {
        return Err(io::Error::other(
            "unpublished candidate is not one private file",
        ));
    }
    Ok(file)
}

#[cfg(unix)]
fn same_file(left: &File, right: &File) -> io::Result<bool> {
    use std::os::unix::fs::MetadataExt;

    let left = left.metadata()?;
    let right = right.metadata()?;
    Ok((left.dev(), left.ino()) == (right.dev(), right.ino()))
}

#[cfg(windows)]
fn open_directory(root: &Path) -> io::Result<File> {
    codex_utils_path::open_existing_private_state_directory(root)
}

#[cfg(windows)]
fn open_database(directory: &File, path: &Path) -> io::Result<File> {
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| io::Error::other("candidate name is missing"))?;
    codex_utils_path::open_private_state_child(
        directory,
        name,
        codex_utils_path::PrivateFileAccess::Read,
    )
}

#[cfg(windows)]
fn same_file(left: &File, right: &File) -> io::Result<bool> {
    codex_utils_path::same_file_handles(left, right)
}

#[cfg(not(any(unix, windows)))]
fn open_directory(_root: &Path) -> io::Result<File> {
    Err(io::Error::other(
        "unpublished candidate identity is unsupported",
    ))
}

#[cfg(not(any(unix, windows)))]
fn open_database(_directory: &File, _path: &Path) -> io::Result<File> {
    Err(io::Error::other(
        "unpublished candidate identity is unsupported",
    ))
}

#[cfg(not(any(unix, windows)))]
fn same_file(_left: &File, _right: &File) -> io::Result<bool> {
    Err(io::Error::other(
        "unpublished candidate identity is unsupported",
    ))
}
