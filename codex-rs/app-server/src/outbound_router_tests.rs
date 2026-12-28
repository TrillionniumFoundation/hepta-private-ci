use super::OutboundControlEvent;
use super::drain_and_disconnect;
use super::run_outbound_router;
use crate::outgoing_message::ConnectionId;
use crate::outgoing_message::OutgoingEnvelope;
use crate::outgoing_message::OutgoingMessage;
use crate::outgoing_message::QueuedOutgoingMessage;
use crate::transport::OutboundConnectionState;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::RequestId;
use codex_app_server_transport::OutgoingError;
use pretty_assertions::assert_eq;
use std::collections::HashMap;
use std::collections::HashSet;
use std::sync::Arc;
use std::sync::RwLock;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;
use tokio_util::task::AbortOnDropHandle;

const CASE_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 2);

fn opened(
    writer: mpsc::Sender<QueuedOutgoingMessage>,
    disconnect: &CancellationToken,
) -> OutboundControlEvent {
    OutboundControlEvent::Opened {
        connection_id: ConnectionId(7),
        writer,
        disconnect_sender: Some(disconnect.clone()),
        initialized: Arc::new(AtomicBool::new(true)),
        experimental_api_enabled: Arc::new(AtomicBool::new(false)),
        opted_out_notification_methods: Arc::new(RwLock::new(HashSet::new())),
    }
}

fn final_reply(id: i64, write_complete_tx: Option<oneshot::Sender<()>>) -> OutgoingEnvelope {
    OutgoingEnvelope::ToConnection {
        connection_id: ConnectionId(7),
        message: OutgoingMessage::Error(OutgoingError {
            id: RequestId::Integer(id),
            error: JSONRPCErrorError {
                code: -32000,
                message: format!("final reply {id}"),
                data: None,
            },
        }),
        write_complete_tx,
    }
}

fn assert_reply(message: &OutgoingMessage, id: i64) {
    let OutgoingMessage::Error(error) = message else {
        panic!("final reply changed its message kind");
    };
    assert_eq!(error.id, RequestId::Integer(id));
    assert_eq!(error.error.code, -32000);
    assert_eq!(error.error.message, format!("final reply {id}"));
    assert_eq!(error.error.data, None);
}

#[tokio::test]
async fn closed_control_channel_drains_final_reply_before_disconnect() {
    let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 2);
    let (outgoing_tx, outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, mut writer_rx) = mpsc::channel(/*buffer*/ 2);
    let disconnect = CancellationToken::new();
    control_tx
        .send(opened(writer_tx, &disconnect))
        .await
        .expect("register connection");
    outgoing_tx
        .send(final_reply(11, None))
        .await
        .expect("queue admitted reply");
    // Both channels are ready before the router starts. Its original biased
    // control selection must reach closure before it polls the queued reply.
    drop(control_tx);
    drop(outgoing_tx);
    let router = AbortOnDropHandle::new(tokio::spawn(run_outbound_router(control_rx, outgoing_rx)));
    let queued = timeout(CASE_TIMEOUT, writer_rx.recv())
        .await
        .expect("route reply deadline")
        .expect("queued reply");
    assert_reply(&queued.message, 11);
    assert!(!disconnect.is_cancelled());
    assert!(!router.is_finished());
    queued
        .write_complete_tx
        .expect("last socket write must be acknowledged")
        .send(())
        .expect("router is waiting");
    assert!(
        timeout(CASE_TIMEOUT, router)
            .await
            .expect("router deadline")
            .expect("router join")
    );
    assert!(disconnect.is_cancelled());
}

