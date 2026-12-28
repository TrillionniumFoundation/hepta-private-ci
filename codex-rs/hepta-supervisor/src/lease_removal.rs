//! An in-memory witness for retrying one owned, observed-exit lease removal.
//! It is not reconstructible from an absent file and grants no process authority.

use std::path::Path;
use std::path::PathBuf;

use crate::SupervisorError;

use super::ProcessLease;
use super::lease_path;
use super::read_lease;
use super::sync_directory;

/// Kept by the existing per-Agent slot until exit finalization completes.
/// Normal cleanup requires this object's successful unlink before an absent retry.
pub(crate) struct ProcessLeaseRemoval {
    run_root: PathBuf,
    expected: ProcessLease,
    unlinked: bool,
    failed_launch: bool,
    initial_absence: InitialAbsence,
}

#[derive(Clone, Copy)]
enum InitialAbsence {
    Reject,
    FailedPublication,
    DurableExit,
}

impl ProcessLeaseRemoval {
    pub(crate) fn new(run_root: &Path, expected: &ProcessLease) -> Self {
        Self {
            run_root: run_root.to_path_buf(),
            expected: expected.clone(),
            unlinked: false,
            failed_launch: false,
            initial_absence: InitialAbsence::Reject,
        }
    }

    /// Only the owner of a failed lease publication may accept initial absence.
    /// This witness remains in the same slot until that exact child exits.
    pub(crate) fn for_failed_publication(run_root: &Path, expected: &ProcessLease) -> Self {
        Self {
            failed_launch: true,
            initial_absence: InitialAbsence::FailedPublication,
            ..Self::new(run_root, expected)
        }
    }

    pub(crate) fn is_unpublished_launch(&self) -> bool {
        self.failed_launch
    }

    /// This exact lease has a validated durable exit observation.
    pub(crate) fn for_observed_exit(run_root: &Path, expected: &ProcessLease) -> Self {
        Self {
            initial_absence: InitialAbsence::DurableExit,
            ..Self::new(run_root, expected)
        }
    }
    /// The lease was published but its launch witness was not acknowledged.
    /// Lifecycle cleanup is required; unexplained lease absence is still refused.
    #[cfg(any(not(unix), test))]
    pub(crate) fn for_unacknowledged_launch(run_root: &Path, expected: &ProcessLease) -> Self {
        Self {
            failed_launch: true,
            ..Self::new(run_root, expected)
        }
    }
    pub(crate) fn absence_is_owned(&self) -> bool {
        self.unlinked || !matches!(self.initial_absence, InitialAbsence::Reject)
    }
    /// Never forget a previous unlink when confirming its durable exit.
    pub(crate) fn remember_durable_exit(&mut self) {
        self.initial_absence = InitialAbsence::DurableExit;
    }
    pub(crate) fn finish(
        &mut self,
        run_root: &Path,
        expected: &ProcessLease,
    ) -> Result<(), SupervisorError> {
        self.finish_with(run_root, expected, |path| {
            sync_directory(path, "process_lease")
        })
    }

    fn finish_with(
        &mut self,
        run_root: &Path,
        expected: &ProcessLease,
        sync: impl FnOnce(&Path) -> Result<(), SupervisorError>,
    ) -> Result<(), SupervisorError> {
        if run_root != self.run_root.as_path() || expected != &self.expected {
            return Err(SupervisorError::CorruptLease(
                "exit lease removal does not match the owned process and root".to_string(),
            ));
        }
        let actual = read_lease(run_root)?;
        if self.unlinked {
            // Even the same identity reappearing indicates restoration or a
            // competing writer, not permission to unlink that file again.
            if actual.is_some() {
                return Err(SupervisorError::CorruptLease(
                    "process lease reappeared during exit finalization".to_string(),
                ));
            }
        } else {
            match actual {
                Some(actual) => {
                    if actual != self.expected {
                        return Err(SupervisorError::CorruptLease(
                            "active process lease identity changed".to_string(),
                        ));
                    }
                    std::fs::remove_file(lease_path(run_root))?;
                }
                None if self.absence_is_owned() => {}
                None => {
                    return Err(SupervisorError::CorruptLease(
                        "active process lease is missing".to_string(),
                    ));
                }
            }
            // Retain both a successful unlink and an owned failed-publication
            // absence across sync failure. Neither permits a reappearing lease.
            self.unlinked = true;
        }
        // Re-sync on every retry, including after a later lifecycle CAS error.
        // Never report a failed durability boundary as acknowledged.
        sync(run_root)
    }
}

#[cfg(test)]
#[path = "lease_removal_tests.rs"]
mod tests;
