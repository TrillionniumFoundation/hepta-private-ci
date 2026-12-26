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
    let path = directory.path().join("descriptor");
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
    let path = directory.path().join("registry");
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
    let path = directory.path().join("snapshot");
    std::fs::write(&path, b"snapshot")?;
    let mut file = open_existing_read(&path, "artifact snapshot")?;
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes)?;
    assert_eq!(bytes, b"snapshot");
    assert!(file.write_all(b"change").is_err());
    assert_eq!(std::fs::read(&path)?, b"snapshot");
    Ok(())
}
