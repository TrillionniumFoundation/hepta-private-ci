//! Observe the rollback witness's retained directory outside Agent restore roots.
//! This configuration check grants no authority and performs no durable writes.

use std::fs::File;
use std::path::Path;

use super::IntelligenceAuthorityRollbackGuardV1;
use crate::AgentdError;

#[cfg(any(unix, windows))]
const MAX_DIRECTORY_ANCESTORS: usize = 4096;

impl IntelligenceAuthorityRollbackGuardV1 {
    pub(crate) fn require_outside_agent_roots(
        &self,
        home: &Path,
        run: &Path,
    ) -> Result<(), AgentdError> {
        require_outside(&self.directory, &self.path, home, run)
    }
}

#[cfg(any(unix, windows))]
fn inside_agent_roots() -> AgentdError {
    AgentdError::Invalid("authority rollback witness must be outside Agent home/run".to_string())
}

#[cfg(unix)]
fn directory_identity(file: &File) -> std::io::Result<(u64, u64)> {
    use std::os::unix::fs::MetadataExt;

    let metadata = file.metadata()?;
    if !metadata.is_dir() {
        return Err(std::io::Error::other(
            "rollback namespace identity is not a directory",
        ));
    }
    Ok((metadata.dev(), metadata.ino()))
}

#[cfg(unix)]
fn require_outside(
    directory: &File,
    _record_path: &Path,
    home: &Path,
    run: &Path,
) -> Result<(), AgentdError> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;
    use std::collections::HashSet;

    let roots = [
        crate::intelligence_authority_files::open_directory_no_follow(home)?,
        crate::intelligence_authority_files::open_directory_no_follow(run)?,
    ];
    let identities = [
        directory_identity(&roots[0])?,
        directory_identity(&roots[1])?,
    ];
    let flags = OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC;
    let mut retained = vec![directory.try_clone()?];
    let mut seen = HashSet::new();
    for _ in 0..MAX_DIRECTORY_ANCESTORS {
        let current = retained.last().ok_or_else(|| {
            AgentdError::Invalid("rollback directory ancestry is absent".to_string())
        })?;
        let identity = directory_identity(current)?;
        if identities.contains(&identity) {
            return Err(inside_agent_roots());
        }
        if !seen.insert(identity) {
            return Err(AgentdError::Invalid(
                "rollback directory ancestry changed".to_string(),
            ));
        }
        let parent = File::from(
            rustix::fs::openat(current, "..", flags, Mode::empty())
                .map_err(std::io::Error::from)?,
        );
        if directory_identity(&parent)? == identity {
            for pair in retained.windows(/*size*/ 2) {
                let observed = File::from(
                    rustix::fs::openat(&pair[0], "..", flags, Mode::empty())
                        .map_err(std::io::Error::from)?,
                );
                if directory_identity(&observed)? != directory_identity(&pair[1])? {
                    return Err(AgentdError::Invalid(
                        "rollback directory ancestry changed".to_string(),
                    ));
                }
            }
            return Ok(());
        }
        retained.push(parent);
    }
    Err(AgentdError::Invalid(
        "rollback directory ancestry exceeds the observation bound".to_string(),
    ))
}

#[cfg(windows)]
fn require_outside(
    directory: &File,
    record_path: &Path,
    home: &Path,
    run: &Path,
) -> Result<(), AgentdError> {
    use codex_utils_path::canonical_existing_path_without_reparse;
    use codex_utils_path::open_existing_directory_identity;
    use codex_utils_path::same_file_handles;

    let parent = record_path
        .parent()
        .ok_or_else(|| AgentdError::Invalid("authority rollback parent is absent".to_string()))?;
    let named = open_existing_directory_identity(parent)?;
    if !same_file_handles(directory, &named)? {
        return Err(AgentdError::Invalid(
            "rollback witness directory identity changed".to_string(),
        ));
    }
    let canonical = canonical_existing_path_without_reparse(parent)?;
    let roots = [
        open_existing_directory_identity(home)?,
        open_existing_directory_identity(run)?,
    ];
    // Every retained identity handle denies delete sharing. The normalized path
    // is bound back to the original guard before examining its real ancestors.
    let mut retained = Vec::new();
    for ancestor in canonical.ancestors() {
        if retained.len() == MAX_DIRECTORY_ANCESTORS {
            return Err(AgentdError::Invalid(
                "rollback directory ancestry exceeds the observation bound".to_string(),
            ));
        }
        let observed = open_existing_directory_identity(ancestor)?;
        if retained.is_empty() && !same_file_handles(directory, &observed)? {
            return Err(AgentdError::Invalid(
                "rollback witness directory identity changed".to_string(),
            ));
        }
        for root in &roots {
            if same_file_handles(root, &observed)? {
                return Err(inside_agent_roots());
            }
        }
        retained.push(observed);
    }
    let current_name = open_existing_directory_identity(parent)?;
    if retained.is_empty() || !same_file_handles(directory, &current_name)? {
        return Err(AgentdError::Invalid(
            "rollback witness directory identity changed".to_string(),
        ));
    }
    Ok(())
}

#[cfg(not(any(unix, windows)))]
fn require_outside(
    _directory: &File,
    _record_path: &Path,
    _home: &Path,
    _run: &Path,
) -> Result<(), AgentdError> {
    Err(AgentdError::Invalid(
        "rollback directory identity profile is unavailable".to_string(),
    ))
}
