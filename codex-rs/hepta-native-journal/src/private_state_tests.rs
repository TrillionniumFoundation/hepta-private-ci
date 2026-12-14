use std::io::ErrorKind;
use std::sync::mpsc;
use std::sync::mpsc::RecvTimeoutError;
use std::thread;
use std::time::Duration;

use pretty_assertions::assert_eq;
use rustix::fs::Mode;
use rustix::fs::OFlags;

use super::PrivateStateRoot;
use crate::error::ShellError;
use crate::test_support::tempdir;

#[test]
fn read_admission_rejects_fifo_without_waiting_for_a_writer() {
    let directory = tempdir().expect("private temporary directory");
    let root = PrivateStateRoot::open_existing(directory.path()).expect("private root");
    let leaf = std::ffi::OsStr::new("read-admission.fifo");
    rustix::fs::mkfifoat(root.directory.as_ref(), leaf, Mode::RUSR | Mode::WUSR)
        .expect("create private FIFO fixture");
    let path = directory.path().join(leaf);
    let reader_root = root.clone();
    let (sender, receiver) = mpsc::sync_channel(/*bound*/ 1);
    let reader = thread::spawn(move || {
        let result = reader_root.read_file(&path).map(|_| ());
        sender.send(result).expect("report read admission");
    });

    let result = receiver.recv_timeout(Duration::from_secs(/*secs*/ 2));
    // Keep a peer open until the reader is joined if admission regresses.
    // Cleanup must not leave a thread blocked on the fixture after the timeout.
    let cleanup_peer = if matches!(&result, Err(RecvTimeoutError::Timeout)) {
        Some(
            rustix::fs::openat(
                root.directory.as_ref(),
                leaf,
                OFlags::RDWR | OFlags::NONBLOCK | OFlags::NOFOLLOW | OFlags::CLOEXEC,
                Mode::empty(),
            )
            .expect("unblock a timed-out FIFO reader"),
        )
    } else {
        None
    };
    reader.join().expect("read admission thread");
    drop(cleanup_peer);

    match result
        .expect("read admission waited for a FIFO peer")
        .expect_err("FIFO must not be admitted as a regular file")
    {
        ShellError::Io(error) => assert_eq!(error.kind(), ErrorKind::PermissionDenied),
        error => panic!("unexpected FIFO admission error: {error}"),
    }
}
