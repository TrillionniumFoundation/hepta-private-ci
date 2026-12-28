use super::RunnerProcessOwner;
use super::RunnerTransport;
use crate::ipc_framed::Message;
use crate::ipc_framed::OutputStream;
use crate::ipc_framed::decode_bytes;
use anyhow::Result;
use std::fs::File;

impl RunnerTransport {
    pub(crate) fn capture(
        self,
        cancellation: Option<crate::WindowsSandboxCancellationToken>,
    ) -> Result<crate::windows_impl::CaptureResult> {
        // into_parts retains the production managed-witness check.
        capture_parts(self.into_parts()?, cancellation)
    }
}

pub(super) fn capture_parts(
    parts: (File, File, RunnerProcessOwner),
    cancellation: Option<crate::WindowsSandboxCancellationToken>,
) -> Result<crate::windows_impl::CaptureResult> {
    let (pipe_write, mut pipe_read, mut runner_process) = parts;
    runner_process.retain_capture_control(pipe_write)?;
    // Cancellation sends the original Terminate frame once. Output and
    // native exit remain separate observations of the same broker.
    let mut stdout = Vec::new();
    let mut stderr = Vec::new();
    let result = loop {
        let msg = match runner_process.read_capture_frame(&mut pipe_read, || {
            cancellation
                .as_ref()
                .is_some_and(crate::WindowsSandboxCancellationToken::is_cancelled)
        }) {
            Ok(Some(msg)) => msg,
            Ok(None) => break Err(anyhow::anyhow!("runner pipe closed before exit")),
            Err(err) => break Err(err),
        };
        match msg.message {
            Message::SpawnReady { .. } => {}
            Message::Output { payload } => match decode_bytes(&payload.data_b64) {
                Ok(bytes) => match payload.stream {
                    OutputStream::Stdout => stdout.extend_from_slice(&bytes),
                    OutputStream::Stderr => stderr.extend_from_slice(&bytes),
                },
                Err(err) => {
                    break Err(err);
                }
            },
            Message::Exit { payload } => break Ok((payload.exit_code, payload.timed_out)),
            Message::Error { payload } => {
                break Err(anyhow::anyhow!("runner error: {}", payload.message));
            }
            other => {
                break Err(anyhow::anyhow!(
                    "unexpected runner message during capture: {other:?}"
                ));
            }
        }
    };
    let result = result
        .and_then(|(exit_code, timed_out)| {
            // An Exit frame ends control requests, but is not itself
            // native completion. Keep the original deadline, including
            // any earlier cancellation deadline, until this HANDLE exits.
            runner_process.wait_for_exit(exit_code, || false)?;
            Ok((exit_code, timed_out))
        })
        .map_err(|error| runner_process.reconcile_failure(error));
    let (exit_code, timed_out) = result?;

    Ok(crate::windows_impl::CaptureResult {
        exit_code,
        stdout,
        stderr,
        timed_out,
    })
}
