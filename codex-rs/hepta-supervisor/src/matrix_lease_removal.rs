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
    unlinked: bool,
}

impl MatrixProcessLeaseRemoval {
    pub(crate) fn new(path: &Path, expected: &MatrixProcessLease) -> Self {
        Self {
            path: path.to_path_buf(),
            expected: expected.clone(),
            unlinked: false,
        }
    }

    pub(crate) fn finish(
        &mut self,
        path: &Path,
        expected: &MatrixProcessLease,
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
        if self.unlinked {
            // Reappearance, even of the same identity, is not this witness's
            // unlink and cannot authorize another removal.
            if actual.is_some() {
                return Err(SupervisorError::CorruptLease(
                    "Matrix process lease reappeared during exit finalization".to_string(),
                ));
            }
        } else {
            let actual = actual.ok_or_else(|| {
                SupervisorError::CorruptLease("active Matrix process lease is missing".to_string())
            })?;
            if actual != self.expected {
                return Err(SupervisorError::CorruptLease(
                    "active Matrix process lease identity changed".to_string(),
                ));
            }
            std::fs::remove_file(path)?;
            // A failed directory sync cannot erase this exact successful unlink.
            self.unlinked = true;
        }
        sync_directory(parent, "matrix_process_lease")
    }
}
