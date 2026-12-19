use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use anyhow::Context;
use codex_analytics::AnalyticsEventsClient;
use codex_app_server_protocol::RequestId;
use codex_utils_pty::ProcessDriver;
use codex_utils_pty::spawn_from_driver;
use pretty_assertions::assert_eq;
use tokio::sync::broadcast;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use super::*;
use crate::outgoing_message::OutgoingEnvelope;
use crate::outgoing_message::OutgoingMessage;
use crate::request_processors::process_exec_processor::registry::ConnectionProcessHandle;
use crate::request_processors::process_exec_processor::registry::ProcessRegistry;

struct BackpressuredProcess {
    registry: Arc<ProcessRegistry>,
    key: ConnectionProcessHandle,
    owner: Weak<ProcessHandle>,
    control_tx: mpsc::Sender<ProcessControlRequest>,
    write_response_rx: oneshot::Receiver<Result<(), JSONRPCErrorError>>,
    writer_rx: mpsc::Receiver<Vec<u8>>,
    driver_exit_tx: Option<oneshot::Sender<i32>>,
    outgoing_rx: mpsc::Receiver<OutgoingEnvelope>,
    task: Option<tokio::task::JoinHandle<()>>,
    cleanup_requests: Arc<AtomicUsize>,
}

impl BackpressuredProcess {
    async fn start(expiration: ExecExpiration) -> anyhow::Result<Self> {
        let registry = Arc::new(ProcessRegistry::default());
        let key = ConnectionProcessHandle {
            connection_id: ConnectionId(131),
            process_handle: "blocked-stdin".to_string(),
        };
        let (control_tx, control_rx) = mpsc::channel(/*buffer*/ 1);
        let guard = registry
            .admit(key.clone(), control_tx.clone())
            .map_err(|error| anyhow::anyhow!(error.message))?;
        let (writer_tx, writer_rx) = mpsc::channel(/*buffer*/ 1);
        writer_tx
            .try_send(b"reserved writer slot".to_vec())
            .context("failed to fill the original writer queue")?;
        let (output_tx, output_rx) = broadcast::channel(/*capacity*/ 1);
        let (driver_exit_tx, driver_exit_rx) = oneshot::channel();
        let cleanup_requests = Arc::new(AtomicUsize::new(/*v*/ 0));
        let observed_cleanup_requests = Arc::clone(&cleanup_requests);
        let spawned = spawn_from_driver(ProcessDriver {
            writer_tx,
            stdout_rx: output_rx,
            stderr_rx: None,
            exit_rx: driver_exit_rx,
            terminator: Some(Box::new(move || {
                observed_cleanup_requests.fetch_add(/*val*/ 1, Ordering::SeqCst);
            })),
            writer_handle: None,
            resizer: None,
            #[cfg(windows)]
            tty: false,
        });
        drop(output_tx);
        let session = Arc::clone(
            guard
                .registration()
                .owner
                .get_or_init(|| Arc::new(spawned.session)),
        );
        let owner = Arc::downgrade(&session);
        let (outgoing_tx, outgoing_rx) = mpsc::channel(/*buffer*/ 1);
        let task = tokio::spawn(run_process(RunProcessParams {
            outgoing: Arc::new(OutgoingMessageSender::new(
                outgoing_tx,
                AnalyticsEventsClient::disabled(),
            )),
            request_id: ConnectionRequestId {
                connection_id: key.connection_id,
                request_id: RequestId::Integer(1),
            },
            process_handle: key.process_handle.clone(),
            session,
            stdout_rx: spawned.stdout_rx,
            stderr_rx: spawned.stderr_rx,
            exit_rx: spawned.exit_rx,
            guard,
            control_rx,
            stream_stdin: true,
            stream_stdout_stderr: false,
            expiration,
            output_bytes_cap: Some(64),
        }));
        let (write_response_tx, write_response_rx) = oneshot::channel();
        control_tx
            .send(ProcessControlRequest {
                control: ProcessControl::Write {
                    delta: b"pending stdin bytes".to_vec(),
                    close_stdin: true,
                },
                response_tx: Some(write_response_tx),
            })
            .await
            .context("failed to queue the original stdin write")?;
        // The single control slot is available only after the original worker
        // receives this request. The writer slot stays full throughout.
        drop(
            control_tx
                .reserve()
                .await
                .context("worker stopped before receiving the stdin write")?,
        );
        Ok(Self {
            registry,
            key,
            owner,
            control_tx,
            write_response_rx,
            writer_rx,
            driver_exit_tx: Some(driver_exit_tx),
            outgoing_rx,
            task: Some(task),
            cleanup_requests,
        })
    }

