mod common;

#[path = "common/relay.rs"]
mod relay_support;

use std::collections::HashMap;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use codex_exec_server::ExecOutputStream;
use codex_exec_server::ExecParams;
use codex_exec_server::ExecServerError;
use codex_exec_server::FsReadFileParams;
use codex_exec_server::FsWriteFileParams;
use codex_exec_server::ProcessId;
use codex_exec_server::ReadParams;
use codex_utils_path_uri::PathUri;
use futures::FutureExt;
use pretty_assertions::assert_eq;
use relay_support::RelayTest;
use relay_support::TEST_TIMEOUT;
use tempfile::TempDir;
use tokio::time::timeout;
use tokio_util::task::AbortOnDropHandle;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn forwarder_runs_commands_and_transfers_files() -> Result<()> {
    const LARGE_TRANSFER_TIMEOUT: Duration = Duration::from_secs(90);

    let relay = RelayTest::new()
        .await
        .context("create forwarding relay fixture")?;
    let mut destination = common::exec_server::exec_server()
        .await
        .context("start forwarding destination")?;
    let (shutdown_tx, shutdown_rx) = tokio::sync::oneshot::channel();
    let forwarder = AbortOnDropHandle::new(tokio::spawn(
        codex_exec_server::run_remote_environment_forward_until_shutdown(
            relay.config()?,
            destination.websocket_url().to_string(),
            async move {
                let _ = shutdown_rx.await;
            },
        ),
    ));
    let mut connection = relay.connect().await.with_context(|| {
        format!(
            "connect forwarding relay; destination {}",
            destination.child_status()
        )
    })?;
    let client = &connection.client;

    for (process_id, expected_output, expected_exit) in [
        ("forward-success", "forwarded output", 0),
        ("forward-failure", "nonzero output", 7),
    ] {
        let process_id = ProcessId::from(process_id);
        let argv = if cfg!(windows) {
            vec![
                "cmd.exe".to_string(),
                "/D".to_string(),
                "/C".to_string(),
                format!("echo {expected_output}& exit /B {expected_exit}"),
            ]
        } else {
            vec![
                "/bin/sh".to_string(),
                "-c".to_string(),
                format!("printf '%s\\n' '{expected_output}'; exit {expected_exit}"),
            ]
        };
        let exec_started = std::time::Instant::now();
        timeout(
            TEST_TIMEOUT,
            client.exec(ExecParams {
                process_id: process_id.clone(),
                argv,
                cwd: PathUri::from_host_native_path(std::env::current_dir()?)?,
                shell_snapshot: None,
                env_policy: None,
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
        .await
        .with_context(|| {
            format!(
                "forwarded exec {process_id:?} exceeded {TEST_TIMEOUT:?}; elapsed={:?}; destination {}",
                exec_started.elapsed(),
                destination.child_status()
            )
        })?
        .with_context(|| {
            format!(
                "forwarded exec {process_id:?} failed; destination {}",
                destination.child_status()
            )
        })?;
        let read_started = std::time::Instant::now();
        let (output, exit_code) = timeout(TEST_TIMEOUT, async {
            let mut output = Vec::new();
            let mut after_seq = None;
            loop {
                let response = client
                    .read(ReadParams {
                        process_id: process_id.clone(),
                        after_seq,
                        max_bytes: None,
                        wait_ms: Some(1_000),
                    })
                    .await?;
                assert_eq!(response.failure, None);
                for chunk in response.chunks {
                    assert_eq!(chunk.stream, ExecOutputStream::Stdout);
                    output.extend(chunk.chunk.0);
                }
                if response.closed {
                    break Ok::<_, ExecServerError>((output, response.exit_code));
                }
                after_seq = response.next_seq.checked_sub(1);
            }
        })
        .await
        .with_context(|| {
            format!(
                "forwarded output/exit {process_id:?} exceeded {TEST_TIMEOUT:?}; elapsed={:?}; destination {}",
                read_started.elapsed(),
                destination.child_status()
            )
        })?
        .with_context(|| {
            format!(
                "read forwarded output/exit {process_id:?} failed; destination {}",
                destination.child_status()
            )
        })?;
        assert_eq!(
            (String::from_utf8(output)?.replace("\r\n", "\n"), exit_code),
            (format!("{expected_output}\n"), Some(expected_exit))
        );
    }

    // Base64 exceeds the destination's 16 MiB frame limit.
    let temp_dir = TempDir::new()?;
    let path = temp_dir.path().join("large-request.bin");
    let contents = vec![0xa5; 13 * 1024 * 1024];
    let relay_before_write = connection.received_binary_progress();
    let write_started = std::time::Instant::now();
    let write_result = timeout(
        LARGE_TRANSFER_TIMEOUT,
        client.fs_write_file(FsWriteFileParams {
            path: PathUri::from_host_native_path(&path)?,
            follow_symlinks: None,
            data_base64: STANDARD.encode(&contents),
            sandbox: None,
        }),
    )
    .await;
    match write_result {
        Ok(result) => {
            result.with_context(|| {
                format!(
                    "forwarded 13 MiB file write failed; destination {}",
                    destination.child_status()
                )
            })?;
        }
        Err(error) => {
            let forwarder_finished = forwarder.is_finished();
            let relay = connection.write_timeout_diagnostics();
            let destination_file_bytes = std::fs::metadata(&path).map(|metadata| metadata.len());
            return Err(error).with_context(|| {
                format!(
                    "forwarded 13 MiB file write exceeded {LARGE_TRANSFER_TIMEOUT:?}; payload_bytes={}; elapsed={:?}; relay_received_frames_bytes_finished_before={relay_before_write:?}; owned_destination_file_bytes={destination_file_bytes:?}; destination {}; forwarder_finished={forwarder_finished}; {relay}",
                    contents.len(),
                    write_started.elapsed(),
                    destination.child_status()
                )
            });
        }
    }
    // A following request must still arrive as its own complete message.
    let read_response = timeout(
        LARGE_TRANSFER_TIMEOUT,
        client.fs_read_file(FsReadFileParams {
            path: PathUri::from_host_native_path(path)?,
            follow_symlinks: None,
            sandbox: None,
        }),
    )
    .await
    .with_context(|| {
        format!(
            "read back forwarded file exceeded {LARGE_TRANSFER_TIMEOUT:?}; destination {}",
            destination.child_status()
        )
    })?
    .with_context(|| {
        format!(
            "read back forwarded file failed; destination {}",
            destination.child_status()
        )
    })?;
    assert_eq!(STANDARD.decode(read_response.data_base64)?, contents);
    connection.assert_encrypted()?;
    connection.close().await;
    let _ = shutdown_tx.send(());
    let shutdown_started = std::time::Instant::now();
    timeout(TEST_TIMEOUT, forwarder)
        .await
        .with_context(|| {
            format!(
                "forwarder shutdown exceeded {TEST_TIMEOUT:?}; elapsed={:?}; destination {}",
                shutdown_started.elapsed(),
                destination.child_status()
            )
        })?
        .context("join forwarding task")?
        .context("forwarding task failed during shutdown")?;
    destination
        .shutdown()
        .await
        .context("stop forwarding destination")?;
    Ok(())
}

impl relay_support::RelayConnection {
    // Called only when the caller immediately returns the original timeout error.
    // A completed task result is consumed once; running tasks are never polled.
    fn write_timeout_diagnostics(&mut self) -> String {
        const FRAME_SAMPLE_LIMIT: usize = 1_024;
        const ERROR_CHAR_LIMIT: usize = 512;

        let frames = match self.captured_frames.try_lock() {
            Ok(frames) => {
                let sampled_frames = frames.len().min(FRAME_SAMPLE_LIMIT);
                let sampled_bytes: usize =
                    frames.iter().take(FRAME_SAMPLE_LIMIT).map(Vec::len).sum();
                format!(
                    "captured_frames={}, sampled_frames={sampled_frames}, sampled_bytes={sampled_bytes}",
                    frames.len()
                )
            }
            Err(std::sync::TryLockError::WouldBlock) => "capture_lock=busy".to_string(),
            Err(std::sync::TryLockError::Poisoned(_)) => "capture_lock=poisoned".to_string(),
        };
        let relay_finished = self.relay_task.is_finished();
        let relay_outcome = if relay_finished {
            match (&mut self.relay_task).now_or_never() {
                Some(Ok(Ok(()))) => "ok".to_string(),
                Some(Ok(Err(error))) => {
                    // Display omits Tungstenite's WriteBufferFull message payload.
                    let message: String =
                        error.to_string().chars().take(ERROR_CHAR_LIMIT).collect();
                    format!("error_prefix={message}")
                }
                Some(Err(error)) => format!(
                    "join_error_cancelled={}, join_error_panicked={}",
                    error.is_cancelled(),
                    error.is_panic()
                ),
                None => "finished_outcome_unavailable".to_string(),
            }
        } else {
            "pending".to_string()
        };
        format!("{frames}; relay_finished={relay_finished}; relay_outcome={relay_outcome}")
    }
}
