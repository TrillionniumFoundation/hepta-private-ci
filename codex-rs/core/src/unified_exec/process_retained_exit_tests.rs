use super::ProcessEntry;
use super::UnifiedExecProcessManager;
use super::process::UnifiedExecProcess;
use crate::unified_exec::UnifiedExecError;
use codex_exec_server::Environment;
use codex_exec_server::ExecParams;
use codex_utils_path_uri::PathUri;
use futures::SinkExt;
use futures::StreamExt;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::collections::HashMap;
use std::sync::Arc;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::net::TcpListener;
use tokio::net::TcpStream;
use tokio::sync::oneshot;
use tokio::time::timeout;
use tokio_tungstenite::WebSocketStream;
use tokio_tungstenite::accept_async;
use tokio_tungstenite::tungstenite::Message;

async fn read_rpc(socket: &mut WebSocketStream<TcpStream>) -> anyhow::Result<Value> {
    loop {
        let frame = timeout(Duration::from_secs(/*secs*/ 5), socket.next())
            .await?
            .ok_or_else(|| anyhow::anyhow!("exec-server fixture closed"))??;
        match frame {
            Message::Text(text) => return Ok(serde_json::from_str(text.as_ref())?),
            Message::Binary(bytes) => return Ok(serde_json::from_slice(&bytes)?),
            Message::Ping(_) | Message::Pong(_) => {}
            other => anyhow::bail!("unexpected exec-server frame: {other:?}"),
        }
    }
}

async fn send_rpc(socket: &mut WebSocketStream<TcpStream>, message: Value) -> anyhow::Result<()> {
    socket
        .send(Message::Text(message.to_string().into()))
        .await?;
    Ok(())
}