    fn assert_write_pending(&mut self) {
        assert!(matches!(
            self.write_response_rx.try_recv(),
            Err(oneshot::error::TryRecvError::Empty)
        ));
    }

    async fn write_error(&mut self) -> anyhow::Result<JSONRPCErrorError> {
        Ok((&mut self.write_response_rx)
            .await
            .context("the pending stdin response was discarded")?
            .expect_err("a blocked stdin write must not report success"))
    }

    fn assert_original_owner_pending(&self) -> anyhow::Result<()> {
        let owner = self.owner.upgrade().context("original owner was dropped")?;
        assert_eq!((owner.has_exited(), owner.exit_code()), (false, None));
        let active = self
            .registry
            .active(&self.key)
            .map_err(|error| anyhow::anyhow!(error.message))?;
        assert!(Arc::ptr_eq(
            active
                .owner
                .get()
                .context("active registration lost its owner")?,
            &owner,
        ));
        let (replacement_tx, _replacement_rx) = mpsc::channel(/*buffer*/ 1);
        assert!(
            self.registry
                .admit(self.key.clone(), replacement_tx)
                .is_err()
        );
        Ok(())
    }

    fn assert_write_was_cancelled(&mut self) -> anyhow::Result<()> {
        assert_eq!(
            self.writer_rx
                .try_recv()
                .context("original queued bytes were lost")?,
            b"reserved writer slot".to_vec(),
        );
        // Dropping the pending send must not enqueue its bytes or apply its
        // close_stdin flag. The retained original sender is still open.
        assert!(matches!(
            self.writer_rx.try_recv(),
            Err(mpsc::error::TryRecvError::Empty)
        ));
        Ok(())
    }

    fn observe_exit(&mut self, code: i32) -> anyhow::Result<()> {
        self.driver_exit_tx
            .take()
            .context("original driver exit sender was already consumed")?
            .send(code)
            .map_err(|_| anyhow::anyhow!("original driver exit receiver was discarded"))
    }

    async fn finish_notification(&mut self) -> anyhow::Result<serde_json::Value> {
        let OutgoingEnvelope::ToConnection {
            message,
            write_complete_tx,
            ..
        } = self
            .outgoing_rx
            .recv()
            .await
            .context("missing terminal observation")?
        else {
            anyhow::bail!("unexpected process notification routing");
        };
        let OutgoingMessage::AppServerNotification(envelope) = message else {
            anyhow::bail!("terminal observation was not a typed notification");
        };
        let notification = serde_json::to_value(envelope.notification)?;
        if let Some(tx) = write_complete_tx {
            let _ = tx.send(());
        }
        self.task
            .take()
            .context("original worker was already joined")?
            .await?;
        assert!(self.outgoing_rx.try_recv().is_err());
        Ok(notification)
    }

    fn assert_handle_reusable(&self) -> anyhow::Result<()> {
        let (next_tx, _next_rx) = mpsc::channel(/*buffer*/ 1);
        let _next_guard = self
            .registry
            .admit(self.key.clone(), next_tx)
            .map_err(|error| anyhow::anyhow!(error.message))?;
        Ok(())
    }

    fn assert_new_connections_fenced(&self) {
        let (next_tx, _next_rx) = mpsc::channel(/*buffer*/ 1);
        assert!(
            self.registry
                .admit(
                    ConnectionProcessHandle {
                        connection_id: ConnectionId(132),
                        process_handle: "different-connection".to_string(),
                    },
                    next_tx
                )
                .is_err()
        );
    }
}

impl Drop for BackpressuredProcess {
    fn drop(&mut self) {
        if let Some(task) = self.task.take() {
            task.abort();
        }
    }
}

fn exited_notification(code: i32) -> serde_json::Value {
    serde_json::json!({
        "method": "process/exited",
        "params": {
            "processHandle": "blocked-stdin", "exitCode": code, "stdout": "",
            "stdoutCapReached": false, "stderr": "", "stderrCapReached": false
        }
    })
}

