use std::collections::BTreeSet;
use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::os::unix::fs::MetadataExt;
use std::sync::Mutex;
use std::sync::atomic::AtomicU32;
use std::sync::atomic::Ordering;

// File locks belong to open file descriptions. Permit only one managed owner
// per inode even when a caller supplies another reference to that description.
type FileIdentity = (u64, u64);
static HELD: Mutex<BTreeSet<FileIdentity>> = Mutex::new(BTreeSet::new());
static ORIGIN: AtomicU32 = AtomicU32::new(0);

pub(super) struct Lease {
    identity: FileIdentity,
    process_id: u32,
}

impl Lease {
    pub(super) fn acquire(file: &File) -> Result<Self, TryLockError> {
        let process_id = std::process::id();
        // An inherited process must not try to lock a mutex held by a thread
        // that did not survive the fork. A fresh exec initializes its own state.
        check_origin(&ORIGIN, process_id).map_err(TryLockError::Error)?;
        let metadata = file.metadata().map_err(TryLockError::Error)?;
        let identity = (metadata.dev(), metadata.ino());
        let mut held = HELD
            .lock()
            .map_err(|_| TryLockError::Error(io::Error::other("holdout lock registry poisoned")))?;
        if !held.insert(identity) {
            return Err(TryLockError::WouldBlock);
        }
        if let Err(error) = file.try_lock() {
            held.remove(&identity);
            return Err(error);
        }
        Ok(Self {
            identity,
            process_id,
        })
    }

    pub(super) fn belongs_to_current_process(&self) -> bool {
        self.process_id == std::process::id()
    }

    pub(super) fn check_process(&self) -> io::Result<()> {
        if !self.belongs_to_current_process() {
            return Err(inherited_owner());
        }
        Ok(())
    }

    pub(super) fn release(&self, file: &File) {
        // Keep the reservation when ownership cannot be confirmed or the OS
        // lock cannot be released. A new owner must not assume it is free.
        release_registered(&HELD, file, self);
    }
}

fn check_origin(origin: &AtomicU32, process_id: u32) -> io::Result<()> {
    if let Err(owner) = origin.compare_exchange(0, process_id, Ordering::Relaxed, Ordering::Relaxed)
        && owner != process_id
    {
        return Err(inherited_owner());
    }
    Ok(())
}

fn release_registered(held: &Mutex<BTreeSet<FileIdentity>>, file: &File, lease: &Lease) {
    // Reject an inherited lease before touching a possibly inherited mutex.
    if lease.check_process().is_ok()
        && let Ok(mut held) = held.lock()
    {
        release_reservation(&mut held, lease.identity, || file.unlock());
    }
}

fn release_reservation(
    held: &mut BTreeSet<FileIdentity>,
    identity: FileIdentity,
    unlock: impl FnOnce() -> io::Result<()>,
) {
    if held.contains(&identity) && unlock().is_ok() {
        held.remove(&identity);
    }
}

fn inherited_owner() -> io::Error {
    io::Error::new(
        io::ErrorKind::Unsupported,
        "holdout lock owner belongs to a different process",
    )
}

#[cfg(test)]
#[path = "holdout_file_lock_unix_tests.rs"]
mod tests;
