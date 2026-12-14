//! Only private temporary-file fixtures. No platform effect or authority owner.
use std::path::Path;
use std::path::PathBuf;

pub(crate) struct PrivateTempDir {
    _directory: ::tempfile::TempDir,
    path: PathBuf,
}
impl PrivateTempDir {
    pub(crate) fn path(&self) -> &Path {
        &self.path
    }
}
pub(crate) fn tempdir() -> std::io::Result<PrivateTempDir> {
    let directory = ::tempfile::tempdir()?;
    #[cfg(windows)]
    let path = {
        let path = directory.path().join("private-journal");
        let held = codex_utils_path::create_private_state_directory(&path)?;
        held.sync_all()?;
        path
    };
    #[cfg(not(windows))]
    let path = directory.path().to_path_buf();
    Ok(PrivateTempDir {
        _directory: directory,
        path,
    })
}
