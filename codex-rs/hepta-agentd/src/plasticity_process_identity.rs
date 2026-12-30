//! Preserve observed process-input identities across owner reconstruction.
//!
//! Each parent and each already-existing file stays open until the bootstrap
//! finishes. Verification rejects a changed parent or file identity and syncs
//! mutable owner directories after the actual owners have initialized their
//! headers. This does not qualify snapshot independence or grant runtime rights.

use std::ffi::OsString;
use std::fs::File;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;

use rustix::fs::AtFlags;
use rustix::fs::Mode;
use rustix::fs::OFlags;

use super::ProcessBootstrapDescriptorV1;
use super::RegistryOpenModeV1;
use super::invalid;
use super::neuron_chain_recovery::NeuronSegmentDescriptorV1;
use super::process_files;
use super::process_iteration::IterationJournalOpenModeV1;
use crate::AgentdError;

#[derive(Clone, Copy)]
enum PathExpectation {
    Existing,
    MayBeCreated,
}

#[derive(Clone, Copy)]
enum ParentSync {
    None,
    Required,
}

struct PinnedPath {
    path: PathBuf,
    directory: File,
    leaf: OsString,
    file: Option<File>,
    parent_sync: ParentSync,
}

pub(super) struct ProcessIdentityGuard {
    paths: Vec<PinnedPath>,
}

impl ProcessIdentityGuard {
    pub(super) fn capture(
        descriptor: &ProcessBootstrapDescriptorV1,
        descriptor_path: &Path,
        neuron_segments: &[NeuronSegmentDescriptorV1],
    ) -> Result<Self, AgentdError> {
        let mut paths = vec![
            capture_path(descriptor_path, PathExpectation::Existing, ParentSync::None)?,
            capture_path(
                &descriptor.artifacts.path,
                PathExpectation::Existing,
                ParentSync::None,
            )?,
            capture_path(
                &descriptor.ledger.path,
                PathExpectation::Existing,
                ParentSync::None,
            )?,
            capture_path(
                &descriptor.ndu.journal_path,
                PathExpectation::Existing,
                ParentSync::None,
            )?,
        ];
        for segment in neuron_segments {
            paths.push(capture_path(
                &segment.journal_path,
                PathExpectation::Existing,
                ParentSync::None,
            )?);
        }
        for registry in [
            &descriptor.parameter_registry,
            &descriptor.topology_registry,
        ] {
            let expectation = match registry.mode {
                RegistryOpenModeV1::BootstrapNew => PathExpectation::MayBeCreated,
                RegistryOpenModeV1::ResumeUnacknowledged | RegistryOpenModeV1::ReopenAnchored => {
                    PathExpectation::Existing
                }
            };
            paths.push(capture_path(
                &registry.registry_path,
                expectation,
                ParentSync::Required,
            )?);
            paths.push(capture_path(
                &registry.anchor_path,
                expectation,
                ParentSync::Required,
            )?);
        }
        if let Some(journal) = &descriptor.iteration_journal {
            let expectation = match journal.mode {
                IterationJournalOpenModeV1::BootstrapNew => PathExpectation::MayBeCreated,
                IterationJournalOpenModeV1::Reopen => PathExpectation::Existing,
            };
            paths.push(capture_path(
                &journal.path,
                expectation,
                ParentSync::Required,
            )?);
        }
        Ok(Self { paths })
    }

    pub(super) fn verify(self) -> Result<(), AgentdError> {
        for path in self.paths {
            let (current_directory, current_leaf) = process_files::open_parent(&path.path)?;
            let retained_parent = path.directory.metadata()?;
            let current_parent = current_directory.metadata()?;
            if (retained_parent.dev(), retained_parent.ino())
                != (current_parent.dev(), current_parent.ino())
                || path.leaf != current_leaf
            {
                return invalid("plasticity parent changed identity during bootstrap");
            }
            // A successful bootstrap has created every selected new owner. Keep
            // using the retained parent handle while validating the actual leaf.
            let current = open_leaf(&path.directory, &path.leaf)?;
            check_entry(&path.directory, &path.leaf, &current)?;
            if let Some(previous) = path.file {
                let before = previous.metadata()?;
                let after = current.metadata()?;
                if before.nlink() != 1 || (before.dev(), before.ino()) != (after.dev(), after.ino())
                {
                    return invalid("plasticity input changed identity during bootstrap");
                }
            }
            if matches!(path.parent_sync, ParentSync::Required) {
                path.directory.sync_all()?;
            }
        }
        Ok(())
    }
}

fn capture_path(
    path: &Path,
    expectation: PathExpectation,
    parent_sync: ParentSync,
) -> Result<PinnedPath, AgentdError> {
    let (directory, leaf) = process_files::open_parent(path)?;
    let file = match open_leaf(&directory, &leaf) {
        Ok(file) => {
            check_entry(&directory, &leaf, &file)?;
            Some(file)
        }
        Err(error)
            if error.kind() == std::io::ErrorKind::NotFound
                && matches!(expectation, PathExpectation::MayBeCreated) =>
        {
            None
        }
        Err(error) => return Err(error.into()),
    };
    Ok(PinnedPath {
        path: path.to_path_buf(),
        directory,
        leaf,
        file,
        parent_sync,
    })
}

fn open_leaf(directory: &File, leaf: &OsString) -> std::io::Result<File> {
    rustix::fs::openat(
        directory,
        leaf.as_os_str(),
        OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
        Mode::empty(),
    )
    .map(File::from)
    .map_err(std::io::Error::from)
}

fn check_entry(directory: &File, leaf: &OsString, file: &File) -> Result<(), AgentdError> {
    let metadata = file.metadata()?;
    let identity = rustix::fs::fstat(file).map_err(std::io::Error::from)?;
    let entry = rustix::fs::statat(directory, leaf.as_os_str(), AtFlags::SYMLINK_NOFOLLOW)
        .map_err(std::io::Error::from)?;
    if !metadata.is_file()
        || metadata.nlink() != 1
        || identity.st_dev != entry.st_dev
        || identity.st_ino != entry.st_ino
    {
        return invalid("plasticity input must retain one regular file identity");
    }
    Ok(())
}

#[cfg(test)]
#[path = "plasticity_process_identity_tests.rs"]
mod tests;
