//! Windows recovery reads through the existing private owner-file boundary.
//! No ACL, ownership, missing path or native identity is created or repaired.

use std::path::Path;

use codex_utils_path::open_existing_private_state_directory;
use codex_utils_path::read_private_state_child;
use codex_utils_path::same_file_handles;

use super::AgentdError;
use super::AgentdIdentity;
use super::invalid;
use super::require_external_path;

pub(super) fn read_external_file(
    path: &Path,
    identity: &AgentdIdentity,
    maximum_bytes: u64,
) -> Result<Vec<u8>, AgentdError> {
    require_external_path(path, identity)?;
    let parent = path
        .parent()
        .ok_or_else(|| invalid("recovery frontier file has no parent"))?;
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| invalid("recovery frontier file needs a normal UTF-8 name"))?;
    let directory = open_existing_private_state_directory(parent)?;
    // The mature boundary validates current-user ownership, DACL, reparse
    // rejection, link count, exact file identity and change times before/after.
    let (_file, bytes) = read_private_state_child(&directory, name, maximum_bytes)?;
    require_external_path(path, identity)?;
    let named_directory = open_existing_private_state_directory(parent)?;
    if !same_file_handles(&directory, &named_directory)? {
        return Err(invalid("recovery frontier directory changed while reading"));
    }
    Ok(bytes)
}
