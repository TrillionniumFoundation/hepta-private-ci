use std::process::Stdio;
use std::time::Duration;

use anyhow::Context;
use anyhow::Result;
use tokio::io::AsyncBufReadExt;
use tokio::io::BufReader;
use tokio::process::Child;
use tokio::process::Command;
use tokio::time::timeout;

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
        let endpoint = timeout(
            HOST_START_TIMEOUT,
            BufReader::new(stdout).lines().next_line(),
        )
        .await
        .context("timed out waiting for code-mode host endpoint")??
        .context("code-mode host exited before publishing its endpoint")?;
        let expected_scheme = if is_grpc { "http" } else { "ws" };
        if !endpoint.starts_with(&format!("{expected_scheme}://127.0.0.1:")) {
            anyhow::bail!("unexpected code-mode host endpoint `{endpoint}`");
        }

        Ok(Self {
            _child: child,
            endpoint,
        })
    }
}
