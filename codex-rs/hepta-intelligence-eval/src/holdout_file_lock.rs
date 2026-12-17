use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::ops::Deref;
use std::ops::DerefMut;

#[cfg(unix)]
#[path = "holdout_file_lock_unix.rs"]
mod unix;

pub(crate) struct HoldoutFileLock {
    file: File,
    #[cfg(unix)]
    lease: unix::Lease,
}

impl HoldoutFileLock {
    pub(crate) fn acquire(file: File) -> Result<Self, TryLockError> {
        #[cfg(unix)]
        let lease = unix::Lease::acquire(&file)?;
        #[cfg(not(unix))]
        file.try_lock()?;
        Ok(Self {
            file,
            #[cfg(unix)]
            lease,
        })
    }

    pub(crate) fn belongs_to_current_process(&self) -> bool {
        #[cfg(unix)]
        {
            self.lease.belongs_to_current_process()
        }
        #[cfg(not(unix))]
        {
            true
        }
    }

    pub(crate) fn check_process(&self) -> io::Result<()> {
        #[cfg(unix)]
        self.lease.check_process()?;
        Ok(())
    }
}

impl Deref for HoldoutFileLock {
    type Target = File;

    fn deref(&self) -> &File {
        &self.file
    }
}

impl DerefMut for HoldoutFileLock {
    fn deref_mut(&mut self) -> &mut File {
        &mut self.file
    }
}

impl Drop for HoldoutFileLock {
    fn drop(&mut self) {
        #[cfg(unix)]
        self.lease.release(&self.file);
        #[cfg(not(unix))]
        let _ = self.file.unlock();
    }
}

#[cfg(all(test, unix))]
#[path = "holdout_file_lock_tests.rs"]
mod tests;
