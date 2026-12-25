//! Keep Windows directory access and durable replacement in the platform owner.
//! Ordinary File::open cannot open directories on Windows. These safe helpers
//! retain private directory handles and publish with write-through replacement.

use std::fs::File;
use std::io;
use std::path::Path;

use super::PlannerStoreError;

pub(super) fn private_dir(path: &Path) -> Result<(), PlannerStoreError> {
    let directory = match codex_utils_path::open_private_state_directory(path) {
        Ok(directory) => directory,
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            let parent = path
                .parent()
                .filter(|parent| !parent.as_os_str().is_empty())
                .ok_or(PlannerStoreError::Corrupt)?;
            private_dir(parent)?;
            codex_utils_path::open_private_state_directory(path)?
        }
        Err(error) => return Err(error.into()),
    };
    directory.sync_all()?;
    Ok(())
}

pub(super) fn create_staging(path: &Path) -> Result<File, PlannerStoreError> {
    let parent = path.parent().ok_or(PlannerStoreError::Corrupt)?;
    let directory = codex_utils_path::open_existing_private_state_directory(parent)?;
    Ok(codex_utils_path::create_private_state_child(
        &directory,
        child_name(path)?,
    )?)
}

pub(super) fn replace(staging: &Path, destination: &Path) -> Result<(), PlannerStoreError> {
    let parent = destination.parent().ok_or(PlannerStoreError::Corrupt)?;
    if staging.parent() != Some(parent) {
        return Err(PlannerStoreError::Corrupt);
    }
    let directory = codex_utils_path::open_existing_private_state_directory(parent)?;
    codex_utils_path::replace_private_state_child(
        &directory,
        child_name(staging)?,
        child_name(destination)?,
    )?;
    Ok(())
}

pub(super) fn sync_directory(path: &Path) -> Result<(), PlannerStoreError> {
    codex_utils_path::open_existing_private_state_directory(path)?.sync_all()?;
    Ok(())
}

fn child_name(path: &Path) -> Result<&str, PlannerStoreError> {
    path.file_name()
        .and_then(|name| name.to_str())
        .filter(|name| !name.contains(':'))
        .ok_or(PlannerStoreError::Corrupt)
}
