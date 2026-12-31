use std::fs::File;
use std::fs::OpenOptions;
use std::io;
use std::sync::Arc;
use std::sync::mpsc;
use std::time::Duration;

use pretty_assertions::assert_eq;
use tempfile::tempdir;
use tokio::sync::oneshot;
use tokio::time::timeout;

use super::FileReadBlock;
use super::FileReadHandleManager;
use super::read_block_at;

#[test]
fn failed_old_read_keeps_reopened_handle() {
    let directory = tempdir().unwrap();
    let old_path = directory.path().join("old");
    let new_path = directory.path().join("new");
    std::fs::write(&old_path, b"old").unwrap();
    std::fs::write(&new_path, b"new").unwrap();
    // A write-only real descriptor makes the queued positional read fail.
    let old = OpenOptions::new().write(true).open(&old_path).unwrap();
    let replacement = File::open(&new_path).unwrap();
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .max_blocking_threads(/*val*/ 1)
        .build()
        .unwrap();

    runtime.block_on(async move {
        let limit = Duration::from_secs(/*secs*/ 5);
        let manager = FileReadHandleManager::default();
        manager
            .open("reused".to_string(), tokio::fs::File::from_std(old))
            .await
            .unwrap();
        let old_file = {
            let handles = manager.handles.lock().await;
            Arc::clone(handles.get("reused").unwrap())
        };
        let expected_error = read_block_at(&old_file, /*offset*/ 0, /*len*/ 1).unwrap_err();

        let (started_tx, started_rx) = oneshot::channel();
        let (release_tx, release_rx) = mpsc::channel();
        let blocker = tokio::task::spawn_blocking(move || {
            started_tx.send(()).unwrap();
            release_rx.recv_timeout(limit).unwrap();
        });
        timeout(limit, started_rx).await.unwrap().unwrap();
        let read_manager = manager.clone();
        let old_read = tokio::spawn(async move {
            read_manager
                .read_block("reused", /*offset*/ 0, /*len*/ 1)
                .await
        });

        // The map and this test own two references. A third proves that the
        // actual read captured the old descriptor while the sole worker is held.
        timeout(limit, async {
            while Arc::strong_count(&old_file) < 3 {
                tokio::task::yield_now().await;
            }
        })
        .await
        .unwrap();
        manager.close("reused").await;
        manager
            .open(
                "reused".to_string(),
                tokio::fs::File::from_std(replacement),
            )
            .await
            .unwrap();
        release_tx.send(()).unwrap();
        timeout(limit, blocker).await.unwrap().unwrap();

        let error = timeout(limit, old_read)
            .await
            .unwrap()
            .unwrap()
            .unwrap_err();
        assert_eq!(
            (error.kind(), error.raw_os_error(), error.to_string()),
            (
                expected_error.kind(),
                expected_error.raw_os_error(),
                expected_error.to_string(),
            )
        );
        let block = timeout(
            limit,
            manager.read_block("reused", /*offset*/ 0, /*len*/ 4),
        )
        .await
        .unwrap()
        .unwrap();
        assert_eq!(
            block,
            FileReadBlock {
                bytes: b"new".to_vec(),
                eof: true,
            }
        );
    });
}

#[tokio::test]
async fn failed_current_read_still_closes_its_handle() {
    let directory = tempdir().unwrap();
    let path = directory.path().join("write-only");
    std::fs::write(&path, b"old").unwrap();
    let file = OpenOptions::new().write(true).open(path).unwrap();
    let manager = FileReadHandleManager::default();
    manager
        .open("failed".to_string(), tokio::fs::File::from_std(file))
        .await
        .unwrap();
    let error = timeout(
        Duration::from_secs(/*secs*/ 5),
        manager.read_block("failed", /*offset*/ 0, /*len*/ 1),
    )
    .await
    .unwrap()
    .unwrap_err();
    assert!(error.raw_os_error().is_some());
    let next_error = manager
        .read_block("failed", /*offset*/ 0, /*len*/ 1)
        .await
        .unwrap_err();
    assert_eq!(next_error.kind(), io::ErrorKind::NotFound);
}
