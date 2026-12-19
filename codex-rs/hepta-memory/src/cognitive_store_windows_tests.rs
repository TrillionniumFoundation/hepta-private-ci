//! Ordinary private-file publication regressions for a Windows local NTFS host.

use std::io::Read;
use std::io::Write;

use codex_utils_path::PrivateFileAccess;
use codex_utils_path::create_private_state_child;
use codex_utils_path::create_private_state_directory;
use codex_utils_path::open_private_state_child;
use codex_utils_path::private_state_child_exists;
use pretty_assertions::assert_eq;

use super::super::COGNITIVE_ACTIVE_DB_POINTER;
use super::super::COGNITIVE_DB_FILENAME;
use super::super::COGNITIVE_RECOVERED_DB_PREFIX;
use super::super::publish_active_database;
use super::super::resolve_active_database_path;
use super::sync_recovery_candidate;

#[test]
fn recovery_candidate_sync_uses_private_writable_file_and_directory_handles()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private-memory");
    let directory = create_private_state_directory(&root)?;
    let root = root.canonicalize()?;
    let name = format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "a".repeat(64));
    let candidate = root.join(&name);
    let mut file = create_private_state_child(&directory, &name)?;
    file.write_all(b"checkpointed candidate")?;

    sync_recovery_candidate(&root, &candidate)?;
    drop(file);
    let mut bytes = Vec::new();
    open_private_state_child(&directory, &name, PrivateFileAccess::Read)?
        .read_to_end(&mut bytes)?;
    assert_eq!(bytes, b"checkpointed candidate");
    assert!(!private_state_child_exists(
        &directory,
        COGNITIVE_ACTIVE_DB_POINTER
    )?);
    assert_eq!(
        resolve_active_database_path(&root)?,
        root.join(COGNITIVE_DB_FILENAME)
    );
    Ok(())
}

#[test]
fn active_pointer_publication_replaces_private_file_and_resolves_each_generation()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let root = temporary.path().join("private-memory");
    let directory = create_private_state_directory(&root)?;
    let root = root.canonicalize()?;
    let names = [
        format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "a".repeat(64)),
        format!("{COGNITIVE_RECOVERED_DB_PREFIX}{}.sqlite3", "b".repeat(64)),
    ];
    for (index, name) in names.iter().enumerate() {
        let mut file = create_private_state_child(&directory, name)?;
        file.write_all(&[u8::try_from(index)?])?;
        drop(file);
        let candidate = root.join(name);
        sync_recovery_candidate(&root, &candidate)?;
        publish_active_database(&root, &candidate)?;

        let mut pointer = String::new();
        open_private_state_child(
            &directory,
            COGNITIVE_ACTIVE_DB_POINTER,
            PrivateFileAccess::Read,
        )?
        .take(257)
        .read_to_string(&mut pointer)?;
        assert_eq!(pointer, format!("{name}\n"));
        assert_eq!(resolve_active_database_path(&root)?, candidate);
        let temporary_name = format!(
            "{COGNITIVE_ACTIVE_DB_POINTER}.tmp-{}-{}",
            std::process::id(),
            &name[COGNITIVE_RECOVERED_DB_PREFIX.len()..COGNITIVE_RECOVERED_DB_PREFIX.len() + 16]
        );
        assert!(!private_state_child_exists(&directory, &temporary_name)?);
    }
    for (index, name) in names.iter().enumerate() {
        let mut bytes = Vec::new();
        open_private_state_child(&directory, name, PrivateFileAccess::Read)?
            .read_to_end(&mut bytes)?;
        assert_eq!(bytes, [u8::try_from(index)?]);
    }
    Ok(())
}
