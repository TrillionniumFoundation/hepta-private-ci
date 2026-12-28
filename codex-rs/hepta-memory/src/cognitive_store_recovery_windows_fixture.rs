//! Real Windows host-root setup. The production open must create the cognitive
//! descendants and main file itself; the fixture does not pre-create them.

use std::io;
use std::path::Path;

use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::open_private_state_directory;
use tempfile::TempDir;

use super::AgentId;
use super::CognitiveStore;
use super::layout;

pub(super) fn prepare_host_fleet(temp: &TempDir, owner: &AgentId) -> io::Result<()> {
    let _fleet = open_private_state_directory(&temp.path().join("fleet"))?;
    if layout(temp, owner).cognitive_root().try_exists()? {
        return Err(io::Error::new(
            io::ErrorKind::AlreadyExists,
            "fresh-open fixture must not pre-create the cognitive root",
        ));
    }
    Ok(())
}

pub(super) fn verify_private_store(store: &CognitiveStore) -> io::Result<()> {
    let root = store
        .path()
        .parent()
        .ok_or_else(|| io::Error::other("missing root"))?;
    let directory = open_existing_private_state_directory(root)?;
    let name = store
        .path()
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| io::Error::other("invalid database name"))?;
    let _database = open_private_state_child(&directory, name, PrivateFileAccess::Read)?;
    Ok(())
}

pub(super) fn copy_private_database(source: &Path, destination: &Path) -> io::Result<u64> {
    let root = source
        .parent()
        .ok_or_else(|| io::Error::other("missing source root"))?;
    if destination.parent() != Some(root) {
        return Err(io::Error::other(
            "fixture copy must remain in its private root",
        ));
    }
    let source_name = source
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| io::Error::other("invalid source name"))?;
    let destination_name = destination
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| io::Error::other("invalid destination name"))?;
    let directory = open_existing_private_state_directory(root)?;
    let mut source = open_private_state_child(&directory, source_name, PrivateFileAccess::Read)?;
    let mut destination = create_private_state_child(&directory, destination_name)?;
    let copied = io::copy(&mut source, &mut destination)?;
    destination.sync_all()?;
    directory.sync_all()?;
    Ok(copied)
}
