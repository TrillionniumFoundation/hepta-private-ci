use pretty_assertions::assert_eq;
use std::error::Error;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::path::Path;

use super::open_existing_read;
use super::open_existing_rw;
use super::read_bounded;

#[test]
fn bounded_bootstrap_read_accepts_exact_limit_and_rejects_larger_input()
-> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("descriptor");
    let bytes = b"descriptor";
    std::fs::write(&path, bytes)?;

    assert_eq!(
        read_bounded(&path, bytes.len() as u64, "descriptor")?,
        bytes
    );
    assert!(read_bounded(&path, bytes.len() as u64 - 1, "descriptor").is_err());
    assert_eq!(std::fs::read(&path)?, bytes);
    Ok(())
}

#[test]
fn bootstrap_input_requires_an_absolute_nonempty_regular_file() -> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let empty = directory.path().join("empty");
    std::fs::write(&empty, [])?;

    assert!(read_bounded(&empty, /*maximum*/ 16, "descriptor").is_err());
    assert!(open_existing_read(directory.path(), "descriptor").is_err());
    assert!(open_existing_rw(directory.path(), "registry").is_err());
    assert!(open_existing_read(Path::new("relative"), "descriptor").is_err());
    assert!(open_existing_rw(Path::new("relative"), "registry").is_err());
    Ok(())
}

#[test]
fn existing_bootstrap_writer_preserves_contents_and_updates_the_open_file()
-> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("registry");
    std::fs::write(&path, b"existing")?;
    let mut file = open_existing_rw(&path, "registry")?;
    let mut original = Vec::new();
    file.read_to_end(&mut original)?;
    assert_eq!(original, b"existing");

    file.seek(SeekFrom::Start(0))?;
    file.write_all(b"updated!")?;
    file.sync_all()?;
    assert_eq!(std::fs::read(&path)?, b"updated!");
    Ok(())
}

#[test]
fn bootstrap_read_only_handle_reads_the_selected_regular_file() -> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().canonicalize()?.join("snapshot");
    std::fs::write(&path, b"snapshot")?;
    let mut file = open_existing_read(&path, "artifact snapshot")?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    assert_eq!(bytes, b"snapshot");
    assert!(file.write_all(b"change").is_err());
    assert_eq!(std::fs::read(&path)?, b"snapshot");
    Ok(())
}

#[test]
fn component_walk_rejects_parent_traversal() {
    assert!(super::validate_path(Path::new("/tmp/../secret")).is_err());
    assert!(super::validate_path(Path::new("relative/file")).is_err());
}

#[cfg(unix)]
#[test]
fn secure_leaf_rejects_symbolic_link() -> Result<(), Box<dyn Error>> {
    use std::os::unix::fs::symlink;

    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let target = root.join("target");
    let link = root.join("link");
    std::fs::write(&target, b"value")?;
    symlink(&target, &link)?;
    assert!(open_existing_read(&link, "descriptor").is_err());
    assert_eq!(std::fs::read(&target)?, b"value");
    Ok(())
}

#[cfg(unix)]
#[test]
fn ancestor_symlinks_are_rejected_for_reads_and_new_owner_files() -> Result<(), Box<dyn Error>> {
    use std::os::unix::fs::symlink;

    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let target = root.join("enrolled");
    std::fs::create_dir(&target)?;
    std::fs::write(target.join("descriptor"), b"original")?;
    let alias = root.join("alias");
    symlink(&target, &alias)?;
    assert!(read_bounded(&alias.join("descriptor"), /*maximum*/ 32, "descriptor").is_err());
    assert!(super::super::create_new_rw(&alias.join("registry"), "registry").is_err());
    assert!(!target.join("registry").exists());
    assert_eq!(std::fs::read(target.join("descriptor"))?, b"original");
    Ok(())
}

#[cfg(unix)]
#[test]
fn opened_parent_is_retained_when_its_path_is_replaced() -> Result<(), Box<dyn Error>> {
    use rustix::fs::Mode;
    use rustix::fs::OFlags;

    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let parent = root.join("enrolled");
    std::fs::create_dir(&parent)?;
    let path = parent.join("descriptor");
    std::fs::write(&path, b"original")?;
    let (opened, leaf) = super::open_parent(&path)?;
    let retained = root.join("retained");
    std::fs::rename(&parent, &retained)?;
    std::fs::create_dir(&parent)?;
    std::fs::write(&path, b"replacement")?;
    let mut file = std::fs::File::from(
        rustix::fs::openat(
            &opened,
            leaf.as_os_str(),
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )
        .map_err(std::io::Error::from)?,
    );
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    assert_eq!(bytes, b"original");
    assert_eq!(std::fs::read(&path)?, b"replacement");
    Ok(())
}

#[cfg(unix)]
#[test]
fn create_new_uses_the_enrolled_parent_and_never_reopens_existing_history()
-> Result<(), Box<dyn Error>> {
    use std::os::unix::fs::PermissionsExt;

    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("registry");
    let mut file = super::super::create_new_rw(&path, "registry")?;
    file.write_all(b"original")?;
    file.sync_all()?;
    assert_eq!(file.metadata()?.permissions().mode() & 0o777, 0o600);
    assert!(super::super::create_new_rw(&path, "registry").is_err());
    assert_eq!(std::fs::read(&path)?, b"original");
    Ok(())
}

#[cfg(any(unix, windows))]
#[test]
fn existing_bootstrap_inputs_reject_hard_links_without_modifying_either_name()
-> Result<(), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let source = root.join("source");
    let alias = root.join("alias");
    std::fs::write(&source, b"original")?;
    std::fs::hard_link(&source, &alias)?;
    assert!(open_existing_read(&source, "descriptor").is_err());
    assert!(open_existing_rw(&alias, "registry").is_err());
    assert_eq!(std::fs::read(&source)?, b"original");
    assert_eq!(std::fs::read(&alias)?, b"original");
    Ok(())
}
