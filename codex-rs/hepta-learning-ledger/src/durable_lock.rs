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

    #[cfg(feature = "qualification-state-observation")]
    pub(crate) fn bytes_for_qualification(&mut self) -> std::io::Result<Vec<u8>> {
        use std::io::Read;
        use std::io::Seek;
        use std::io::SeekFrom;

        const MAX_QUALIFICATION_BYTES: u64 = 8 * 1024 * 1024;
        let offset = self.0.stream_position()?;
        let result = (|| {
            self.0.seek(SeekFrom::Start(0))?;
            let mut bytes = Vec::new();
            (&mut self.0)
                .take(MAX_QUALIFICATION_BYTES + 1)
                .read_to_end(&mut bytes)?;
            if bytes.len() as u64 > MAX_QUALIFICATION_BYTES {
                return Err(std::io::Error::new(
                    std::io::ErrorKind::InvalidData,
                    "qualification observation exceeds its byte limit",
                ));
            }
            Ok(bytes)
        })();
        // Attempt restoration even if seeking or reading the snapshot failed.
        self.0.seek(SeekFrom::Start(offset))?;
        result
    }

    #[cfg(test)]
    pub(crate) fn bytes_for_test(&mut self) -> std::io::Result<Vec<u8>> {
        use std::io::Read;
        use std::io::Seek;
        use std::io::SeekFrom;

        // Windows can prohibit reads through a separately opened handle while
        // this lock is held. Read from the owner without changing its cursor.
        let offset = self.0.stream_position()?;
        self.0.seek(SeekFrom::Start(0))?;
        let mut bytes = Vec::new();
        let result = self.0.read_to_end(&mut bytes);
        self.0.seek(SeekFrom::Start(offset))?;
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