#[tokio::test]
async fn timeout_preempts_blocked_stdin_and_still_requires_real_exit() -> anyhow::Result<()> {
    tokio::time::timeout(Duration::from_secs(5), async {
        let mut process =
            BackpressuredProcess::start(ExecExpiration::Timeout(Duration::from_millis(100)))
                .await?;
        let error = process.write_error().await?;
        assert!(error.message.contains("expired"));
        assert_eq!(process.cleanup_requests.load(Ordering::SeqCst), 1);
        process.assert_original_owner_pending()?;
        assert!(process.outgoing_rx.try_recv().is_err());
        process.assert_write_was_cancelled()?;

        // Even after queue capacity returns, an already expired process cannot
        // admit a later stdin write while real exit is still unobserved.
        let (response_tx, response_rx) = oneshot::channel();
        process
            .control_tx
            .send(ProcessControlRequest {
                control: ProcessControl::Write {
                    delta: b"after expiration".to_vec(),
                    close_stdin: false,
                },
                response_tx: Some(response_tx),
            })
            .await
            .context("failed to queue the post-expiration request")?;
        let error = response_rx
            .await
            .context("post-expiration response was lost")?
            .expect_err("expired process accepted another stdin write");
        assert!(error.message.contains("expired"));
        assert!(matches!(
            process.writer_rx.try_recv(),
            Err(mpsc::error::TryRecvError::Empty)
        ));
        process.assert_original_owner_pending()?;
        assert!(process.outgoing_rx.try_recv().is_err());

        process.observe_exit(23)?;
        assert_eq!(
            process.finish_notification().await?,
            exited_notification(124)
        );
        process.assert_handle_reusable()?;
        Ok::<(), anyhow::Error>(())
    })
    .await??;
    Ok(())
}

#[tokio::test]
async fn cancellation_preempts_blocked_stdin_without_inventing_a_timeout_exit() -> anyhow::Result<()>
{
    tokio::time::timeout(Duration::from_secs(5), async {
        let cancellation = CancellationToken::new();
        let mut process =
            BackpressuredProcess::start(ExecExpiration::Cancellation(cancellation.clone())).await?;
        process.assert_write_pending();
        cancellation.cancel();
        let error = process.write_error().await?;
        assert!(error.message.contains("expired"));
        assert_eq!(process.cleanup_requests.load(Ordering::SeqCst), 1);
        process.assert_original_owner_pending()?;
        assert!(process.outgoing_rx.try_recv().is_err());
        process.assert_write_was_cancelled()?;
        process.observe_exit(-1)?;
        assert_eq!(
            process.finish_notification().await?,
            exited_notification(-1)
        );
        process.assert_handle_reusable()?;
        Ok::<(), anyhow::Error>(())
    })
    .await??;
    Ok(())
}

#[tokio::test]
async fn real_exit_preempts_blocked_stdin_and_preserves_the_observed_code() -> anyhow::Result<()> {
    tokio::time::timeout(Duration::from_secs(5), async {
        let mut process =
            BackpressuredProcess::start(ExecExpiration::Cancellation(CancellationToken::new()))
                .await?;
        process.assert_write_pending();
        process.observe_exit(31)?;
        let error = process.write_error().await?;
        assert!(error.message.contains("exited"));
        assert_eq!(process.cleanup_requests.load(Ordering::SeqCst), 0);
        process.assert_write_was_cancelled()?;
        assert_eq!(
            process.finish_notification().await?,
            exited_notification(31)
        );
        process.assert_handle_reusable()?;
        Ok::<(), anyhow::Error>(())
    })
    .await??;
    Ok(())
}

#[tokio::test]
async fn lost_exit_preempts_blocked_stdin_and_fences_before_replying() -> anyhow::Result<()> {
    tokio::time::timeout(Duration::from_secs(5), async {
        let mut process =
            BackpressuredProcess::start(ExecExpiration::Cancellation(CancellationToken::new()))
                .await?;
        process.assert_write_pending();
        drop(
            process
                .driver_exit_tx
                .take()
                .context("missing original exit sender")?,
        );
        let error = process.write_error().await?;
        assert!(error.message.contains("exit/control observation was lost"));
        assert_eq!(process.cleanup_requests.load(Ordering::SeqCst), 1);
        process.assert_new_connections_fenced();
        process.assert_write_was_cancelled()?;
        assert_eq!(
            process.finish_notification().await?,
            serde_json::json!({
                "method": "process/indeterminate",
                "params": {
                    "processHandle": "blocked-stdin", "reason": "exitObservationLost",
                    "stdout": "", "stdoutCapReached": false, "stderr": "",
                    "stderrCapReached": false
                }
            })
        );
        let owner = process
            .owner
            .upgrade()
            .context("unknown original owner was dropped")?;
        assert_eq!((owner.has_exited(), owner.exit_code()), (false, None));
        process.assert_new_connections_fenced();
        Ok::<(), anyhow::Error>(())
    })
    .await??;
    Ok(())
}
