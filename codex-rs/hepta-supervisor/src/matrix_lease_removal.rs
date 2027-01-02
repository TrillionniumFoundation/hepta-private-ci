//! Exact in-memory witness for retrying one observed Matrix exit's cleanup.

use std::path::Path;
use std::path::PathBuf;

use crate::SupervisorError;

use super::MatrixProcessLease;
use super::read_matrix_lease;
use super::sync_directory;

pub(crate) struct MatrixProcessLeaseRemoval {
    path: PathBuf,
    expected: MatrixProcessLease,
    absence_established: bool,
    allow_initial_absence: bool,
}

impl MatrixProcessLeaseRemoval {
    pub(crate) fn new(path: &Path, expected: &MatrixProcessLease) -> Self {
        Self {
            path: path.to_path_buf(),
            expected: expected.clone(),
            absence_established: false,
            allow_initial_absence: false,
        }
    }

    /// The caller retained this exact process after its lease publication failed.
    /// The final path may be absent, or may contain the exact lease if directory
    /// sync failed after publication. A foreign or reappearing lease is refused.
    pub(crate) fn after_failed_publication(path: &Path, expected: &MatrixProcessLease) -> Self {
        Self {
            allow_initial_absence: true,
            ..Self::new(path, expected)
        }
    }

    /// Source callers name the same exact failed-publication owner witness.
    pub(crate) fn for_failed_publication(path: &Path, expected: &MatrixProcessLease) -> Self {
        Self::after_failed_publication(path, expected)
    }

    pub(crate) fn finish(
        &mut self,
        path: &Path,
        expected: &MatrixProcessLease,
    ) -> Result<(), SupervisorError> {
        self.finish_with(path, expected, |parent| {
            sync_directory(parent, "matrix_process_lease")
        })
    }

    fn finish_with(
        &mut self,
        path: &Path,
        expected: &MatrixProcessLease,
        sync: impl FnOnce(&Path) -> Result<(), SupervisorError>,
    ) -> Result<(), SupervisorError> {
        if path != self.path.as_path() || expected != &self.expected {
            return Err(SupervisorError::CorruptLease(
                "Matrix exit lease removal does not match the owned process and path".to_string(),
            ));
        }
        let parent = path.parent().ok_or_else(|| {
            SupervisorError::CorruptLease("Matrix lease path has no parent".to_string())
        })?;
        let actual = read_matrix_lease(path)?;
        if self.absence_established {
            // Reappearance, even of the same identity, cannot authorize another
            // removal after this witness observed or established absence.
            if actual.is_some() {
                return Err(SupervisorError::CorruptLease(
                    "Matrix process lease reappeared during exit finalization".to_string(),
                ));
            }
        } else {
            match actual {
                Some(actual) => {
                    if actual != self.expected {
                        return Err(SupervisorError::CorruptLease(
                            "active Matrix process lease identity changed".to_string(),
                        ));
                    }
                    std::fs::remove_file(path)?;
                }
                None if self.allow_initial_absence => {}
                None => {
                    return Err(SupervisorError::CorruptLease(
                        "active Matrix process lease is missing".to_string(),
                    ));
                }
            }
            // A failed directory sync cannot erase an exact unlink or the
            // initial absence admitted for this process's failed publication.
            self.absence_established = true;
        }
        sync(parent)
    }
}

#[cfg(test)]
#[path = "matrix_lease_removal_tests.rs"]
mod tests;
