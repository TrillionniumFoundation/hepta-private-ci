use super::read_exact;
use super::write_all;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::fd::OwnedFd;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::net::UnixStream;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

static NEXT_FILE: AtomicU64 = AtomicU64::new(/*v*/ 0);

fn fixture(bytes: &[u8], readable: bool) -> io::Result<File> {
    let tick = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(io::Error::other)?
        .as_nanos();
    let path = std::env::temp_dir().join(format!(
        "hepta-fd-read-{}-{tick}-{}",
        std::process::id(),
        NEXT_FILE.fetch_add(/*val*/ 1, Ordering::Relaxed)
    ));
    let mut file = OpenOptions::new()
        .read(readable)
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)?;
    std::fs::remove_file(&path)?;
    file.write_all(bytes)?;
    file.rewind()?;
    Ok(file)
}

fn required_error(result: io::Result<()>) -> io::Result<io::Error> {
    match result {
        Err(error) => Ok(error),
        Ok(()) => Err(io::Error::other("expected descriptor operation to fail")),
    }
}

#[test]
fn reads_match_std_at_offsets_and_syscall_boundaries() -> io::Result<()> {
    for size in [0, 1, 65_535, 65_536, 65_537, 131_079] {
        let bytes: Vec<u8> = (0..size + 19).map(|n| (n % 251) as u8).collect();
        let mut native = fixture(&bytes, /*readable*/ true)?;
        let mut original = fixture(&bytes, /*readable*/ true)?;
        native.seek(SeekFrom::Start(7))?;
        original.seek(SeekFrom::Start(7))?;
        let fd = native.as_raw_fd();
        let mut actual = vec![0xa5; size];
        let mut expected = vec![0xa5; size];
        read_exact(&mut native, &mut actual)?;
        original.read_exact(&mut expected)?;
        assert_eq!(actual, expected);
        assert_eq!(actual, bytes[7..7 + size]);
        assert_eq!(native.stream_position()?, original.stream_position()?);
        assert_eq!(native.as_raw_fd(), fd);
        write_all(&mut native, &[0xde, 0xad])?;
        native.seek(SeekFrom::Current(-2))?;
        let mut tail = [0; 2];
        read_exact(&mut native, &mut tail)?;
        assert_eq!(tail, [0xde, 0xad]);
    }
    Ok(())
}

#[test]
fn eof_preserves_the_same_prefix_and_error_as_std() -> io::Result<()> {
    for present in [0, 1, 65_536, 65_537] {
        let bytes: Vec<u8> = (0..present).map(|n| (n % 251) as u8).collect();
        let mut native = fixture(&bytes, /*readable*/ true)?;
        let mut original = fixture(&bytes, /*readable*/ true)?;
        let mut actual = vec![0xa5; present + 7];
        let mut expected = actual.clone();
        let a = required_error(read_exact(&mut native, &mut actual))?;
        let b = required_error(original.read_exact(&mut expected))?;
        assert_eq!(a.kind(), io::ErrorKind::UnexpectedEof);
        assert_eq!(a.kind(), b.kind());
        assert_eq!(a.raw_os_error(), b.raw_os_error());
        assert_eq!(a.to_string(), b.to_string());
        assert_eq!(actual, expected);
        assert_eq!(native.stream_position()?, original.stream_position()?);
    }
    Ok(())
}

#[test]
fn write_only_descriptors_keep_empty_read_and_error_semantics() -> io::Result<()> {
    let mut native = fixture(&[1, 2, 3], /*readable*/ false)?;
    let mut original = fixture(&[1, 2, 3], /*readable*/ false)?;
    read_exact(&mut native, &mut [])?;
    original.read_exact(&mut [])?;
    let mut actual = [0xa5; 3];
    let mut expected = actual;
    let a = required_error(read_exact(&mut native, &mut actual))?;
    let b = required_error(original.read_exact(&mut expected))?;
    assert_eq!(a.kind(), b.kind());
    assert_eq!(a.raw_os_error(), b.raw_os_error());
    assert_eq!(actual, expected);
    assert_eq!(native.stream_position()?, 0);
    write_all(&mut native, &[4, 5, 6])?;
    assert_eq!(native.stream_position()?, 3);
    Ok(())
}

#[test]
fn nonblocking_short_read_returns_without_replaying_a_prefix() -> io::Result<()> {
    fn pair() -> io::Result<(File, UnixStream)> {
        let (reader, mut writer) = UnixStream::pair()?;
        reader.set_nonblocking(true)?;
        writer.write_all(&[1, 2, 3])?;
        Ok((File::from(OwnedFd::from(reader)), writer))
    }
    let (mut native, mut native_writer) = pair()?;
    let (mut original, mut original_writer) = pair()?;
    let mut actual = [0xa5; 7];
    let mut expected = actual;
    let a = required_error(read_exact(&mut native, &mut actual))?;
    let b = required_error(original.read_exact(&mut expected))?;
    assert_eq!(a.kind(), io::ErrorKind::WouldBlock);
    assert_eq!(a.kind(), b.kind());
    assert_eq!(a.raw_os_error(), b.raw_os_error());
    assert_eq!(actual, expected);
    native_writer.write_all(&[4, 5])?;
    original_writer.write_all(&[4, 5])?;
    let mut next_actual = [0; 2];
    let mut next_expected = [0; 2];
    read_exact(&mut native, &mut next_actual)?;
    original.read_exact(&mut next_expected)?;
    assert_eq!(next_actual, next_expected);
    assert_eq!(next_actual, [4, 5]);
    Ok(())
}
