//! Private image names and real file/directory durability for Current transition.

use std::path::Path;
use std::path::PathBuf;

use super::CognitiveRecoveryError;
#[cfg(windows)]
use super::indeterminate;
use super::storage_unavailable;
use crate::cognitive_store::CognitiveRecoveryAnchor;
use crate::cognitive_store::protect_database_file;
#[cfg(windows)]
use crate::cognitive_store::valid_recovered_database_filename;

pub(super) fn artifact_path(root: &Path, cut: &CognitiveRecoveryAnchor) -> PathBuf {
    root.join(format!(
        ".hepta-legacy-current-{}.sqlite3",
        cut.state_digest.as_str()
    ))
}

pub(super) fn sync_private(root: &Path, path: &Path) -> Result<(), CognitiveRecoveryError> {
    protect_database_file(path).map_err(storage_unavailable)?;
    #[cfg(not(windows))]
    {
        std::fs::OpenOptions::new()
            .read(true)
            .open(path)
            .and_then(|file| file.sync_all())
            .map_err(storage_unavailable)?;
        std::fs::File::open(root)
            .and_then(|directory| directory.sync_all())
            .map_err(storage_unavailable)?;
    }
    #[cfg(windows)]
    {
        // Retained legacy images have a distinct, exact content-addressed
        // name. Do not weaken the ordinary recovered-generation name check.
        let name = path
            .file_name()
            .and_then(|name| name.to_str())
            .filter(|name| {
                path.parent() == Some(root)
                    && (valid_recovered_database_filename(name)
                        || name
                            .strip_prefix(".hepta-legacy-current-")
                            .and_then(|digest| digest.strip_suffix(".sqlite3"))
                            .is_some_and(|digest| {
                                codex_hepta_contracts::Sha256Digest::parse(digest.to_string())
                                    .is_ok()
                            }))
            })
            .ok_or_else(|| indeterminate("legacy image has no exact private-root locator"))?;
        let directory = codex_utils_path::open_existing_private_state_directory_for_sync(root)
            .map_err(storage_unavailable)?;
        let file = codex_utils_path::open_private_state_child(
            &directory,
            name,
            codex_utils_path::PrivateFileAccess::Write,
        )
        .map_err(storage_unavailable)?;
        file.sync_all().map_err(storage_unavailable)?;
        directory.sync_all().map_err(storage_unavailable)?;
    }
    Ok(())
}
