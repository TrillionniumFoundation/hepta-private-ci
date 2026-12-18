use std::error::Error;

use pretty_assertions::assert_eq;

use super::sync_directory;

#[test]
fn sync_directory_accepts_only_directories() -> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let private = directory.path().join("private-state");
    super::private_dir(&private)?;
    sync_directory(&private)?;

    let file = private.join("regular-file");
    std::fs::write(&file, b"preserved")?;
    assert!(sync_directory(&file).is_err());
    assert_eq!(std::fs::read(&file)?, b"preserved");
    Ok(())
}

#[cfg(unix)]
#[test]
fn private_store_accepts_a_trusted_parent_alias() -> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let parent = directory.path().join("parent");
    std::fs::create_dir(&parent)?;

    let alias = directory.path().join("parent-alias");
    std::os::unix::fs::symlink(&parent, &alias)?;

    let store = alias.join("store");
    super::private_dir(&store)?;
    sync_directory(&store)?;
    assert!(parent.join("store").is_dir());

    // The selected store root itself must still be a real directory.
    assert!(super::private_dir(&alias).is_err());
    Ok(())
}