#[tokio::test(flavor = "current_thread")]
async fn final_write_tracking_preserves_requested_write_acknowledgements() {
    let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 2);
    let (outgoing_tx, outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, mut writer_rx) = mpsc::channel(/*buffer*/ 2);
    let disconnect = CancellationToken::new();
    let (requested_tx, mut requested_rx) = oneshot::channel();
    control_tx
        .send(opened(writer_tx, &disconnect))
        .await
        .expect("register connection");
    outgoing_tx
        .send(final_reply(21, Some(requested_tx)))
        .await
        .expect("queue acknowledged reply");
    outgoing_tx
        .send(final_reply(22, None))
        .await
        .expect("queue final reply");
    drop(control_tx);
    drop(outgoing_tx);
    let mut router = Box::pin(run_outbound_router(control_rx, outgoing_rx));
    assert!(futures::poll!(router.as_mut()).is_pending());
    let first = writer_rx.try_recv().expect("first reply routed");
    let last = writer_rx.try_recv().expect("last reply routed");
    assert_reply(&first.message, 21);
    assert_reply(&last.message, 22);
    assert!(matches!(
        requested_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    ));
    assert!(!disconnect.is_cancelled());

    // Poll the final drain before giving any asynchronous relay a chance to run.
    // A completed first write must survive cleanup triggered by the later write.
    first
        .write_complete_tx
        .expect("first transport acknowledgement")
        .send(())
        .expect("requested receiver alive");
    last.write_complete_tx
        .expect("final transport acknowledgement")
        .send(())
        .expect("last receiver alive");
    assert_eq!(
        futures::poll!(router.as_mut()),
        std::task::Poll::Ready(true)
    );
    assert_eq!(requested_rx.try_recv(), Ok(()));
    assert!(disconnect.is_cancelled());
}

#[derive(Clone, Copy, Debug)]
enum Removal {
    Closed,
    Forced,
    Slow,
}

#[tokio::test(flavor = "current_thread")]
async fn completed_write_ack_survives_closed_forced_and_slow_connection_removal() {
    for removal in [Removal::Closed, Removal::Forced, Removal::Slow] {
        for complete_before_removal in [false, true] {
            let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 2);
            let (outgoing_tx, outgoing_rx) = mpsc::channel(/*buffer*/ 2);
            let (writer_tx, mut writer_rx) = mpsc::channel(/*buffer*/ 1);
            let disconnect = CancellationToken::new();
            let (requested_tx, mut requested_rx) = oneshot::channel();
            control_tx
                .send(opened(writer_tx, &disconnect))
                .await
                .expect("register connection");
            outgoing_tx
                .send(final_reply(51, Some(requested_tx)))
                .await
                .expect("queue acknowledged reply");
            let mut router = Box::pin(run_outbound_router(control_rx, outgoing_rx));
            assert!(futures::poll!(router.as_mut()).is_pending());
            let queued = writer_rx.try_recv().expect("actual writer owns the reply");
            assert_reply(&queued.message, 51);
            let mut completion = queued.write_complete_tx;
            if complete_before_removal {
                completion
                    .take()
                    .expect("requested completion")
                    .send(())
                    .expect("requested receiver alive");
            }

            match removal {
                Removal::Closed => {
                    control_tx
                        .try_send(OutboundControlEvent::Closed {
                            connection_id: ConnectionId(7),
                        })
                        .expect("queue closed");
                }
                Removal::Forced => {
                    control_tx
                        .try_send(OutboundControlEvent::DisconnectAll)
                        .expect("queue forced disconnect");
                }
                Removal::Slow => {
                    // Capacity one: the second reply fills the writer queue; the
                    // third invokes the existing slow-client removal policy.
                    outgoing_tx
                        .try_send(final_reply(52, None))
                        .expect("queue second reply");
                    outgoing_tx
                        .try_send(final_reply(53, None))
                        .expect("queue overflowing reply");
                }
            }
            assert!(futures::poll!(router.as_mut()).is_pending());
            match removal {
                Removal::Closed => {}
                Removal::Forced | Removal::Slow => assert!(disconnect.is_cancelled()),
            }
            if !complete_before_removal {
                completion
                    .take()
                    .expect("writer retains completion after routing removal")
                    .send(())
                    .expect("requested receiver remains alive");
            }
            // No scheduling hop is allowed between physical completion, removal
            // and this observation of the original caller's acknowledgement.
            assert_eq!(
                requested_rx.try_recv(),
                Ok(()),
                "{removal:?}, before={complete_before_removal}"
            );
            drop(control_tx);
            drop(outgoing_tx);
            assert!(
                timeout(CASE_TIMEOUT, router)
                    .await
                    .expect("router cleanup deadline")
            );
        }
    }
}

