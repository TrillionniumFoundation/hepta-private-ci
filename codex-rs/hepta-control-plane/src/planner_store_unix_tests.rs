use std::error::Error;
use std::fs;
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;

use super::PlannerStoreError;
use super::StoreDirectory;

#[test]
fn held_directories_survive_path_replacement_without_redirecting_writes()
-> Result<(), Box<dyn Error>> {
    let temporary = tempfile::tempdir()?;
    let path = temporary.path().join("store");
    let root = StoreDirectory::open(&path)?;
    let segments = root.child("segments")?;
    root.create("active.hcp", b"original-active")?;
    segments.create("archive.segment", b"original-archive")?;

    let moved = temporary.path().join("moved-store");
    fs::rename(&path, &moved)?;
    fs::create_dir(&path)?;
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o700))?;
    fs::write(path.join("active.hcp"), b"replacement-untouched")?;
    fs::create_dir(path.join("segments"))?;
    fs::write(
        path.join("segments/archive.segment"),
        b"replacement-archive",
    )?;

    root.replace("active.hcp", b"committed-active")?;
    segments.create("new.segment", b"committed-archive")?;
    assert_eq!(fs::read(moved.join("active.hcp"))?, b"committed-active");
    assert_eq!(fs::read(path.join("active.hcp"))?, b"replacement-untouched");
    assert_eq!(
        fs::read(path.join("segments/archive.segment"))?,
        b"replacement-archive"
    );
    assert!(!path.join("segments/new.segment").exists());
    assert_eq!(
        segments.read("new.segment", /*maximum*/ 64)?,
        b"committed-archive"
    );
    assert_eq!(segments.contents_size(/*maximum_entries*/ 2)?.0, 2);
    assert!(segments.contents_size(/*maximum_entries*/ 1).is_err());
    Ok(())
}

#[test]
fn symlink_and_hardlink_targets_are_rejected_before_mutation() -> Result<(), Box<dyn Error>> {
    let temporary = tempfile::tempdir()?;
    let root_path = temporary.path().join("private");
    let root = StoreDirectory::open(&root_path)?;
    let outside = temporary.path().join("outside");
    fs::write(&outside, b"must-survive")?;
    fs::set_permissions(&outside, fs::Permissions::from_mode(/*mode*/ 0o600))?;
    let symlink = root_path.join("symlink");
    std::os::unix::fs::symlink(&outside, &symlink)?;
    let hardlink = root_path.join("hardlink");
    fs::hard_link(&outside, &hardlink)?;

    assert!(root.read("symlink", /*maximum*/ 64).is_err());
    assert!(root.replace("symlink", b"forbidden").is_err());
    assert!(matches!(
        root.read("hardlink", /*maximum*/ 64),
        Err(PlannerStoreError::UnsafePermissions)
    ));
    assert!(root.replace("hardlink", b"forbidden").is_err());
    assert_eq!(fs::read(&outside)?, b"must-survive");
    assert!(fs::symlink_metadata(&symlink)?.file_type().is_symlink());
    Ok(())
}

#[test]
fn unsafe_staging_link_is_rejected_without_truncating_its_target() -> Result<(), Box<dyn Error>> {
    let temporary = tempfile::tempdir()?;
    let root_path = temporary.path().join("private");
    let root = StoreDirectory::open(&root_path)?;
    root.create("active.hcp", b"committed-prefix")?;
    let outside = temporary.path().join("outside");
    fs::write(&outside, b"preserved-staging-target")?;
    fs::set_permissions(&outside, fs::Permissions::from_mode(/*mode*/ 0o600))?;
    fs::hard_link(&outside, root_path.join("active.next"))?;

    assert!(root.replace("active.hcp", b"uncommitted").is_err());
    assert_eq!(
        root.read("active.hcp", /*maximum*/ 64)?,
        b"committed-prefix"
    );
    assert_eq!(fs::read(&outside)?, b"preserved-staging-target");
    Ok(())
}

#[test]
fn public_file_permissions_are_rejected_without_repairing_the_file() -> Result<(), Box<dyn Error>> {
    let temporary = tempfile::tempdir()?;
    let root_path = temporary.path().join("private");
    let root = StoreDirectory::open(&root_path)?;
    let public = root_path.join("public");
    fs::write(&public, b"preserve-public")?;
    fs::set_permissions(&public, fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert!(matches!(
        root.read("public", /*maximum*/ 64),
        Err(PlannerStoreError::UnsafePermissions)
    ));
    assert!(root.replace("public", b"forbidden").is_err());
    assert_eq!(fs::read(&public)?, b"preserve-public");
    assert_eq!(fs::metadata(&public)?.permissions().mode() & 0o777, 0o644);
    Ok(())
}
