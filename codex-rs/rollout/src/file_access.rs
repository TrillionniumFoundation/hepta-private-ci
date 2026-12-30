//! Excludes representation replacement while a rollout appender owns a file.
//!
//! The stable sidecar is never removed: unlinking a lock file would allow two
//! different inodes to represent the same lock. Shared leases preserve existing
//! metadata append callers; they do not replace the thread-store writer ordering.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;

#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;

pub(crate) struct RolloutFileLease {
    plain_path: PathBuf,
    _lock_file: File,
}

impl RolloutFileLease {
    pub(crate) fn shared(path: &Path) -> io::Result<Self> {
        let (plain_path, file) = Self::open(path)?;
        file.lock_shared()?;
        Ok(Self {
            plain_path,
            _lock_file: file,
        })
    }

    pub(crate) fn try_exclusive(path: &Path) -> io::Result<Option<Self>> {
        let (plain_path, file) = Self::open(path)?;
        match file.try_lock() {
            Ok(()) => Ok(Some(Self {
                plain_path,
                _lock_file: file,
            })),
            Err(std::fs::TryLockError::WouldBlock) => Ok(None),
            Err(std::fs::TryLockError::Error(error)) => Err(error),
        }
    }

    pub(crate) fn plain_path(&self) -> &Path {
        &self.plain_path
    }

    fn open(path: &Path) -> io::Result<(PathBuf, File)> {
        let plain_path = crate::compression::plain_rollout_path(path);
        if let Some(parent) = plain_path.parent() {
            fs::create_dir_all(parent)?;
        }
        let mut sidecar = plain_path.as_os_str().to_owned();
        sidecar.push(".access.lock");
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true).truncate(false);
        #[cfg(unix)]
        options.mode(0o600);
        Ok((plain_path, options.open(Path::new(&sidecar))?))
    }
}

/// Keeps the lease alive in each actual blocking I/O operation, even if its
/// async waiter is cancelled. The file closes before its lease is released.
pub(crate) struct AppendFile {
    inner: Arc<LeasedFile>,
}

struct LeasedFile {
    file: File,
    _lease: RolloutFileLease,
}

impl AppendFile {
    pub(crate) fn new(file: File, lease: RolloutFileLease) -> Self {
        Self {
            inner: Arc::new(LeasedFile {
                file,
                _lease: lease,
            }),
        }
    }

    pub(crate) async fn write_line(&self, bytes: Vec<u8>) -> io::Result<()> {
        self.perform(move |mut file| {
            file.write_all(&bytes)?;
            file.flush()
        })
        .await
    }

    pub(crate) async fn flush(&self) -> io::Result<()> {
        self.perform(|mut file| file.flush()).await
    }

    async fn perform(
        &self,
        operation: impl FnOnce(&File) -> io::Result<()> + Send + 'static,
    ) -> io::Result<()> {
        let inner = Arc::clone(&self.inner);
        tokio::task::spawn_blocking(move || operation(&inner.file))
            .await
            .map_err(io::Error::other)?
    }
}

#[cfg(test)]
#[path = "file_access_tests.rs"]
mod tests;
