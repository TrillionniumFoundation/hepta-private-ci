//! Linux descriptor isolation for the private Cell Split ledger.
//!
//! Linux flock locks belong to the open-file description. A try_clone alias
//! can otherwise acquire the same lock and unlock a different live owner.
//! Other platforms keep the existing File locking contract; this module does
//! not claim portable alias isolation.

use std::fs::File;
use std::fs::TryLockError;

use super::CellSplitErrorV1;

pub(super) struct LockedFile(pub(super) File);

impl LockedFile {
    pub(super) fn acquire(file: File) -> Result<Self, CellSplitErrorV1> {
        if !file.metadata()?.is_file() {
            return Err(CellSplitErrorV1::NotRegular);
        }
        #[cfg(target_os = "linux")]
        let file = reopen_private_ledger(file)?;
        match file.try_lock() {
            Ok(()) => Ok(Self(file)),
            Err(TryLockError::WouldBlock) => Err(CellSplitErrorV1::Busy),
            Err(TryLockError::Error(error)) => Err(error.into()),
        }
    }
}

impl Drop for LockedFile {
    fn drop(&mut self) {
        let _ = self.0.unlock();
    }
}

#[cfg(target_os = "linux")]
fn reopen_private_ledger(file: File) -> Result<File, CellSplitErrorV1> {
    use std::fs::OpenOptions;
    use std::io::ErrorKind;
    use std::os::fd::AsRawFd;
    use std::os::unix::fs::MetadataExt;

    use rustix::fs::OFlags;
    use rustix::fs::fcntl_getfl;

    let original = file.metadata()?;
    let caller_uid = std::fs::metadata("/proc/self")?.uid();
    if original.nlink() != 1 || original.uid() != caller_uid || original.mode() & 0o077 != 0 {
        return Err(CellSplitErrorV1::Io(ErrorKind::PermissionDenied));
    }
    let flags = fcntl_getfl(&file).map_err(std::io::Error::from)?;
    if flags & OFlags::ACCMODE != OFlags::RDWR {
        return Err(CellSplitErrorV1::Io(ErrorKind::PermissionDenied));
    }

    // Opening this live descriptor creates a new description rather than
    // duplicating the caller's shared lock. Keep the original alive until
    // identity and the private-file contract have both been checked.
    let reopened = OpenOptions::new()
        .read(true)
        .write(true)
        .open(format!("/proc/self/fd/{}", file.as_raw_fd()))?;
    let actual = reopened.metadata()?;
    if actual.dev() != original.dev()
        || actual.ino() != original.ino()
        || !actual.is_file()
        || actual.nlink() != 1
        || actual.uid() != caller_uid
        || actual.mode() & 0o077 != 0
    {
        return Err(CellSplitErrorV1::Io(ErrorKind::PermissionDenied));
    }
    // Bootstrap and anchored recovery still own their separate size rules,
    // including the 256 KiB journal bound; no fence-record limit applies here.
    drop(file);
    Ok(reopened)
}
