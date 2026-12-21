//! Owns same-parent staging, publication, and rollback for imported memory.

use std::fmt;
use std::fs;
use std::io;
use std::path::Path;
use tempfile::TempDir;

/// File operations used by the publication transaction.
///
/// Implementations operate only on the supplied target or this transaction's
/// owned staging paths. The normal implementation delegates to the filesystem;
/// private filesystem fixtures can return a specific ordinary I/O failure.
pub(super) trait Operations {
    fn write(&mut self, path: &Path, contents: &[u8]) -> io::Result<()> {
        fs::write(path, contents)
    }

    fn rename(&mut self, from: &Path, to: &Path) -> io::Result<()> {
        fs::rename(from, to)
    }

    fn remove_owned(&mut self, path: &Path) -> io::Result<()> {
        fs::remove_dir_all(path)
    }
}

pub(super) struct FileOperations;

impl Operations for FileOperations {}

#[derive(Debug)]
pub(super) struct SyncFailure {
    pub(super) error: io::Error,
    pub(super) workspace_changed: bool,
    pub(super) target_synchronized: bool,
    details: Vec<String>,
}

impl From<io::Error> for SyncFailure {
    fn from(error: io::Error) -> Self {
        Self {
            error,
            workspace_changed: false,
            target_synchronized: false,
            details: Vec::new(),
        }
    }
}

impl fmt::Display for SyncFailure {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{}", self.error)?;
        for detail in &self.details {
            write!(formatter, "; {detail}")?;
        }
        Ok(())
    }
}

impl std::error::Error for SyncFailure {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.error)
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum TargetState {
    Unchanged,
    Changed,
    Synchronized,
}

fn exists(path: &Path) -> io::Result<bool> {
    match fs::symlink_metadata(path) {
        Ok(_) => Ok(true),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(error),
    }
}

fn staging_directory(target: &Path) -> io::Result<TempDir> {
    let parent = target.parent().ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidInput,
            format!("memory target has no parent: {}", target.display()),
        )
    })?;
    fs::create_dir_all(parent)?;
    tempfile::Builder::new()
        .prefix(".memory-import-")
        .tempdir_in(parent)
}

fn finish(
    staging: TempDir,
    operation: io::Result<()>,
    target_state: TargetState,
    operations: &mut impl Operations,
) -> Result<bool, SyncFailure> {
    let staging_path = staging.keep();
    let cleanup = operations.remove_owned(&staging_path);
    let workspace_changed = target_state != TargetState::Unchanged;
    let target_synchronized = target_state == TargetState::Synchronized;
    match (operation, cleanup) {
        (Ok(()), Ok(())) => Ok(target_synchronized),
        (Err(error), Ok(())) => Err(SyncFailure {
            error,
            workspace_changed,
            target_synchronized,
            details: Vec::new(),
        }),
        (operation, Err(cleanup_error)) => {
            let detail = format!(
                "staging cleanup failed at {}: {cleanup_error}",
                staging_path.display(),
            );
            Err(SyncFailure {
                error: operation.err().unwrap_or(cleanup_error),
                // Partial staging or previous resources may still remain.
                workspace_changed: true,
                target_synchronized,
                details: vec![detail],
            })
        }
    }
}

fn retain_failed(staging: TempDir, error: io::Error, detail: String) -> SyncFailure {
    let retained_path = staging.keep();
    SyncFailure {
        error,
        workspace_changed: true,
        target_synchronized: false,
        details: vec![
            detail,
            format!("staging retained at {}", retained_path.display()),
        ],
    }
}

fn rollback(
    staging: TempDir,
    target: &Path,
    previous: &Path,
    error: io::Error,
    operations: &mut impl Operations,
) -> Result<bool, SyncFailure> {
    let result = match exists(target) {
        Ok(false) => operations.rename(previous, target),
        Ok(true) => Err(io::Error::new(
            io::ErrorKind::AlreadyExists,
            format!("rollback target is occupied: {}", target.display()),
        )),
        Err(rollback_error) => Err(rollback_error),
    };
    match result {
        Ok(()) => finish(staging, Err(error), TargetState::Unchanged, operations),
        Err(rollback_error) => Err(retain_failed(
            staging,
            error,
            format!(
                "rollback failed: {rollback_error}; recovery paths are {} and {}",
                target.display(),
                previous.display(),
            ),
        )),
    }
}

fn failed_previous_move(
    staging: TempDir,
    target: &Path,
    previous: &Path,
    error: io::Error,
    operations: &mut impl Operations,
) -> Result<bool, SyncFailure> {
    // Do not delete a saved target merely because a move reported an error.
    match exists(previous) {
        Ok(true) => rollback(staging, target, previous, error, operations),
        Ok(false) => match exists(target) {
            Ok(true) => finish(staging, Err(error), TargetState::Unchanged, operations),
            Ok(false) => Err(retain_failed(
                staging,
                error,
                format!(
                    "both recovery paths are absent: {} and {}",
                    target.display(),
                    previous.display()
                ),
            )),
            Err(inspect_error) => Err(retain_failed(
                staging,
                error,
                format!(
                    "could not inspect target {}: {inspect_error}",
                    target.display()
                ),
            )),
        },
        Err(inspect_error) => Err(retain_failed(
            staging,
            error,
            format!(
                "could not inspect previous target {}: {inspect_error}",
                previous.display()
            ),
        )),
    }
}

/// Prepares a complete replacement before moving the old target.
///
/// The two renames are not a cross-platform atomic directory transaction. A
/// failed publication restores the previous target when that path is absent.
/// If restoration fails, its only saved copy is kept at the reported path.
pub(super) fn replace<O: Operations>(
    target: &Path,
    prepare: impl FnOnce(&Path, &mut O) -> io::Result<()>,
    operations: &mut O,
) -> Result<bool, SyncFailure> {
    let mut staging = staging_directory(target)?;
    let prepared = staging.path().join("prepared");
    let previous = staging.path().join("previous");
    if let Err(error) = prepare(&prepared, operations) {
        return finish(staging, Err(error), TargetState::Unchanged, operations);
    }
    let had_previous = match exists(target) {
        Ok(value) => value,
        Err(error) => {
            return finish(staging, Err(error), TargetState::Unchanged, operations);
        }
    };

    // From this point an unwind must never recursively delete the saved target.
    // All handled paths explicitly clean up or retain this owned directory.
    staging.disable_cleanup(true);
    if had_previous && let Err(error) = operations.rename(target, &previous) {
        return failed_previous_move(staging, target, &previous, error, operations);
    }
    if let Err(error) = operations.rename(&prepared, target) {
        if had_previous {
            return rollback(staging, target, &previous, error, operations);
        }
        let target_state = match exists(target) {
            Ok(false) => TargetState::Unchanged,
            Ok(true) | Err(_) => TargetState::Changed,
        };
        return finish(staging, Err(error), target_state, operations);
    }
    finish(staging, Ok(()), TargetState::Synchronized, operations)
}

/// Removes a selected target from the published namespace before cleanup.
///
/// A cleanup error still reports a synchronized removal and a changed
/// workspace. Remaining owned cleanup data is not silently retried.
pub(super) fn remove(target: &Path, operations: &mut impl Operations) -> Result<bool, SyncFailure> {
    if !exists(target)? {
        return Ok(false);
    }
    let mut staging = staging_directory(target)?;
    let previous = staging.path().join("previous");
    staging.disable_cleanup(true);
    if let Err(error) = operations.rename(target, &previous) {
        return failed_previous_move(staging, target, &previous, error, operations);
    }
    finish(staging, Ok(()), TargetState::Synchronized, operations)
}
