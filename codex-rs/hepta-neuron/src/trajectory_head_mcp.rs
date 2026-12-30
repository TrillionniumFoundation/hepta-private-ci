//! Strict MCP 2026-07-28 tools/call observations for finite action cloning.
//! This parser observes an owned request/response pair; it performs no MCP call.

use serde::Deserialize;
use serde_json::Map;
use serde_json::Value;

use codex_hepta_types::Digest32;

use crate::TrajectoryHeadErrorV1;
use crate::TrajectoryHeadObservationV1;
use crate::TrajectoryHeadSampleV1;
use crate::TrajectorySourceV1;

const REQUEST_LIMIT: usize = 64 * 1024;
const RESPONSE_LIMIT: usize = 256 * 1024;

/// Exact wire bytes, length framed. Formatting changes this source pin, but
/// never the capture-owner occurrence ID used for duplicate exclusion.
pub fn trajectory_mcp_exchange_digest_v1(
    request: &str,
    response: &str,
) -> Result<Digest32, TrajectoryHeadErrorV1> {
    if request.len() > REQUEST_LIMIT || response.len() > RESPONSE_LIMIT {
        return Err(TrajectoryHeadErrorV1::Capacity);
    }
    Ok(Digest32::of_parts(&[
        b"hepta.trajectory-head.mcp-exchange.v1\0",
        &(request.len() as u64).to_be_bytes(),
        request.as_bytes(),
        &(response.len() as u64).to_be_bytes(),
        response.as_bytes(),
    ]))
}

impl TrajectoryHeadSampleV1 {
    pub fn from_mcp(
        observed: &TrajectoryHeadObservationV1<'_>,
        request: &str,
        response: &str,
    ) -> Result<Self, TrajectoryHeadErrorV1> {
        let (digest, label) = validated_mcp_label_v1(observed.source, request, response)?;
        Self::from_label(observed, digest, &label)
    }
}

pub(crate) fn validated_mcp_label_v1(
    source: &TrajectorySourceV1,
    request: &str,
    response: &str,
) -> Result<(Digest32, String), TrajectoryHeadErrorV1> {
    use TrajectoryHeadErrorV1 as E;
    let digest = trajectory_mcp_exchange_digest_v1(request, response)?;
    let request: Request = serde_json::from_str(request).map_err(|_| E::InvalidWire)?;
    let response: Response = serde_json::from_str(response).map_err(|_| E::InvalidWire)?;
    let meta = &request.params.meta;
    if request.jsonrpc != "2.0"
        || request.method != "tools/call"
        || meta.protocol_version != "2026-07-28"
        || meta.client_info.name.is_empty()
        || meta.client_info.version.is_empty()
        || Digest32::of_bytes(meta.client_info.version.as_bytes())
            != source.host_version_digest
    {
        return Err(E::SourceBindingMismatch);
    }
    match response {
        Response::Error(error) => {
            if error.jsonrpc != "2.0" || error.id != request.id {
                return Err(E::InvalidWire);
            }
            Err(E::RpcError)
        }
        Response::Result(result) => {
            if result.jsonrpc != "2.0" || result.id != request.id {
                return Err(E::InvalidWire);
            }
            match result.result.result_type.as_str() {
                "complete" => {}
                "input_required" if !result.result.is_error => return Err(E::IncompleteResult),
                _ => return Err(E::InvalidWire),
            }
            if result.result.is_error {
                return Err(E::ToolError);
            }
            let content = result.result.content.ok_or(E::InvalidWire)?;
            if content.iter().any(|part| {
                part.as_object()
                    .and_then(|object| object.get("type"))
                    .and_then(Value::as_str)
                    .is_none()
            }) {
                return Err(E::InvalidWire);
            }
            // Content/tool-schema semantics remain the capture host's job.
            // Only the exact requested tool name is a behavioral label.
            Ok((digest, request.params.name))
        }
    }
}

#[derive(Debug, Deserialize, Eq, PartialEq)]
#[serde(untagged)]
enum RequestId {
    Text(String),
    Signed(i64),
    Unsigned(u64),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    jsonrpc: String,
    id: RequestId,
    method: String,
    params: Params,
}

#[derive(Deserialize)]
struct Params {
    name: String,
    #[serde(default, rename = "arguments")]
    _arguments: Map<String, Value>,
    #[serde(rename = "_meta")]
    meta: Meta,
}

#[derive(Deserialize)]
struct Meta {
    #[serde(rename = "io.modelcontextprotocol/protocolVersion")]
    protocol_version: String,
    #[serde(rename = "io.modelcontextprotocol/clientInfo")]
    client_info: ClientInfo,
    #[serde(rename = "io.modelcontextprotocol/clientCapabilities")]
    _client_capabilities: Map<String, Value>,
}

#[derive(Deserialize)]
struct ClientInfo {
    name: String,
    version: String,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum Response {
    Result(ResultResponse),
    Error(ErrorResponse),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ResultResponse {
    jsonrpc: String,
    id: RequestId,
    result: ToolResult,
}

#[derive(Deserialize)]
struct ToolResult {
    #[serde(rename = "resultType")]
    result_type: String,
    content: Option<Vec<Value>>,
    #[serde(default, rename = "isError")]
    is_error: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ErrorResponse {
    jsonrpc: String,
    id: RequestId,
    #[serde(rename = "error")]
    _error: RpcError,
}

#[derive(Deserialize)]
struct RpcError {
    #[serde(rename = "code")]
    _code: i64,
    #[serde(rename = "message")]
    _message: String,
}

#[cfg(test)]
#[path = "trajectory_head_mcp_tests.rs"]
pub(crate) mod tests;
