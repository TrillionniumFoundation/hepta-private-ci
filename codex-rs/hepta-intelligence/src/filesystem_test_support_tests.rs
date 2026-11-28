use super::read;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::TryLockError;
use std::io;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

#[test]
fn mapped_fixture_observation_preserves_bytes_cursor_and_exclusive_lock() -> io::Result<()> {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("locked '; $() 账本.bin");
    let bytes: Vec<u8> = (0..=u8::MAX).cycle().take(/*n*/ 8_197).collect();
    let mut owner = File::options()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)?;
    owner.write_all(&bytes)?;
    owner.sync_all()?;
    owner.seek(SeekFrom::Start(37))?;
    owner.lock()?;

    let contender = File::options().read(true).write(true).open(&path)?;
    assert!(matches!(
        contender.try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    let Err(before) = std::fs::read(&path) else {
        panic!("an independent Windows read must respect the writer's exclusive lock");
    };
    assert_eq!(before.raw_os_error(), Some(33));

    assert_eq!(read(&path)?, bytes);

    assert_eq!(owner.stream_position()?, 37);
    assert!(matches!(
        contender.try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    let Err(after) = std::fs::read(&path) else {
        panic!("the mapped observation must not release the writer's exclusive lock");
    };
    assert_eq!(after.raw_os_error(), Some(33));
    drop(owner);
    assert_eq!(std::fs::read(&path)?, bytes);
    contender.lock()?;
    Ok(())
}

#[test]
fn mapped_fixture_observation_handles_empty_and_missing_files() -> io::Result<()> {
    let temp = tempfile::tempdir()?;
    let path = temp.path().join("empty");
    let owner = File::create(&path)?;
    owner.sync_all()?;
    owner.lock()?;
    assert_eq!(read(&path)?, Vec::<u8>::new());
    let contender = File::options().write(true).open(&path)?;
    assert!(matches!(
        contender.try_lock(),
        Err(TryLockError::WouldBlock)
    ));
    let missing = temp.path().join("missing");
    assert!(read(&missing).is_err());
    assert!(!missing.exists());
    Ok(())
}
