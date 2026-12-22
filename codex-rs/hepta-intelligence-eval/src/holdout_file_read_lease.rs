//! Explicit read capabilities share one existing managed lock reservation.
//! Passive descriptor aliases are not capabilities and never extend its lifetime.

use super::unix::Lease;
use std::fs::File;
use std::fs::Metadata;
use std::fs::TryLockError;
use std::io;
use std::os::unix::fs::FileExt;
use std::sync::Arc;

struct LeaseLifetime {
    // The duplicate shares the original open file description. It is used only
    // for positional reads and the existing final release operation.
    file: File,
    lease: Lease,
}

impl Drop for LeaseLifetime {
    fn drop(&mut self) {
        // Preserve current process ownership checks and failure quarantine.
        self.lease.release(&self.file);
    }
}

pub(super) struct ManagedLease {
    lifetime: Arc<LeaseLifetime>,
}

impl ManagedLease {
    pub(super) fn acquire(file: &File) -> Result<Self, TryLockError> {
        // A duplicate failure occurs before acquiring any managed reservation.
        let retained = file.try_clone().map_err(TryLockError::Error)?;
        let lease = Lease::acquire(file)?;
        Ok(Self {
            lifetime: Arc::new(LeaseLifetime {
                file: retained,
                lease,
            }),
        })
    }

    pub(super) fn belongs_to_current_process(&self) -> bool {
        self.lifetime.lease.belongs_to_current_process()
    }

    pub(super) fn check_process(&self) -> io::Result<()> {
        self.lifetime.lease.check_process()
    }

    pub(super) fn reader(&self) -> io::Result<HoldoutFileReadLease> {
        self.check_process()?;
        Ok(HoldoutFileReadLease {
            lifetime: Arc::clone(&self.lifetime),
        })
    }
}

/// A read-only capability to the same owner reservation, not another writer.
/// The underlying File and its lock-management operations are never exposed.
pub(crate) struct HoldoutFileReadLease {
    lifetime: Arc<LeaseLifetime>,
}

impl HoldoutFileReadLease {
    pub(crate) fn check_process(&self) -> io::Result<()> {
        self.lifetime.lease.check_process()
    }

    pub(crate) fn metadata(&self) -> io::Result<Metadata> {
        self.check_process()?;
        self.lifetime.file.metadata()
    }

    pub(crate) fn read_exact_at(&self, buffer: &mut [u8], offset: u64) -> io::Result<()> {
        self.check_process()?;
        self.lifetime.file.read_exact_at(buffer, offset)
    }
}
