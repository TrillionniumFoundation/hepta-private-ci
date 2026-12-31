use super::NativeJournalReader;
use pretty_assertions::assert_eq;
use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

static NEXT_FILE: AtomicU64 = AtomicU64::new(/*v*/ 0);

fn fixture(bytes: &[u8]) -> io::Result<File> {
    let tick = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(io::Error::other)?
        .as_nanos();
    let path = std::env::temp_dir().join(format!(
        "hepta-native-journal-read-{}-{tick}-{}",
        std::process::id(),
        NEXT_FILE.fetch_add(/*val*/ 1, Ordering::Relaxed)
    ));
    let mut file = OpenOptions::new()
        .read(true)
        .write(true)
        .create_new(true)
        .open(&path)?;
    std::fs::remove_file(path)?;
    file.write_all(bytes)?;
    file.rewind()?;
    Ok(file)
}

#[test]
fn partial_reads_preserve_offsets_and_buffer_tail_at_syscall_boundaries() -> io::Result<()> {
    for size in [0, 1, 65_535, 65_536, 65_537, 131_079] {
        let bytes: Vec<u8> = (0..size + 19).map(|n| (n % 251) as u8).collect();
        let mut reader = NativeJournalReader(fixture(&bytes)?);
        reader.0.seek(SeekFrom::Start(7))?;
        let descriptor = reader.0.as_raw_fd();
        let mut actual = vec![0xa5; size];
        let count = reader.read(&mut actual)?;
        assert_eq!(count == 0, size == 0);
        assert!(count <= size.min(65_536));
        assert_eq!(&actual[..count], &bytes[7..7 + count]);
        assert!(actual[count..].iter().all(|byte| *byte == 0xa5));
        assert_eq!(
            (reader.0.stream_position()?, reader.0.as_raw_fd()),
            (7 + count as u64, descriptor)
        );
        let mut tail = Vec::new();
        reader.read_to_end(&mut tail)?;
        assert_eq!(tail, bytes[7 + count..]);
        assert_eq!(reader.read(&mut [0xa5; 3])?, 0);
    }
    Ok(())
}

#[test]
fn nonblocking_short_read_returns_prefix_before_would_block() -> io::Result<()> {
    let (input, mut writer) = UnixStream::pair()?;
    input.set_nonblocking(/*nonblocking*/ true)?;
    let mut reader = NativeJournalReader(File::from(OwnedFd::from(input)));
    writer.write_all(&[1, 2, 3])?;
    let mut buffer = [0xa5; 7];
    assert_eq!(reader.read(&mut buffer)?, 3);
    assert_eq!(buffer, [1, 2, 3, 0xa5, 0xa5, 0xa5, 0xa5]);
    let before = buffer;
    let error = reader
        .read(&mut buffer)
        .expect_err("live peer has no new bytes");
    assert_eq!((error.kind(), buffer), (io::ErrorKind::WouldBlock, before));
    writer.write_all(&[4, 5])?;
    assert_eq!(reader.read(&mut [])?, 0);
    assert_eq!(reader.read(&mut buffer)?, 2);
    assert_eq!(buffer, [4, 5, 3, 0xa5, 0xa5, 0xa5, 0xa5]);
    drop(writer);
    assert_eq!(reader.read(&mut buffer)?, 0);
    Ok(())
}

#[test]
fn descriptor_errors_preserve_buffer_and_live_handle() -> io::Result<()> {
    let mut reader = NativeJournalReader(File::open(std::env::temp_dir())?);
    let mut original = File::open(std::env::temp_dir())?;
    let descriptor = reader.0.as_raw_fd();
    let mut actual = [0xa5; 8];
    let mut expected = actual;
    let a = reader
        .read(&mut actual)
        .expect_err("directory cannot supply journal bytes");
    let b = original
        .read(&mut expected)
        .expect_err("original directory read fails");
    assert_eq!(
        (a.kind(), a.raw_os_error(), a.to_string(), actual),
        (b.kind(), b.raw_os_error(), b.to_string(), expected)
    );
    assert_eq!(
        (reader.0.as_raw_fd(), reader.0.metadata()?.is_dir()),
        (descriptor, true)
    );
    Ok(())
}

#[test]
fn buffered_replay_preserves_bounded_lines_and_incomplete_tail() -> io::Result<()> {
    let bytes = b"first\nsecond\r\nlast";
    let mut native = BufReader::new(NativeJournalReader(fixture(bytes)?));
    let mut original = BufReader::new(fixture(bytes)?);
    for limit in [6, 8, 7, 7] {
        let mut actual = Vec::new();
        let mut expected = Vec::new();
        let a = (&mut native).take(limit).read_until(b'\n', &mut actual)?;
        let b = (&mut original)
            .take(limit)
            .read_until(b'\n', &mut expected)?;
        assert_eq!((a, actual), (b, expected));
    }
    Ok(())
}
