use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;
use tempfile::TempDir;

#[cfg(target_os = "linux")]
#[test]
fn non_regular_fifo_is_rejected_before_waiting_for_a_writer() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let status = std::process::Command::new("mkfifo")
        .arg(&source_path)
        .status()
        .expect("create FIFO");
    assert!(status.success());
    let codex_home = root.path().to_path_buf();
    let reader_path = source_path.clone();
    let (sender, receiver) = std::sync::mpsc::channel();
    let reader = std::thread::spawn(move || {
        let result = prepare_observed_session_import(
            &codex_home,
            ExternalAgentSessionMigration {
                path: reader_path,
                cwd: codex_home.clone(),
                title: None,
            },
            SessionMetadataMode::Embedded,
        )
        .map(|_| ())
        .map_err(|error| error.kind());
        sender.send(result).expect("send source result");
    });
    let early = receiver.recv_timeout(std::time::Duration::from_secs(/*secs*/ 5));
    // Linux permits O_RDWR on a FIFO without a peer. Release a regressed reader
    // before failing, so the test does not leave a blocked worker behind.
    let cleanup = if matches!(&early, Err(std::sync::mpsc::RecvTimeoutError::Timeout)) {
        Some(
            std::fs::OpenOptions::new()
                .read(true)
                .write(true)
                .open(&source_path)
                .expect("release a reader that opened the FIFO"),
        )
    } else {
        None
    };
    reader.join().expect("source reader");
    drop(cleanup);
    assert_eq!(
        early.expect("a FIFO must be refused without waiting for a writer"),
        Err(io::ErrorKind::InvalidData)
    );
}

#[cfg(unix)]
#[test]
fn regular_file_symlink_preserves_the_observation_and_display() {
    let root = TempDir::new().expect("tempdir");
    let source_path = root.path().join("source.jsonl");
    let link_path = root.path().join("source-link.jsonl");
    let raw = json!({"type":"user","cwd":root.path(),
        "timestamp":"2026-12-05T12:00:00Z",
        "message":{"content":"read the same regular file"}})
    .to_string();
    std::fs::write(&source_path, &raw).expect("write regular source");
    std::os::unix::fs::symlink(&source_path, &link_path).expect("link regular source");
    let capture = |path| {
        prepare_observed_session_import(
            root.path(),
            ExternalAgentSessionMigration {
                path,
                cwd: root.path().to_path_buf(),
                title: None,
            },
            SessionMetadataMode::Embedded,
        )
        .expect("capture regular source")
    };
    let direct = capture(source_path);
    let linked = capture(link_path);
    assert_eq!(
        linked.observation().source_path(),
        direct.observation().source_path()
    );
    assert_eq!(linked.observation().source_text(), raw);
    assert_eq!(
        linked.observation().content_sha256(),
        direct.observation().content_sha256()
    );
    assert_eq!(
        serde_json::to_value(
            &linked
                .pending_import()
                .expect("linked display")
                .session
                .rollout_items
        )
        .expect("serialize linked display"),
        serde_json::to_value(
            &direct
                .pending_import()
                .expect("direct display")
                .session
                .rollout_items
        )
        .expect("serialize direct display")
    );
}
