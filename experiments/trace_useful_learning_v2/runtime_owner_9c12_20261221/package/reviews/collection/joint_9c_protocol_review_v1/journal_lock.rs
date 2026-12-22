//! Own an acquired lock immediately, including constructor/recovery failures.
//! Cloned or inherited application handles remain unsupported; normal owner
//! exit releases this open description without weakening contender exclusion.

use std::fs::File;
use std::fs::TryLockError;
use std::ops::Deref;
use std::ops::DerefMut;

use crate::JournalError;

pub(crate) struct LockedFile(File);

impl LockedFile {
    pub(crate) fn acquire(file: File) -> Result<Self, JournalError> {
        Self::lock(file, File::try_lock)
    }

    pub(crate) fn acquire_shared(file: File) -> Result<Self, JournalError> {
        Self::lock(file, File::try_lock_shared)
    }

    fn lock(
        file: File,
        try_lock: fn(&File) -> Result<(), TryLockError>,
    ) -> Result<Self, JournalError> {
        if !file.metadata()?.is_file() {
            return Err(JournalError::NotRegular);
        }
        match try_lock(&file) {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(JournalError::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}

impl Deref for LockedFile {
    type Target = File;
    fn deref(&self) -> &File {
        &self.0
    }
}

impl DerefMut for LockedFile {
    fn deref_mut(&mut self) -> &mut File {
        &mut self.0
    }
}

impl Drop for LockedFile {
    fn drop(&mut self) {
        // Never acknowledge durability here. Commit already synchronizes data.
        // File closure remains the fallback when this best-effort unlock fails.
        let _ = self.0.unlock();
    }
}

#[cfg(test)]
pub(crate) fn snapshot_bytes(file: &mut File) -> std::io::Result<Vec<u8>> {
    use std::io::Read;
    use std::io::Seek;
    use std::io::SeekFrom;

    // Windows does not let a second handle read the locked range.
    let position = file.stream_position()?;
    file.rewind()?;
    let mut bytes = Vec::new();
    let read = file.read_to_end(&mut bytes);
    let restore = file.seek(SeekFrom::Start(position));
    read?;
    restore?;
    Ok(bytes)
}
