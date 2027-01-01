use super::open_artifact;
use pretty_assertions::assert_eq;
use std::io::Read;

#[test]
fn regular_artifact_bytes_remain_readable() {
    let directory = tempfile::tempdir().expect("temporary directory");
    let path = directory.path().join("head.json");
    std::fs::write(&path, b"pinned artifact bytes").expect("write artifact");
    let mut bytes = Vec::new();
    open_artifact(&path)
        .expect("regular artifact")
        .read_to_end(&mut bytes)
        .expect("read artifact");
    assert_eq!(bytes, b"pinned artifact bytes");
}

#[test]
fn directory_is_rejected() {
    let directory = tempfile::tempdir().expect("temporary directory");
    assert!(open_artifact(directory.path()).is_err());
}

#[cfg(unix)]
enum FifoPath {
    Direct,
    Symlink,
}

#[cfg(unix)]
fn assert_fifo_rejected(kind: FifoPath) {
    use std::ffi::CString;
    use std::os::unix::ffi::OsStrExt;
    use std::os::unix::fs::symlink;
    use std::sync::mpsc;
    use std::time::Duration;

    let directory = tempfile::tempdir().expect("temporary directory");
    let fifo = directory.path().join("head.fifo");
    let fifo_c = CString::new(fifo.as_os_str().as_bytes()).expect("FIFO path");
    // SAFETY: fifo_c is a live, NUL-terminated path in our private fixture directory.
    let status = unsafe {
        libc::mkfifo(fifo_c.as_ptr(), /*mode*/ 0o600)
    };
    assert_eq!(status, 0, "{}", std::io::Error::last_os_error());
    let path = match kind {
        FifoPath::Direct => fifo,
        FifoPath::Symlink => {
            let link = directory.path().join("head.json");
            symlink(&fifo, &link).expect("symlink to FIFO");
            link
        }
    };
    let (sender, receiver) = mpsc::channel();
    let reader = std::thread::spawn(move || {
        let result = open_artifact(&path)
            .map(|_| ())
            .map_err(|error| error.to_string());
        sender.send(result).expect("report open result");
    });
    let result = receiver
        .recv_timeout(Duration::from_secs(/*secs*/ 5))
        .expect("reject a FIFO without waiting for a writer");
    reader.join().expect("reader completed");
    assert_eq!(result, Err("artifact must be a regular file".to_owned()));
}

#[cfg(unix)]
#[test]
fn fifo_without_writer_is_rejected() {
    assert_fifo_rejected(FifoPath::Direct);
}

#[cfg(unix)]
#[test]
fn symlink_to_fifo_without_writer_is_rejected() {
    assert_fifo_rejected(FifoPath::Symlink);
}
