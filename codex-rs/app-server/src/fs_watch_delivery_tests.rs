use super::*;
use crate::outgoing_message::OutgoingEnvelope;
use crate::outgoing_message::OutgoingMessage;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::time::timeout;

struct PendingWatchDelivery {
    manager: FsWatchManager,
    write_ack: oneshot::Sender<()>,
    _directory: TempDir,
    _outgoing_rx: mpsc::Receiver<OutgoingEnvelope>,
}

async fn pending_watch_delivery() -> PendingWatchDelivery {
    let directory = TempDir::new().expect("create watch directory");
    let path = directory.path().join("watched");
    std::fs::write(&path, "before").expect("create watched file");
    let path = AbsolutePathBuf::try_from(path).expect("absolute watched path");
    let (outgoing_tx, mut outgoing_rx) = mpsc::channel(/*buffer*/ 1);
    let outgoing = Arc::new(OutgoingMessageSender::new(
        outgoing_tx,
        codex_analytics::AnalyticsEventsClient::disabled(),
    ));
    let manager = FsWatchManager::new_with_file_watcher(
        outgoing,
        Arc::new(FileWatcher::new().expect("create real filesystem watcher")),
    );
    manager
        .watch(
            ConnectionId(73),
            FsWatchParams {
                watch_id: "blocked-delivery".to_string(),
                path: path.clone(),
            },
        )
        .await
        .expect("register watch");
    std::fs::write(path.as_path(), "after").expect("change watched file");

    let outgoing = timeout(Duration::from_secs(/*secs*/ 5), outgoing_rx.recv())
        .await
        .expect("watch notification should reach the outgoing queue")
        .expect("outgoing queue should remain open");
    let OutgoingEnvelope::ToConnection {
        connection_id,
        message,
        write_complete_tx,
    } = outgoing
    else {
        panic!("expected a targeted watch notification");
    };
    let OutgoingMessage::AppServerNotification(envelope) = message else {
        panic!("expected a server notification");
    };
    assert_eq!(connection_id, ConnectionId(73));
    assert_eq!(
        serde_json::to_value(envelope.notification).expect("serialize observed notification"),
        serde_json::to_value(ServerNotification::FsChanged(FsChangedNotification {
            watch_id: "blocked-delivery".to_string(),
            changed_paths: vec![path],
        }))
        .expect("serialize expected notification"),
    );
    let write_ack = write_complete_tx.expect("watch notification should await write completion");
    assert!(!write_ack.is_closed());
    PendingWatchDelivery {
        manager,
        write_ack,
        _directory: directory,
        _outgoing_rx: outgoing_rx,
    }
}

#[tokio::test(flavor = "current_thread")]
async fn unwatch_cancels_a_notification_waiting_for_write_completion() {
    let pending = pending_watch_delivery().await;
    // Keep both the transport queue and its acknowledgement sender alive.
    // The real unwatch call must end the watch task without either being dropped.
    let response = timeout(
        Duration::from_secs(/*secs*/ 5),
        pending.manager.unwatch(
            ConnectionId(73),
            FsUnwatchParams {
                watch_id: "blocked-delivery".to_string(),
            },
        ),
    )
    .await
    .expect("unwatch must interrupt blocked notification delivery")
    .expect("unwatch should succeed");
    assert_eq!(
        serde_json::to_value(response).expect("serialize unwatch response"),
        serde_json::json!({}),
    );
    assert!(pending.manager.state.lock().await.entries.is_empty());
    assert!(pending.write_ack.send(()).is_err());
}

#[tokio::test(flavor = "current_thread")]
async fn connection_close_cancels_a_notification_waiting_for_write_completion() {
    let mut pending = pending_watch_delivery().await;
    pending.manager.connection_closed(ConnectionId(73)).await;
    timeout(Duration::from_secs(/*secs*/ 5), pending.write_ack.closed())
        .await
        .expect("dropping the watch owner must interrupt blocked notification delivery");
    assert!(pending.manager.state.lock().await.entries.is_empty());
    assert!(pending.write_ack.send(()).is_err());
}