async fn accept_session(
    listener: &TcpListener,
    expected_resume: Option<&str>,
) -> anyhow::Result<WebSocketStream<TcpStream>> {
    let (stream, _) = timeout(Duration::from_secs(/*secs*/ 5), listener.accept()).await??;
    let mut socket = timeout(Duration::from_secs(/*secs*/ 5), accept_async(stream)).await??;
    let initialize = read_rpc(&mut socket).await?;
    assert_eq!(initialize["method"], "initialize");
    assert_eq!(
        initialize["params"]["resumeSessionId"].as_str(),
        expected_resume
    );
    assert_eq!(initialize["params"]["processExitObservationV1"], true);
    send_rpc(
        &mut socket,
        json!({
            "id": initialize["id"],
            "result": {
                "sessionId": "retained-exit-session",
                "processExitObservationV1": true
            }
        }),
    )
    .await?;
    assert_eq!(read_rpc(&mut socket).await?["method"], "initialized");
    Ok(socket)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn replay_failure_reconciles_retained_exit_without_clearing_failure() -> anyhow::Result<()> {
    for exit_code in [Some(23), None] {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let url = format!("ws://{}", listener.local_addr()?);
        let (disconnect_tx, disconnect_rx) = oneshot::channel::<()>();
        let (done_tx, mut done_rx) = oneshot::channel::<()>();
        let peer = tokio::spawn(async move {
            let mut socket = accept_session(&listener, /*expected_resume*/ None).await?;
            let start = read_rpc(&mut socket).await?;
            assert_eq!(start["method"], "process/start");
            assert_eq!(start["params"]["processId"], "retained-exit");
            send_rpc(
                &mut socket,
                json!({
                    "id": start["id"],
                    "result": { "processId": "retained-exit" }
                }),
            )
            .await?;
            disconnect_rx.await?;
            socket.close(/*msg*/ None).await?;
            drop(socket);

            let mut socket = accept_session(&listener, Some("retained-exit-session")).await?;
            let recovery = read_rpc(&mut socket).await?;
            assert_eq!(recovery["method"], "process/read");
            assert_eq!(recovery["params"]["processId"], "retained-exit");
            assert_eq!(recovery["params"]["afterSeq"], 0);
            // A completed process has independently valid lifecycle facts even
            // when the earlier output is no longer retained. The other case
            // reports only a failure, never exit evidence.
            let snapshot = json!({
                "chunks": [],
                "nextSeq": if exit_code.is_some() { 5 } else { 1 },
                "exited": exit_code.is_some(),
                "exitCode": exit_code,
                "closed": exit_code.is_some(),
                "failure": if exit_code.is_some() { None } else { Some("output recovery stopped") },
                "sandboxDenied": false
            });
            send_rpc(
                &mut socket,
                json!({ "id": recovery["id"], "result": snapshot }),
            )
            .await?;
            let cleanup = read_rpc(&mut socket).await?;
            assert_eq!(cleanup["method"], "process/terminate");
            assert_eq!(cleanup["params"]["processId"], "retained-exit");
            send_rpc(
                &mut socket,
                json!({ "id": cleanup["id"], "result": { "running": false } }),
            )
            .await?;

            let mut further_reads = 0;
            loop {
                let request = tokio::select! {
                    _ = &mut done_rx => break,
                    result = read_rpc(&mut socket) => result?,
                };
                assert_eq!(request["params"]["processId"], "retained-exit");
                match request["method"].as_str() {
                    Some("process/read") => {
                        further_reads += 1;
                        send_rpc(
                            &mut socket,
                            json!({ "id": request["id"], "result": snapshot }),
                        )
                        .await?;
                    }
                    Some("process/terminate") => {
                        send_rpc(
                            &mut socket,
                            json!({ "id": request["id"], "result": { "running": false } }),
                        )
                        .await?;
                    }
                    method => anyhow::bail!("unexpected process retry or input: {method:?}"),
                }
            }
            anyhow::Ok(further_reads)
        });
        let environment = Environment::create_for_tests(Some(url))?;
        let backend = environment.get_exec_backend();
        let started = timeout(
            Duration::from_secs(/*secs*/ 5),
            backend.start(ExecParams {
                process_id: "retained-exit".into(),
                argv: vec!["ordinary-fixture".to_string()],
                cwd: PathUri::parse("file:///retained-exit")?,
                env_policy: None,
                shell_snapshot: None,
                env: HashMap::new(),
                tty: false,
                pipe_stdin: false,
                arg0: None,
                sandbox: None,
                enforce_managed_network: false,
                managed_network: None,
                network_proxy: None,
            }),
        )
        .await??;
        let process = Arc::new(
            timeout(
                Duration::from_secs(/*secs*/ 5),
                UnifiedExecProcess::from_exec_server_started(started),
            )
            .await??,
        );
        let manager = UnifiedExecProcessManager::default();
        let process_id = manager.allocate_process_id().await;
        manager.process_store.lock().await.processes.insert(
            process_id,
            ProcessEntry {
                process: Arc::clone(&process),
                plugin_metrics_sidecar: None,
                call_id: "retained-exit-call".to_string(),
                process_id,
                cwd: PathUri::parse("file:///retained-exit")?,
                initial_exec_command_active: Arc::new(AtomicBool::new(/*v*/ false)),
                hook_command: "ordinary-fixture".to_string(),
                tty: false,
                network_approval: None,
                session: Weak::new(),
                last_used: tokio::time::Instant::now(),
            },
        );
        assert!(!process.has_exited());
        disconnect_tx
            .send(())
            .map_err(|_| anyhow::anyhow!("disconnect fixture ended early"))?;
        timeout(Duration::from_secs(/*secs*/ 5), async {
            while !process
                .output_handles()
                .output_closed
                .load(Ordering::Acquire)
            {
                tokio::task::yield_now().await;
            }
        })
        .await?;
        assert_eq!(process.exit_code(), exit_code);
        assert_eq!(process.has_exited(), exit_code.is_some());
        assert!(
            process
                .failure_message()
                .is_some_and(|message| message.contains("failed to recover process"))
        );
        assert!(matches!(
            process.write(b"must remain rejected").await,
            Err(UnifiedExecError::ProcessFailed { .. })
        ));
        manager.release_process_id(process_id).await;
        {
            let store = manager.process_store.lock().await;
            assert_eq!(
                store.processes.contains_key(&process_id),
                exit_code.is_none()
            );
            assert_eq!(
                store.reserved_process_ids.contains(&process_id),
                exit_code.is_none()
            );
            if let Some(entry) = store.processes.get(&process_id) {
                assert!(Arc::ptr_eq(&entry.process, &process));
            }
        }
        drop(manager);
        drop(process);
        done_tx
            .send(())
            .map_err(|_| anyhow::anyhow!("recovery fixture ended early"))?;
        let further_reads = timeout(Duration::from_secs(/*secs*/ 5), peer).await???;
        assert!(further_reads <= 1);
        if exit_code.is_some() {
            assert_eq!(further_reads, 0);
        }
    }
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn network_denial_bounds_remote_ack_and_read_without_releasing_owner() -> anyhow::Result<()> {
    for withheld_method in ["process/terminate", "process/read"] {
        let listener = TcpListener::bind("127.0.0.1:0").await?;
        let url = format!("ws://{}", listener.local_addr()?);
        let (blocked_tx, blocked_rx) = oneshot::channel::<()>();
        let (done_tx, mut done_rx) = oneshot::channel::<()>();
        let peer = tokio::spawn(async move {
            let mut socket = accept_session(&listener, /*expected_resume*/ None).await?;
            let start = read_rpc(&mut socket).await?;
            assert_eq!(start["method"], "process/start");
            assert_eq!(start["params"]["processId"], "denied-exit-budget");
            send_rpc(
                &mut socket,
                json!({
                    "id": start["id"],
                    "result": { "processId": "denied-exit-budget" }
                }),
            )
            .await?;
            let terminate = read_rpc(&mut socket).await?;
            assert_eq!(terminate["method"], "process/terminate");
            assert_eq!(terminate["params"]["processId"], "denied-exit-budget");
            let mut read_count = 0;
            if withheld_method == "process/read" {
                send_rpc(
                    &mut socket,
                    json!({
                        "id": terminate["id"],
                        "result": { "running": true }
                    }),
                )
                .await?;
                let read = read_rpc(&mut socket).await?;
                assert_eq!(read["method"], "process/read");
                assert_eq!(read["params"]["processId"], "denied-exit-budget");
                assert_eq!(read["params"]["waitMs"], 0);
                read_count += 1;
            }
            blocked_tx.send(()).expect("withheld original response");
            tokio::select! {
                done = &mut done_rx => done?,
                request = read_rpc(&mut socket) => {
                    anyhow::bail!("unexpected request after withheld response: {:?}", request?);
                }
            }
            anyhow::Ok(read_count)
        });
        let environment = Environment::create_for_tests(Some(url))?;
        let started = environment
            .get_exec_backend()
            .start(ExecParams {
                process_id: "denied-exit-budget".into(),
                argv: vec!["ordinary-fixture".to_string()],
                cwd: PathUri::parse("file:///denied-exit-budget")?,
                env_policy: None,
                shell_snapshot: None,
                env: HashMap::new(),
                tty: false,
                pipe_stdin: false,
                arg0: None,
                sandbox: None,
                enforce_managed_network: false,
                managed_network: None,
                network_proxy: None,
            })
            .await?;
        let process = Arc::new(UnifiedExecProcess::from_exec_server_started(started).await?);
        let manager = UnifiedExecProcessManager::default();
        let process_id = manager.allocate_process_id().await;
        manager.process_store.lock().await.processes.insert(
            process_id,
            ProcessEntry {
                process: Arc::clone(&process),
                plugin_metrics_sidecar: None,
                call_id: "denied-exit-budget-call".to_string(),
                process_id,
                cwd: PathUri::parse("file:///denied-exit-budget")?,
                initial_exec_command_active: Arc::new(AtomicBool::new(/*v*/ false)),
                hook_command: "ordinary-fixture".to_string(),
                tty: false,
                network_approval: None,
                session: Weak::new(),
                last_used: tokio::time::Instant::now(),
            },
        );
        process.record_failure("NETWORK_DENIED".to_string());
        let observed = Arc::clone(&process);
        let confirmation = tokio::spawn(async move { observed.terminate_and_observe().await });
        timeout(Duration::from_secs(/*secs*/ 5), blocked_rx).await??;
        assert!(
            timeout(Duration::from_secs(/*secs*/ 5), confirmation)
                .await??
                .is_err()
        );
        assert!(!process.has_exited());
        assert_eq!(process.exit_code(), None);
        assert_eq!(
            process.failure_message(),
            Some("NETWORK_DENIED".to_string())
        );
        assert!(matches!(
            process.write(b"must remain rejected").await,
            Err(UnifiedExecError::ProcessFailed { .. })
        ));
        manager.release_process_id(process_id).await;
        {
            let store = manager.process_store.lock().await;
            let entry = store.processes.get(&process_id).expect("retained owner");
            assert!(Arc::ptr_eq(&entry.process, &process));
            assert!(store.reserved_process_ids.contains(&process_id));
        }
        done_tx.send(()).expect("finish withheld-response fixture");
        let read_count = timeout(Duration::from_secs(/*secs*/ 5), peer).await???;
        assert_eq!(read_count, usize::from(withheld_method == "process/read"));
        drop(manager);
        drop(process);
    }
    Ok(())
}
