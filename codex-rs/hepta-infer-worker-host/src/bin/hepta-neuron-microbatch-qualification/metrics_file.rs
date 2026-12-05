//! The reference qualification owns one private metrics file across reopens.
//! Its retained identity is separate from the ledger's scope/generation checks.

use std::fs::File;
#[cfg(unix)]
use std::fs::OpenOptions;
use std::io;
use std::path::Path;
#[cfg(unix)]
use std::path::PathBuf;

use tempfile::NamedTempFile;

pub(super) struct QualificationMetricsFile {
    #[cfg(unix)]
    path: PathBuf,
    owned: NamedTempFile,
}

impl QualificationMetricsFile {
    pub(super) fn create(directory: &Path) -> io::Result<(Self, File)> {
        // NamedTempFile uses exclusive creation and private Unix permissions.
        // The caller retains the private temporary directory for this run.
        let owned = NamedTempFile::with_prefix_in("qualification.metrics.", directory)?;
        let file = owned.reopen()?;
        #[cfg(unix)]
        {
            file.sync_all()?;
            File::open(directory)?.sync_all()?;
        }
        Ok((
            Self {
                #[cfg(unix)]
                path: owned.path().to_path_buf(),
                owned,
            },
            file,
        ))
    }

    pub(super) fn reopen(&self) -> io::Result<File> {
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            use std::os::unix::fs::OpenOptionsExt;

            let file = OpenOptions::new()
                .read(true)
                .write(true)
                .custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK)
                .open(&self.path)?;
            let expected = self.owned.as_file().metadata()?;
            let actual = file.metadata()?;
            if !actual.is_file()
                || actual.nlink() != 1
                || expected.nlink() != 1
                || actual.dev() != expected.dev()
                || actual.ino() != expected.ino()
                || actual.mode() & 0o077 != 0
            {
                return Err(io::Error::new(
                    io::ErrorKind::InvalidData,
                    "qualification metrics file identity or private ownership changed",
                ));
            }
            Ok(file)
        }
        #[cfg(not(unix))]
        {
            self.owned.reopen()
        }
    }

    pub(super) fn len(&self) -> io::Result<u64> {
        Ok(self.owned.as_file().metadata()?.len())
    }
}

#[cfg(test)]
#[path = "metrics_file_tests.rs"]
mod tests;
