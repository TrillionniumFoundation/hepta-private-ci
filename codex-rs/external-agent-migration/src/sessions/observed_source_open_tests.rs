use super::ExternalAgentSessionMigration;
use super::SessionMetadataMode;
use super::prepare_observed_session_import;
use pretty_assertions::assert_eq;
use std::ffi::CString;
use std::fs::OpenOptions;
use std::io;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::OpenOptionsExt;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

#[test]
fn observation_rejects_fifo_without_waiting_for_a_writer() {
    let root = tempfile::tempdir().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let fifo_path = CString::new(source_path.as_os_str().as_bytes()).expect("FIFO path");
    // SAFETY: fifo_path is a live, NUL-terminated pathname and the mode is valid.
    let created = unsafe {
        libc::mkfifo(fifo_path.as_ptr(), /*mode*/ 0o600)
    };
    assert_eq!(created, 0, "create FIFO fixture");

    let codex_home = root.path().to_path_buf();
    let import_path = source_path.clone();
    let (result_tx, result_rx) = mpsc::channel();
    let worker = thread::spawn(move || {
        let result = prepare_observed_session_import(
            &codex_home,
            ExternalAgentSessionMigration {
                path: import_path,
                cwd: codex_home.clone(),
                title: None,
            },
            SessionMetadataMode::Embedded,
        )
        .map(drop);
        result_tx.send(result).expect("import result receiver");
    });

    let result = match result_rx.recv_timeout(Duration::from_secs(/*secs*/ 2)) {
        Ok(result) => result,
        Err(error) => {
            // Release a regressed blocking reader so a failed assertion leaves no stuck thread.
            let writer = OpenOptions::new()
                .write(true)
                .custom_flags(libc::O_NONBLOCK)
                .open(&source_path);
            let cleanup = result_rx.recv_timeout(Duration::from_secs(/*secs*/ 2));
            drop(writer);
            if cleanup.is_ok() {
                worker.join().expect("released import worker");
            }
            panic!("observation waited for a FIFO writer: {error}");
        }
    };
    worker.join().expect("import worker");

    let error = result.expect_err("a FIFO is not an admissible observation source");
    assert_eq!(error.kind(), io::ErrorKind::InvalidData);
    assert_eq!(
        error.to_string(),
        "observation source is not a bounded regular file"
    );
}
