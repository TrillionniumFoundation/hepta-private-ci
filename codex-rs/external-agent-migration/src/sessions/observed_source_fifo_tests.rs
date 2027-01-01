use super::ExternalAgentSessionMigration;
use super::SessionMetadataMode;
use super::prepare_observed_session_import;
use pretty_assertions::assert_eq;
use std::io;
use std::process::Command;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use tempfile::TempDir;

#[test]
fn rejects_fifo_without_waiting_for_a_writer() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let created = Command::new("mkfifo")
        .arg(&source_path)
        .output()
        .expect("create a real FIFO");
    assert!(
        created.status.success(),
        "mkfifo failed: {}",
        String::from_utf8_lossy(&created.stderr)
    );

    // Keep the test driver bounded even if a regression blocks in open().
    // No writer is ever opened: a blocking read must not pass this test.
    let (sender, receiver) = mpsc::channel();
    let reader = thread::spawn(move || {
        let outcome = prepare_observed_session_import(
            root.path(),
            ExternalAgentSessionMigration {
                path: source_path,
                cwd: root.path().to_path_buf(),
                title: None,
            },
            SessionMetadataMode::Embedded,
        )
        .map(|_| ())
        .map_err(|error| error.kind());
        sender.send(outcome).expect("return FIFO import result");
    });
    let outcome = receiver
        .recv_timeout(Duration::from_secs(/*secs*/ 5))
        .expect("FIFO import must return without waiting for a writer");
    reader.join().expect("FIFO import worker");
    assert_eq!(outcome, Err(io::ErrorKind::InvalidData));
}
