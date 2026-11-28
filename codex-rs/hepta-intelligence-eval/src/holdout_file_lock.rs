use std::fs::File;
use std::fs::TryLockError;
use std::ops::Deref;
use std::ops::DerefMut;

pub(crate) struct HoldoutFileLock(File);

impl HoldoutFileLock {
    pub(crate) fn acquire(file: File) -> Result<Self, TryLockError> {
        file.try_lock()?;
        Ok(Self(file))
    }
}

impl Deref for HoldoutFileLock {
    type Target = File;

    fn deref(&self) -> &File {
        &self.0
    }
}

impl DerefMut for HoldoutFileLock {
    fn deref_mut(&mut self) -> &mut File {
        &mut self.0
    }
}

impl Drop for HoldoutFileLock {
    fn drop(&mut self) {
        // A fork can retain the open file description briefly after its owner
        // closes the handle. Release the lock at the end of the owner's scope.
        let _ = self.0.unlock();
    }
}
