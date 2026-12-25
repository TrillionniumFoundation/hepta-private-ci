use super::super::tests::Fixture;
use super::*;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::ffi::CString;
use std::fs;
use std::io::Seek;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::fs::symlink;

type TestResult = Result<(), Box<dyn Error>>;

#[test]
fn permissions_are_checked_on_the_open_read_handle() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let mut opened = source.open_snapshot()?;
    opened
        .file
        .set_permissions(fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert!(source.read_snapshot(&mut opened).is_err());
    assert_eq!(opened.file.stream_position()?, 0);
    Ok(())
}

#[test]
fn the_actual_replacement_must_pass_the_private_file_policy() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let old = fs::metadata(&fixture.path)?;
    fixture.publish_bytes(b"replacement")?;
    fs::set_permissions(&fixture.path, fs::Permissions::from_mode(/*mode*/ 0o644))?;
    assert_ne!(old.ino(), fs::metadata(&fixture.path)?.ino());
    assert!(source.open_snapshot().is_err());
    Ok(())
}

#[test]
fn replacing_the_name_after_open_does_not_redirect_the_reader() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let mut opened = source.open_snapshot()?;
    fs::rename(&fixture.path, fixture.path.with_file_name("old-head.json"))?;
    fixture.publish_bytes(b"replacement")?;
    assert_ne!(
        opened.file.metadata()?.ino(),
        fs::metadata(&fixture.path)?.ino()
    );
    assert!(source.read_snapshot(&mut opened).is_err());
    Ok(())
}

#[test]
fn growth_and_link_changes_after_open_are_rejected() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let mut opened = source.open_snapshot()?;
    fs::OpenOptions::new()
        .write(true)
        .open(&fixture.path)?
        .set_len(MAX_FEED_BYTES + 1)?;
    assert!(source.read_snapshot(&mut opened).is_err());
    assert_eq!(opened.file.stream_position()?, 0);

    fixture.publish_bytes(b"small")?;
    let mut opened = source.open_snapshot()?;
    fs::hard_link(&fixture.path, fixture.path.with_file_name("new-link.json"))?;
    assert!(source.read_snapshot(&mut opened).is_err());
    assert_eq!(opened.file.stream_position()?, 0);
    Ok(())
}

#[test]
fn an_unending_reader_stops_at_the_one_byte_overflow_sentinel() -> TestResult {
    let bytes = read_bounded(std::io::repeat(/*byte*/ b'x'))?;
    assert_eq!(u64::try_from(bytes.len())?, MAX_FEED_BYTES + 1);
    assert!(bytes.iter().all(|byte| *byte == b'x'));
    Ok(())
}

#[test]
fn changing_parent_permissions_refuses_future_refreshes() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let parent = fixture.path.parent().ok_or("parent missing")?;
    fs::set_permissions(parent, fs::Permissions::from_mode(/*mode*/ 0o755))?;
    assert!(source.read().is_err());
    fs::set_permissions(parent, fs::Permissions::from_mode(/*mode*/ 0o700))?;
    assert_eq!(source.read()?, fs::read(&fixture.path)?);
    Ok(())
}

#[test]
fn replacing_the_parent_does_not_adopt_a_different_directory() -> TestResult {
    use std::os::unix::fs::DirBuilderExt;
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let parent = fixture.path.parent().ok_or("parent missing")?;
    let old_parent = parent.with_file_name("old-feed");
    fs::rename(parent, &old_parent)?;
    fs::DirBuilder::new().mode(/*mode*/ 0o700).create(parent)?;
    fixture.publish_bytes(b"replacement")?;
    assert!(source.read().is_err());
    Ok(())
}

#[test]
fn symbolic_file_or_ancestor_never_becomes_a_feed_source() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    let original = fixture.path.with_file_name("real-head.json");
    fs::rename(&fixture.path, &original)?;
    symlink(&original, &fixture.path)?;
    assert!(source.read().is_err());

    let parent = fixture.path.parent().ok_or("parent missing")?;
    let alias = parent.with_file_name("feed-alias");
    symlink(parent, &alias)?;
    assert!(Source::open(alias.join("real-head.json")).is_err());
    Ok(())
}

#[test]
fn fifo_and_directory_substitutions_are_rejected_without_waiting_for_a_writer() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    fs::remove_file(&fixture.path)?;
    let name = CString::new(fixture.path.as_os_str().as_bytes())?;
    // The C string is NUL-terminated and lives through mkfifo. No process or
    // reader is started: production's NONBLOCK open must reject this FIFO.
    if unsafe {
        libc::mkfifo(name.as_ptr(), /*mode*/ 0o600)
    } != 0
    {
        return Err(io::Error::last_os_error().into());
    }
    assert!(source.read().is_err());
    fs::remove_file(&fixture.path)?;
    fs::create_dir(&fixture.path)?;
    assert!(source.read().is_err());
    Ok(())
}

#[test]
fn a_complete_atomic_replacement_is_observed_from_the_retained_parent() -> TestResult {
    let fixture = Fixture::new()?;
    let source = Source::open(fixture.path.clone())?;
    assert_eq!(source.read()?, fs::read(&fixture.path)?);
    fixture.publish_bytes(b"complete replacement")?;
    assert_eq!(source.read()?, b"complete replacement".to_vec());
    Ok(())
}
