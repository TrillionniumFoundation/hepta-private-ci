//! The reference qualification owns its metrics path and reopen operations.

use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::path::Path;
use std::path::PathBuf;

pub(super) struct QualificationMetricsFile {
    path: PathBuf,
}

impl QualificationMetricsFile {
    pub(super) fn create(directory: &Path) -> io::Result<(Self, File)> {
        let path = directory.join("qualification.metrics");
        let file = OpenOptions::new()
            .create_new(true)
            .read(true)
            .write(true)
            .open(&path)?;
        Ok((Self { path }, file))
    }

    pub(super) fn reopen(&self) -> io::Result<File> {
        OpenOptions::new().read(true).write(true).open(&self.path)
    }

    pub(super) fn len(&self) -> io::Result<u64> {
        Ok(std::fs::metadata(&self.path)?.len())
    }
}

#[cfg(test)]
#[path = "metrics_file_tests.rs"]
mod tests;
