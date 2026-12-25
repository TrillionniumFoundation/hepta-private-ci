use std::collections::BTreeMap;
use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::os::unix::fs::MetadataExt;
use std::sync::Mutex;
use std::sync::atomic::AtomicU32;
use std::sync::atomic::Ordering;

// File locks belong to open file descriptions. Permit only one managed owner
// per inode even when a caller supplies another reference to that description.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct Identity(u64, u64);

struct Registry {
    leases: BTreeMap<Identity, u64>,
    next_nonce: u64,
}

impl Registry {
    const fn new() -> Self {
        Self {
            leases: BTreeMap::new(),
            next_nonce: 0,
        }
    }

    fn reserve(&mut self, identity: Identity, process_id: u32) -> Result<Lease, TryLockError> {
        if self.leases.contains_key(&identity) {
            return Err(TryLockError::WouldBlock);
        }
        let nonce = self
            .next_nonce
            .checked_add(1)
            .ok_or_else(|| TryLockError::Error(io::Error::other("holdout lock lease exhausted")))?;
        self.next_nonce = nonce;
        self.leases.insert(identity, nonce);
        Ok(Lease {
            identity,
            nonce,
            process_id,
        })
    }

    // Keeping a failed release registered quarantines this identity. Never
    // make a new owner eligible before the old OS lock is known released.
    fn release(&mut self, lease: &Lease, unlock: impl FnOnce() -> io::Result<()>) {
        if self.leases.get(&lease.identity) == Some(&lease.nonce) && unlock().is_ok() {
            self.leases.remove(&lease.identity);
        }
    }
}

static HELD: Mutex<Registry> = Mutex::new(Registry::new());
static ORIGIN: AtomicU32 = AtomicU32::new(0);

pub(super) struct Lease {
    identity: Identity,
    nonce: u64,
    process_id: u32,
}

impl Lease {
    pub(super) fn acquire(file: &File) -> Result<Self, TryLockError> {
        let process_id = std::process::id();
        // An inherited process must not try to lock a mutex held by a thread
        // that did not survive the fork. A fresh exec initializes its own state.
        check_origin(&ORIGIN, process_id).map_err(TryLockError::Error)?;
        let metadata = file.metadata().map_err(TryLockError::Error)?;
        let identity = Identity(metadata.dev(), metadata.ino());
        let mut held = HELD
            .lock()
            .map_err(|_| TryLockError::Error(io::Error::other("holdout lock registry poisoned")))?;
        let lease = held.reserve(identity, process_id)?;
        if let Err(error) = file.try_lock() {
            held.leases.remove(&identity);
            return Err(error);
        }
        Ok(lease)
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

fn release_registered(held: &Mutex<Registry>, file: &File, lease: &Lease) {
    // Reject an inherited lease before touching a possibly inherited mutex.
    if lease.check_process().is_ok()
        && let Ok(mut held) = held.lock()
    {
        release_reservation(&mut held, lease, || file.unlock());
    }
}

fn release_reservation(
    held: &mut Registry,
    lease: &Lease,
    unlock: impl FnOnce() -> io::Result<()>,
) {
    held.release(lease, unlock);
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

#[cfg(test)]
#[path = "holdout_file_lock_registry_tests.rs"]
mod source16d_registry_tests;