#[tokio::test]
async fn missing_final_write_ack_reports_incomplete_drain() {
    let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 2);
    let (outgoing_tx, outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, mut writer_rx) = mpsc::channel(/*buffer*/ 2);
    let disconnect = CancellationToken::new();
    let (requested_tx, requested_rx) = oneshot::channel();
    control_tx
        .send(opened(writer_tx, &disconnect))
        .await
        .expect("register connection");
    outgoing_tx
        .send(final_reply(31, Some(requested_tx)))
        .await
        .expect("queue final reply");
    drop(control_tx);
    drop(outgoing_tx);
    let router = AbortOnDropHandle::new(tokio::spawn(run_outbound_router(control_rx, outgoing_rx)));
    let queued = timeout(CASE_TIMEOUT, writer_rx.recv())
        .await
        .expect("reply deadline")
        .expect("queued reply");
    assert_reply(&queued.message, 31);
    assert!(!disconnect.is_cancelled());
    drop(queued);
    assert!(
        timeout(CASE_TIMEOUT, requested_rx)
            .await
            .expect("requested acknowledgement deadline")
            .is_err()
    );
    assert!(
        !timeout(CASE_TIMEOUT, router)
            .await
            .expect("router deadline")
            .expect("router join")
    );
    assert!(disconnect.is_cancelled());
}

#[tokio::test]
async fn blocked_final_write_deadline_never_reports_complete() {
    let (outgoing_tx, mut outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, _writer_rx) = mpsc::channel(/*buffer*/ 2);
    let disconnect = CancellationToken::new();
    let mut connections = HashMap::from([(
        ConnectionId(7),
        OutboundConnectionState::new(
            writer_tx,
            Arc::new(AtomicBool::new(true)),
            Arc::new(AtomicBool::new(false)),
            Arc::new(RwLock::new(HashSet::new())),
            Some(disconnect.clone()),
        ),
    )]);
    outgoing_tx
        .send(final_reply(41, None))
        .await
        .expect("queue final reply");
    drop(outgoing_tx);
    assert!(
        !timeout(
            CASE_TIMEOUT,
            drain_and_disconnect(&mut outgoing_rx, &mut connections, Duration::ZERO),
        )
        .await
        .expect("finite drain deadline")
    );
    assert!(disconnect.is_cancelled());
    assert!(connections.is_empty());
}

#[tokio::test]
async fn final_flush_full_writer_queue_never_reports_complete() {
    let (outgoing_tx, mut outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, mut writer_rx) = mpsc::channel(/*buffer*/ 1);
    let disconnect = CancellationToken::new();
    let OutgoingEnvelope::ToConnection { message, .. } = final_reply(61, None) else {
        panic!("prefill must target the same connection");
    };
    writer_tx
        .try_send(QueuedOutgoingMessage::new(message))
        .expect("fill the writer queue before the final flush");
    let mut connections = HashMap::from([(
        ConnectionId(7),
        OutboundConnectionState::new(
            writer_tx,
            Arc::new(AtomicBool::new(true)),
            Arc::new(AtomicBool::new(false)),
            Arc::new(RwLock::new(HashSet::new())),
            Some(disconnect.clone()),
        ),
    )]);
    let (requested_tx, requested_rx) = oneshot::channel();
    outgoing_tx
        .send(final_reply(62, Some(requested_tx)))
        .await
        .expect("admit the final reply before closing outgoing admission");
    drop(outgoing_tx);

    let complete = timeout(
        CASE_TIMEOUT,
        drain_and_disconnect(&mut outgoing_rx, &mut connections, CASE_TIMEOUT),
    )
    .await
    .expect("a rejected final writer queue must finish without waiting for an ACK");
    assert!(!complete);
    assert!(disconnect.is_cancelled());
    assert!(connections.is_empty());
    assert!(
        timeout(CASE_TIMEOUT, requested_rx)
            .await
            .expect("the rejected reply drops its physical-write completion")
            .is_err()
    );
    let prefilled = writer_rx
        .try_recv()
        .expect("the original queued message remains");
    assert_reply(&prefilled.message, 61);
    assert!(matches!(
        writer_rx.try_recv(),
        Err(mpsc::error::TryRecvError::Disconnected)
    ));
}

