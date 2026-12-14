//! Explicit process activation for the existing HPTITE02 terminal journal.
//!
//! The host pins this descriptor together with the complete bootstrap. Opening
//! a journal never supplies a product ACK, changes its format, or derives a new
//! fence from the process generation. As in the original 6bae opener, enrolled
//! parent directories must remain stable and the protected opener is Unix-only.

use std::fs::File;
use std::path::Path;
use std::path::PathBuf;

use codex_hepta_types::Digest32;
use serde::Deserialize;

use super::ProcessBootstrapDescriptorV1;
use super::digest;
use super::existing_paths_alias;
use super::invalid;
use super::neuron_chain_recovery::NeuronSegmentDescriptorV1;
use crate::AgentdError;
use crate::DurableIterationTerminalJournalV1;

const MAX_PROCESS_TERMINAL_RECORDS: usize = 16_384;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq)]
#[serde(rename_all = "snake_case")]
pub(super) enum IterationJournalOpenModeV1 {
    BootstrapNew,
    Reopen,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct IterationJournalDescriptorV1 {
    mode: IterationJournalOpenModeV1,
    path: PathBuf,
    scope_digest: String,
    writer_fence: u64,
    maximum_records: usize,
}

pub(super) struct OpenedIterationJournalV1 {
    pub(super) journal: DurableIterationTerminalJournalV1,
    pub(super) scope: Digest32,
    pub(super) fence: u64,
}

pub(super) fn open_for_descriptor(
    descriptor: &ProcessBootstrapDescriptorV1,
    descriptor_path: &Path,
    neuron_segments: &[NeuronSegmentDescriptorV1],
) -> Result<Option<OpenedIterationJournalV1>, AgentdError> {
    let Some(journal) = descriptor.iteration_journal.as_ref() else {
        // An old V1 descriptor retains the exact original startup path.
        return Ok(None);
    };
    let scope = digest(&journal.scope_digest, "iteration journal scope")?;
    if scope.is_zero()
        || journal.writer_fence == 0
        || !(1..=MAX_PROCESS_TERMINAL_RECORDS).contains(&journal.maximum_records)
    {
        return invalid("plasticity iteration journal context is invalid");
    }
    let mut protected_paths = vec![
        descriptor_path,
        descriptor.artifacts.path.as_path(),
        descriptor.ledger.path.as_path(),
        descriptor.ndu.journal_path.as_path(),
        descriptor.parameter_registry.registry_path.as_path(),
        descriptor.parameter_registry.anchor_path.as_path(),
        descriptor.topology_registry.registry_path.as_path(),
        descriptor.topology_registry.anchor_path.as_path(),
    ];
    protected_paths.extend(
        neuron_segments
            .iter()
            .map(|segment| segment.journal_path.as_path()),
    );
    validate_path_separation(&journal.path, &protected_paths)?;
    let (file, directory) = open_exact_file(&journal.path, journal.mode)?;
    let terminal = match journal.mode {
        IterationJournalOpenModeV1::BootstrapNew => {
            DurableIterationTerminalJournalV1::bootstrap_new(
                file,
                scope,
                journal.writer_fence,
                journal.maximum_records,
            )
        }
        IterationJournalOpenModeV1::Reopen => DurableIterationTerminalJournalV1::reopen(
            file,
            scope,
            journal.writer_fence,
            journal.maximum_records,
        ),
    }
    .map_err(|error| {
        AgentdError::Invalid(format!("plasticity iteration journal open failed: {error}"))
    })?;
    if journal.mode == IterationJournalOpenModeV1::BootstrapNew {
        // bootstrap_new has already synchronized the real header through the
        // locked file. Publish the new directory entry before returning it.
        directory.sync_all()?;
    }
    Ok(Some(OpenedIterationJournalV1 {
        journal: terminal,
        scope,
        fence: journal.writer_fence,
    }))
}

fn validate_path_separation(path: &Path, protected: &[&Path]) -> Result<(), AgentdError> {
    if !path.is_absolute() {
        return invalid("plasticity iteration journal path must be absolute");
    }
    let name = path.file_name().ok_or_else(|| {
        AgentdError::Invalid("plasticity iteration journal name is invalid".into())
    })?;
    let parent = path.parent().ok_or_else(|| {
        AgentdError::Invalid("plasticity iteration journal parent is absent".into())
    })?;
    let canonical_parent = parent.canonicalize()?;
    if parent != canonical_parent {
        return invalid("plasticity iteration journal parent must be canonical");
    }
    match std::fs::symlink_metadata(path) {
        Ok(metadata) if metadata.file_type().is_symlink() || !metadata.is_file() => {
            return invalid("plasticity iteration journal must be a regular non-symlink file");
        }
        Ok(_) => {}
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    let normalized = canonical_parent.join(name);
    for protected in protected {
        let other_parent = protected.parent().ok_or_else(|| {
            AgentdError::Invalid("plasticity bootstrap input parent is absent".into())
        })?;
        let other_name = protected.file_name().ok_or_else(|| {
            AgentdError::Invalid("plasticity bootstrap input name is invalid".into())
        })?;
        // The comparison also covers two currently absent leaves. No new file
        // is opened before every input has been checked.
        if normalized == other_parent.canonicalize()?.join(other_name)
            || existing_paths_alias(path, protected)?
        {
            return invalid("plasticity iteration journal aliases a bootstrap input");
        }
    }
    Ok(())
}

#[cfg(unix)]
fn open_exact_file(
    path: &Path,
    mode: IterationJournalOpenModeV1,
) -> Result<(File, File), AgentdError> {
    use std::os::unix::fs::MetadataExt;

    use rustix::fs::AtFlags;
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    let parent = path.parent().ok_or_else(|| {
        AgentdError::Invalid("plasticity iteration journal parent is absent".into())
    })?;
    let name = path.file_name().ok_or_else(|| {
        AgentdError::Invalid("plasticity iteration journal name is invalid".into())
    })?;
    let directory = File::from(
        rustix::fs::open(
            parent,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(std::io::Error::from)?,
    );
    let flags = OFlags::RDWR | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC;
    let flags = match mode {
        IterationJournalOpenModeV1::BootstrapNew => flags | OFlags::CREATE | OFlags::EXCL,
        IterationJournalOpenModeV1::Reopen => flags,
    };
    let file = File::from(
        rustix::fs::openat(&directory, name, flags, Mode::RUSR | Mode::WUSR)
            .map_err(std::io::Error::from)?,
    );
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.nlink() != 1 {
        return invalid("plasticity iteration journal must have one regular file identity");
    }
    let identity = rustix::fs::fstat(&file).map_err(std::io::Error::from)?;
    let entry = rustix::fs::statat(&directory, name, AtFlags::SYMLINK_NOFOLLOW)
        .map_err(std::io::Error::from)?;
    if identity.st_dev != entry.st_dev || identity.st_ino != entry.st_ino {
        return invalid("plasticity iteration journal identity changed during open");
    }
    Ok((file, directory))
}

#[cfg(not(unix))]
fn open_exact_file(
    _path: &Path,
    _mode: IterationJournalOpenModeV1,
) -> Result<(File, File), AgentdError> {
    // Original 6bae secure_mutable_file also refused these platforms. The
    // cross-platform journal API and its same-handle tests remain available;
    // this path opener does not claim a new protected platform implementation.
    invalid("plasticity iteration journal protected process opening is unsupported")
}

#[cfg(test)]
#[path = "plasticity_process_iteration_tests.rs"]
mod tests;
