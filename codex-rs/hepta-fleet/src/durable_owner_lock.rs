//! The sole owner token covers generation, permanent indexes, and durable head.

use super::BoundFile;
use super::DURABLE_FLEET_LOCK;
use super::DurableFleetError;
use super::PrivateDirectory;
use std::path::Path;

pub(in crate::durable_owner) struct OwnerLock {
    directory: PrivateDirectory,
    file: BoundFile,
    owner_pid: u32,
}

impl OwnerLock {
    pub(super) fn create(directory: &PrivateDirectory) -> Result<Self, DurableFleetError> {
        let file = directory.create_file(DURABLE_FLEET_LOCK)?;
        file.file.lock()?;
        file.sync()?;
        directory.sync()?;
        Self::locked(directory, file)
    }

    pub(super) fn acquire(directory: &PrivateDirectory) -> Result<Self, DurableFleetError> {
        let file = directory.open_lock(DURABLE_FLEET_LOCK)?;
        file.file.lock()?;
        Self::locked(directory, file)
    }

    pub(super) fn try_acquire(directory: &PrivateDirectory) -> Result<Self, DurableFleetError> {
        let file = directory.open_lock(DURABLE_FLEET_LOCK)?;
        match file.file.try_lock() {
            Ok(()) => Self::locked(directory, file),
            Err(std::fs::TryLockError::WouldBlock) => Err(DurableFleetError::OwnerBusy),
            Err(std::fs::TryLockError::Error(error)) => Err(error.into()),
        }
    }

    fn locked(directory: &PrivateDirectory, file: BoundFile) -> Result<Self, DurableFleetError> {
        // The dentry may have changed while a blocking lock acquisition waited.
        directory.check()?;
        file.check()?;
        Ok(Self {
            directory: directory.clone(),
            file,
            owner_pid: std::process::id(),
        })
    }

    pub(super) fn check_root(&self, root: &Path) -> Result<(), DurableFleetError> {
        if self.directory.path() != root || self.owner_pid != std::process::id() {
            return Err(DurableFleetError::InvalidPath);
        }
        self.directory.check()?;
        self.file.check()?;
        Ok(())
    }
}

impl Drop for OwnerLock {
    fn drop(&mut self) {
        // Do not let an inherited guard unlock the parent's critical section.
        // An explicit release also bounds a still-open duplicated description.
        if self.owner_pid == std::process::id() {
            let _ = self.file.file.unlock();
        }
    }
}