#[tokio::test]
async fn final_flush_closed_writer_queue_never_reports_complete() {
    let (outgoing_tx, mut outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, writer_rx) = mpsc::channel(/*buffer*/ 1);
    drop(writer_rx);
    let disconnect = CancellationToken::new();
    let mut connections = HashMap::from([(
        ConnectionId(7),
        OutboundConnectionState::new(
            writer_tx,
            Arc::new(AtomicBool::new(true)),
            Arc::new(AtomicBool::new(false)),
            Arc::new(RwLock::new(HashSet::new())),
            Some(disconnect.clone()),
        ),
    )]);
    let (requested_tx, requested_rx) = oneshot::channel();
    outgoing_tx
        .send(final_reply(72, Some(requested_tx)))
        .await
        .expect("admit the final reply before the writer rejection is observed");
    drop(outgoing_tx);

    let complete = timeout(
        CASE_TIMEOUT,
        drain_and_disconnect(&mut outgoing_rx, &mut connections, CASE_TIMEOUT),
    )
    .await
    .expect("a closed final writer queue must finish without waiting for an ACK");
    assert!(!complete);
    assert!(disconnect.is_cancelled());
    assert!(connections.is_empty());
    assert!(
        timeout(CASE_TIMEOUT, requested_rx)
            .await
            .expect("the rejected reply drops its physical-write completion")
            .is_err()
    );
}

#[tokio::test]
async fn final_flush_to_a_missing_destination_never_reports_complete() {
    let (outgoing_tx, mut outgoing_rx) = mpsc::channel(/*buffer*/ 1);
    let (requested_tx, requested_rx) = oneshot::channel();
    outgoing_tx
        .send(final_reply(81, Some(requested_tx)))
        .await
        .expect("admit a final reply before destination removal is observed");
    drop(outgoing_tx);
    let mut connections = HashMap::new();
    assert!(
        !timeout(
            CASE_TIMEOUT,
            drain_and_disconnect(&mut outgoing_rx, &mut connections, CASE_TIMEOUT),
        )
        .await
        .expect("missing destination drain deadline")
    );
    assert!(
        timeout(CASE_TIMEOUT, requested_rx)
            .await
            .expect("original caller is released")
            .is_err()
    );
    assert!(connections.is_empty());
}

#[tokio::test]
async fn final_drain_cannot_hide_an_earlier_dropped_write_behind_later_success() {
    let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 2);
    let (outgoing_tx, outgoing_rx) = mpsc::channel(/*buffer*/ 2);
    let (writer_tx, mut writer_rx) = mpsc::channel(/*buffer*/ 2);
    let disconnect = CancellationToken::new();
    let (requested_tx, requested_rx) = oneshot::channel();
    control_tx
        .send(opened(writer_tx, &disconnect))
        .await
        .expect("register actual writer");
    outgoing_tx
        .send(final_reply(91, Some(requested_tx)))
        .await
        .expect("queue first actual write");
    outgoing_tx
        .send(final_reply(92, None))
        .await
        .expect("queue later actual write");
    drop(control_tx);
    drop(outgoing_tx);
    let router = AbortOnDropHandle::new(tokio::spawn(run_outbound_router(control_rx, outgoing_rx)));
    let first = timeout(CASE_TIMEOUT, writer_rx.recv())
        .await
        .expect("first queue deadline")
        .expect("first writer-owned message");
    let last = timeout(CASE_TIMEOUT, writer_rx.recv())
        .await
        .expect("last queue deadline")
        .expect("last writer-owned message");
    drop(first);
    last.write_complete_tx
        .expect("actual later completion")
        .send(())
        .expect("complete later socket write");
    assert!(requested_rx.await.is_err());
    assert!(
        !timeout(CASE_TIMEOUT, router)
            .await
            .expect("failed drain deadline")
            .expect("router join")
    );
    assert!(disconnect.is_cancelled());
}
