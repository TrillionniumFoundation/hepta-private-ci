use std::process::Stdio;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
#[cfg(not(unix))]
use futures::FutureExt;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::BufReader;
use tokio::process::Child;
use tokio::process::Command;
use tokio::time::timeout;

#[cfg(unix)]
#[path = "startup_pipe.rs"]
mod startup_pipe;

// A freshly linked host can take longer to launch on macOS's shared runners.
// Once published, each transport test still has its own request deadline.
#[cfg(target_os = "macos")]
const HOST_START_TIMEOUT: Duration = Duration::from_secs(30);
#[cfg(not(target_os = "macos"))]
const HOST_START_TIMEOUT: Duration = Duration::from_secs(10);

pub(crate) struct HostHarness {
    pub(crate) _child: Child,
    pub(crate) endpoint: String,
}

impl HostHarness {
    pub(crate) async fn start(listen_url: &str) -> Result<Self> {
        let host_program = codex_utils_cargo_bin::cargo_bin("codex-code-mode-host")?;
        let is_grpc = listen_url.starts_with("grpc://");
        let stderr = if is_grpc {
            Stdio::inherit()
        } else {
            // WebSocket tests consume the child's diagnostic stream.
            Stdio::piped()
        };
        let mut child = Command::new(host_program)
            .args(["--listen", listen_url])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(stderr)
            .kill_on_drop(/*kill_on_drop*/ true)
            .spawn()
            .context("failed to start code-mode host")?;
        let stdout = child
            .stdout
            .take()
            .context("code-mode host stdout was not captured")?;
        let endpoint = async {
            let mut frame = Vec::new();
            let mut reader = BufReader::new(stdout).take(/*limit*/ 4096);
            timeout(HOST_START_TIMEOUT, reader.read_until(b'\n', &mut frame))
                .await
                .context("timed out waiting for code-mode host endpoint")??;
            anyhow::ensure!(
                !frame.is_empty(),
                "code-mode host exited before publishing its endpoint"
            );
            anyhow::ensure!(
                frame.ends_with(b"\n"),
                "code-mode host endpoint was incomplete or exceeded 4096 bytes"
            );
            let endpoint = std::str::from_utf8(&frame)
                .context("code-mode host endpoint was not UTF-8")?
                .trim()
                .to_string();
            let expected_scheme = if is_grpc { "http" } else { "ws" };
            anyhow::ensure!(
                endpoint.starts_with(&format!("{expected_scheme}://127.0.0.1:")),
                "unexpected code-mode host endpoint scheme or authority"
            );
            Ok::<_, anyhow::Error>(endpoint)
        }
        .await;
        let endpoint = match endpoint {
            Ok(endpoint) => endpoint,
            Err(error) => {
                // Observe only the failed startup. Successful stderr ownership,
                // including the WebSocket malformed-frame case, stays intact.
                let diagnostics = startup_failure_context(&mut child);
                #[cfg(target_os = "macos")]
                let diagnostics = if matches!(child.try_wait(), Ok(None)) {
                    match child.id() {
                        Some(pid) => format!("{diagnostics}; {}", macos_pid_snapshot(pid).await),
                        None => diagnostics,
                    }
                } else {
                    diagnostics
                };
                let kill = child.start_kill().map_err(|error| error.kind());
                let after = match timeout(Duration::from_secs(/*secs*/ 1), child.wait()).await {
                    Ok(Ok(status)) => format!("reaped: {status}"),
                    Ok(Err(error)) => format!("wait error: {:?}", error.kind()),
                    Err(_) => "reap timed out; kill_on_drop remains active".to_string(),
                };
                return Err(error.context(format!("{diagnostics}; kill={kill:?}; after={after}")));
            }
        };

        Ok(Self {
            _child: child,
            endpoint,
        })
    }
}

/// Observe an already failed startup without extending its deadline or waiting
/// for the child. The child status and stderr are separate observations.
pub(crate) fn startup_failure_context(child: &mut Child) -> String {
    let state = match child.try_wait() {
        Ok(Some(status)) => format!("exited({status})"),
        Ok(None) => "running".to_string(),
        Err(error) => format!(
            "status_error(kind={:?}, os={:?})",
            error.kind(),
            error.raw_os_error(),
        ),
    };
    #[cfg(unix)]
    let stderr = match child.stderr.as_mut() {
        Some(stderr) => startup_pipe::observe(stderr),
        None => "not_captured".to_string(),
    };
    #[cfg(not(unix))]
    let mut buffer = [0_u8; 4096];
    #[cfg(not(unix))]
    let stderr = match child.stderr.as_mut() {
        Some(stderr) => match stderr.read(&mut buffer).now_or_never() {
            Some(Ok(bytes)) => format!(
                "single_read_bytes={bytes}, capacity={}, prefix={:?}",
                buffer.len(),
                String::from_utf8_lossy(&buffer[..bytes]),
            ),
            Some(Err(error)) => format!(
                "read_error(kind={:?}, os={:?})",
                error.kind(),
                error.raw_os_error(),
            ),
            None => "not_ready_at_observation".to_string(),
        },
        None => "not_captured".to_string(),
    };
    format!("code-mode host startup observation: child={state}; stderr={stderr}")
}

#[cfg(target_os = "macos")]
async fn macos_pid_snapshot(pid: u32) -> String {
    // This runs only after the original startup deadline has already failed.
    // Inspect one PID without collecting process arguments or environment.
    let mut command = Command::new("/bin/ps");
    command
        .args([
            "-p",
            &pid.to_string(),
            "-o",
            "pid=,ppid=,state=,wchan=,etime=,time=,comm=",
        ])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(/*kill_on_drop*/ true);
    match timeout(Duration::from_millis(/*millis*/ 100), command.output()).await {
        Ok(Ok(output)) => {
            let stdout =
                String::from_utf8_lossy(&output.stdout[..output.stdout.len().min(/*other*/ 4096)]);
            let stderr =
                String::from_utf8_lossy(&output.stderr[..output.stderr.len().min(/*other*/ 4096)]);
            format!(
                "macOS PID snapshot (PID may exit or be reused): status={}, stdout={stdout:?}, stderr={stderr:?}",
                output.status
            )
        }
        Ok(Err(error)) => format!("macOS PID snapshot unavailable: {error}"),
        Err(_) => "macOS PID snapshot unavailable within 100ms".to_string(),
    }
}
