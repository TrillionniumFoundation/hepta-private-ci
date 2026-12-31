//! Own an acquired lock immediately, including constructor/recovery failures.
//! Cloned or inherited application handles remain unsupported; normal owner
//! exit releases this open description without weakening contender exclusion.

use std::fs::File;
use std::fs::TryLockError;
use std::ops::Deref;
use std::ops::DerefMut;

use crate::DurableLedgerError;

pub(crate) struct LockedFile(File);

impl LockedFile {
    pub(crate) fn acquire(file: File) -> Result<Self, DurableLedgerError> {
        if !file.metadata()?.is_file() {
            return Err(DurableLedgerError::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(DurableLedgerError::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }

    #[cfg(any(test, feature = "qualification-legacy-write"))]
    pub(crate) fn bytes_for_test(&self) -> std::io::Result<Vec<u8>> {
        use std::io::Read;
        use std::io::Seek;
        use std::io::SeekFrom;

        // Windows can prohibit reads through a separately opened handle while
        // this lock is held. Read from the owner without changing its cursor.
        let mut file = &self.0;
        let offset = file.stream_position()?;
        file.seek(SeekFrom::Start(0))?;
        let mut bytes = Vec::new();
        let result = file.read_to_end(&mut bytes);
        file.seek(SeekFrom::Start(offset))?;
        result.map(|_| bytes)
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
