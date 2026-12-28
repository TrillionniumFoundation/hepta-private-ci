use super::run_stdio_outbound_loop;
use crate::OutgoingError;
use crate::OutgoingMessage;
use crate::OutgoingWriteTracker;
use crate::QueuedOutgoingMessage;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::RequestId;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::future::Future;
use std::io;
use std::pin::Pin;
use std::sync::Arc;
use std::sync::Mutex;
use std::task::Context;
use std::task::Poll;
use tokio::io::AsyncWrite;
use tokio::sync::mpsc;
use tokio::sync::oneshot;

struct FlushGateWriter {
    bytes: Arc<Mutex<Vec<u8>>>,
    flush: oneshot::Receiver<io::Result<()>>,
}

impl AsyncWrite for FlushGateWriter {
    fn poll_write(
        self: Pin<&mut Self>,
        _context: &mut Context<'_>,
        bytes: &[u8],
    ) -> Poll<io::Result<usize>> {
        self.bytes
            .lock()
            .expect("fixture bytes")
            .extend_from_slice(bytes);
        Poll::Ready(Ok(bytes.len()))
    }

    fn poll_flush(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        match Pin::new(&mut self.flush).poll(context) {
            Poll::Ready(Ok(result)) => Poll::Ready(result),
            Poll::Ready(Err(_)) => Poll::Ready(Err(io::ErrorKind::BrokenPipe.into())),
            Poll::Pending => Poll::Pending,
        }
    }

    fn poll_shutdown(self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        self.poll_flush(context)
    }
}

fn reply(tracker: &OutgoingWriteTracker, requested: oneshot::Sender<()>) -> QueuedOutgoingMessage {
    QueuedOutgoingMessage {
        message: OutgoingMessage::Error(OutgoingError {
            id: RequestId::Integer(37),
            error: JSONRPCErrorError {
                code: -32000,
                message: "final reply".to_owned(),
                data: None,
            },
        }),
        write_complete_tx: Some(tracker.track(Some(requested))),
    }
}

#[tokio::test(flavor = "current_thread")]
async fn stdio_write_loop_acknowledges_only_after_the_original_flush_completes() {
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, mut requested_rx) = oneshot::channel();
    let (writer_tx, writer_rx) = mpsc::channel(/*buffer*/ 1);
    writer_tx
        .try_send(reply(&tracker, requested_tx))
        .expect("enqueue original reply");
    drop(writer_tx);
    let bytes = Arc::new(Mutex::new(Vec::new()));
    let (flush_tx, flush_rx) = oneshot::channel();
    let mut writer = Box::pin(run_stdio_outbound_loop(
        FlushGateWriter {
            bytes: Arc::clone(&bytes),
            flush: flush_rx,
        },
        writer_rx,
    ));
    let mut drain = Box::pin(tracker.wait_for_all_writes());
    assert!(futures::poll!(writer.as_mut()).is_pending());
    assert_eq!(
        serde_json::from_slice::<serde_json::Value>(&bytes.lock().expect("written bytes"))
            .expect("actual JSON-RPC serialization"),
        json!({"id": 37, "error": {"code": -32000, "message": "final reply"}})
    );
    assert_eq!(
        requested_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    );
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Pending);
    flush_tx
        .send(Ok(()))
        .expect("release original writer flush");
    assert!(matches!(
        futures::poll!(writer.as_mut()),
        Poll::Ready(Ok(()))
    ));
    assert_eq!(requested_rx.try_recv(), Ok(()));
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Ready(true));
}

#[tokio::test(flavor = "current_thread")]
async fn failed_stdio_flush_drops_original_ack_and_reports_incomplete_drain() {
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, mut requested_rx) = oneshot::channel();
    let (writer_tx, writer_rx) = mpsc::channel(/*buffer*/ 1);
    writer_tx
        .try_send(reply(&tracker, requested_tx))
        .expect("enqueue original reply");
    drop(writer_tx);
    let (flush_tx, flush_rx) = oneshot::channel();
    let mut writer = Box::pin(run_stdio_outbound_loop(
        FlushGateWriter {
            bytes: Arc::new(Mutex::new(Vec::new())),
            flush: flush_rx,
        },
        writer_rx,
    ));
    assert!(futures::poll!(writer.as_mut()).is_pending());
    flush_tx
        .send(Err(io::ErrorKind::BrokenPipe.into()))
        .expect("fail actual flush boundary");
    assert!(matches!(
        futures::poll!(writer.as_mut()),
        Poll::Ready(Err(error)) if error.kind() == io::ErrorKind::BrokenPipe
    ));
    assert_eq!(
        requested_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Closed)
    );
    assert!(!tracker.wait_for_all_writes().await);
}
