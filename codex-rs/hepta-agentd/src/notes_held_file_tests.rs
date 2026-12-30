use std::io::BufRead;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;

use super::HeldFile;

#[test]
fn held_rollout_keeps_its_first_line_identity_during_append() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("rollout.jsonl");
    std::fs::write(&path, b"original metadata\n")?;
    let held = HeldFile::open(&path)?;
    let mut append = std::fs::OpenOptions::new().append(true).open(&path)?;
    append.write_all(b"later conversation\n")?;
    let mut line = String::new();
    std::io::BufReader::new(held.file()).read_line(&mut line)?;
    held.verify()?;
    assert_eq!(line, "original metadata\n");
    Ok(())
}

#[test]
fn held_file_rejects_path_replacement_and_retains_its_original_descriptor() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("config.toml");
    std::fs::write(&path, b"original")?;
    let held = HeldFile::open(&path)?;
    std::fs::rename(&path, root.join("retained-original"))?;
    std::fs::write(&path, b"replacement")?;
    assert!(held.verify().is_err());
    let mut contents = String::new();
    let mut reader = held.file();
    reader.read_to_string(&mut contents)?;
    assert_eq!(contents, "original");
    Ok(())
}

#[test]
fn original_files_refuse_symbolic_link_components() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let actual = root.join("actual");
    std::fs::create_dir(&actual)?;
    let file = actual.join("rollout.jsonl");
    std::fs::write(&file, b"original metadata\n")?;
    std::os::unix::fs::symlink(&actual, root.join("linked-directory"))?;
    std::os::unix::fs::symlink(&file, root.join("linked-file"))?;
    assert!(HeldFile::open(&root.join("linked-directory/rollout.jsonl")).is_err());
    assert!(HeldFile::open(&root.join("linked-file")).is_err());
    assert!(HeldFile::open(&file).is_ok());
    Ok(())
}

#[test]
fn held_file_refuses_same_inode_permission_changes() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("rollout.jsonl");
    std::fs::write(&path, b"original metadata\n")?;
    let held = HeldFile::open(&path)?;
    let original = std::fs::metadata(&path)?;
    std::fs::set_permissions(
        &path,
        std::fs::Permissions::from_mode(original.permissions().mode() ^ 0o020),
    )?;
    let changed = std::fs::metadata(&path)?;
    assert_eq!(
        (changed.dev(), changed.ino()),
        (original.dev(), original.ino())
    );
    assert_ne!(changed.mode(), original.mode());
    let rejected = held.verify().is_err();
    std::fs::set_permissions(&path, original.permissions())?;
    assert!(
        rejected,
        "same-inode file permissions must match the opening identity"
    );
    held.verify()?;
    Ok(())
}

#[test]
fn held_file_refuses_same_inode_parent_permission_changes() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let parent = directory.path().canonicalize()?;
    let path = parent.join("rollout.jsonl");
    std::fs::write(&path, b"original metadata\n")?;
    let held = HeldFile::open(&path)?;
    let original = std::fs::metadata(&parent)?;
    std::fs::set_permissions(
        &parent,
        std::fs::Permissions::from_mode(original.permissions().mode() ^ 0o020),
    )?;
    let changed = std::fs::metadata(&parent)?;
    assert_eq!(
        (changed.dev(), changed.ino()),
        (original.dev(), original.ino())
    );
    assert_ne!(changed.mode(), original.mode());
    let rejected = held.verify().is_err();
    std::fs::set_permissions(&parent, original.permissions())?;
    assert!(
        rejected,
        "same-inode parent permissions must match the opening identity"
    );
    held.verify()?;
    Ok(())
}
