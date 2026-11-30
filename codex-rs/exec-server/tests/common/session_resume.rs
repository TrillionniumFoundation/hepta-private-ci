use anyhow::Context;
use codex_exec_server::InitializeParams;
use codex_exec_server::InitializeResponse;
use codex_exec_server_protocol::JSONRPCMessage;
use std::time::Duration;

use crate::common::exec_server::EVENT_TIMEOUT;
use crate::common::exec_server::ExecServerHarness;

// This is the same transient error classified by the production client's
// recovery path. A live connection keeps exclusive session ownership until
// its request dispatcher has finished shutting down.
const SESSION_ALREADY_ATTACHED_ERROR_CODE: i64 = -32010;

pub(crate) async fn resume_session(
    server: &mut ExecServerHarness,
    params: InitializeParams,
) -> anyhow::Result<InitializeResponse> {
    let params = serde_json::to_value(params)?;
    tokio::time::timeout(EVENT_TIMEOUT, async {
        loop {
            let id = server.send_request("initialize", params.clone()).await?;
            let reply = server
                .wait_for_event(|event| match event {
                    JSONRPCMessage::Response(response) => response.id == id,
                    JSONRPCMessage::Error(response) => response.id == id,
                    _ => false,
                })
                .await?;
            match reply {
                JSONRPCMessage::Response(response) => {
                    return Ok(serde_json::from_value(response.result)?);
                }
                JSONRPCMessage::Error(response)
                    if response.error.code == SESSION_ALREADY_ATTACHED_ERROR_CODE =>
                {
                    // Retry only a known rejection of this exact original
                    // session. Unknown replies and all other errors propagate.
                    server.disconnect_websocket().await?;
                    tokio::time::sleep(Duration::from_millis(100)).await;
                    server.reconnect_websocket().await?;
                }
                JSONRPCMessage::Error(response) => {
                    anyhow::bail!("resume rejected request {id:?}: {:?}", response.error);
                }
                _ => unreachable!("matched only this request's response or error"),
            }
        }
    })
    .await
    .context("timed out waiting for the original session to detach")?
}
