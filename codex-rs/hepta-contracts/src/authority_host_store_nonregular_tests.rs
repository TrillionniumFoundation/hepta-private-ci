use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::FileTypeExt;
use std::sync::mpsc;
use std::sync::mpsc::RecvTimeoutError;

#[test]
fn frontier_read_rejects_fifo_without_waiting_or_repairing_the_entry() {
    let directory = tempfile::tempdir().expect("private directory");
    let root = test_directory(directory.path());
    let leaf = "frontier-read-admission.fifo";
    rustix::fs::mkfifoat(&root.directory, leaf, Mode::RUSR | Mode::WUSR)
        .expect("create private FIFO fixture");
    let reader_root = Arc::clone(&root);
    let (sender, receiver) = mpsc::sync_channel(/*bound*/ 1);
    let reader = std::thread::spawn(move || {
        let result = reader_root.open_private(leaf, OFlags::RDONLY).map(|_| ());
        sender.send(result).expect("report read admission");
    });
    let result = receiver.recv_timeout(Duration::from_secs(/*secs*/ 2));
    // Release a blocked reader before joining if admission ever regresses.
    // The failure remains a failure and leaves no worker on the fixture.
    let cleanup_peer = if matches!(&result, Err(RecvTimeoutError::Timeout)) {
        Some(
            rustix::fs::openat(
                &root.directory,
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
    assert_eq!(
        result.expect("read admission waited for a FIFO peer"),
        Err(AuthorityTrustError::Invalid)
    );
    assert!(
        std::fs::symlink_metadata(directory.path().join(leaf))
            .expect("original entry remains")
            .file_type()
            .is_fifo()
    );
}
