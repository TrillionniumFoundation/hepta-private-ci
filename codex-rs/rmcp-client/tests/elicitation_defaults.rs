//! Real JSON-RPC transport through RmcpClient and its existing consent callback.
use std::io;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_rmcp_client::Elicitation;
use codex_rmcp_client::ElicitationAction;
use codex_rmcp_client::ElicitationResponse;
use codex_rmcp_client::InProcessTransportFactory;
use codex_rmcp_client::RmcpClient;
use futures::FutureExt;
use futures::future::BoxFuture;
use pretty_assertions::assert_eq;
use rmcp::model::ClientCapabilities;
use rmcp::model::ElicitRequestParams;
use rmcp::model::Implementation;
use rmcp::model::InitializeRequestParams;
use rmcp::model::ProtocolVersion;
use serde_json::Value;
use serde_json::json;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::io::DuplexStream;
use tokio::io::Lines;
use tokio::io::ReadHalf;
use tokio::io::WriteHalf;

struct SingleConnection(Mutex<Option<DuplexStream>>);

impl InProcessTransportFactory for SingleConnection {
    fn open(&self) -> BoxFuture<'static, io::Result<DuplexStream>> {
        let stream = self
            .0
            .lock()
            .map_err(|_| io::Error::other("transport lock poisoned"))
            .and_then(|mut stream| {
                stream
                    .take()
                    .ok_or_else(|| io::Error::other("unexpected reconnect"))
            });
        async move { stream }.boxed()
    }
}

async fn read_json(lines: &mut Lines<BufReader<ReadHalf<DuplexStream>>>) -> anyhow::Result<Value> {
    let line = lines
        .next_line()
        .await?
        .ok_or_else(|| anyhow::anyhow!("unexpected EOF"))?;
    Ok(serde_json::from_str(&line)?)
}

async fn write_json(writer: &mut WriteHalf<DuplexStream>, value: Value) -> anyhow::Result<()> {
    writer.write_all(format!("{value}\n").as_bytes()).await?;
    Ok(())
}

async fn round_trip(
    version: &'static str,
    method: &'static str,
    params: Value,
    choice: Result<ElicitationResponse, &'static str>,
) -> anyhow::Result<(Value, usize)> {
    let (client_stream, server_stream) = tokio::io::duplex(64 * 1024);
    let expected_schema = params.get("requestedSchema").cloned();
    let expected_meta = params.get("_meta").cloned();
    let server = tokio::spawn(async move {
        let (reader, mut writer) = tokio::io::split(server_stream);
        let mut lines = BufReader::new(reader).lines();
        let initialize = read_json(&mut lines).await?;
        assert_eq!(initialize["method"], "initialize");
        write_json(
            &mut writer,
            json!({
                "jsonrpc": "2.0", "id": initialize["id"],
                "result": {"protocolVersion": version, "capabilities": {"tools": {}},
                           "serverInfo": {"name": "form-defaults", "version": "1"}},
            }),
        )
        .await?;
        assert_eq!(
            read_json(&mut lines).await?["method"],
            "notifications/initialized"
        );
        let call = read_json(&mut lines).await?;
        assert_eq!(call["method"], "tools/call");
        write_json(
            &mut writer,
            json!({
                "jsonrpc": "2.0", "id": "form-1", "method": method, "params": params,
            }),
        )
        .await?;
        let response = read_json(&mut lines).await?;
        assert_eq!(response["id"], "form-1");
        write_json(
            &mut writer,
            json!({
                "jsonrpc": "2.0", "id": call["id"],
                "result": {"content": [{"type": "text", "text": response.to_string()}]},
            }),
        )
        .await?;
        anyhow::ensure!(
            lines.next_line().await?.is_none(),
            "unexpected trailing message"
        );
        Ok::<(), anyhow::Error>(())
    });
    let client = RmcpClient::new_in_process_client(Arc::new(SingleConnection(Mutex::new(Some(
        client_stream,
    )))))
    .await?;
    let capabilities: ClientCapabilities = serde_json::from_value(json!({
        "elicitation": {"form": {}, "url": {}}, "extensions": {"openai/form": {}},
    }))?;
    let callbacks = Arc::new(AtomicUsize::new(0));
    let observed = Arc::clone(&callbacks);
    let initialized = client
        .initialize(
            InitializeRequestParams::new(
                capabilities,
                Implementation::new("form-default-test", "1"),
            )
            .with_protocol_version(ProtocolVersion::V_2025_11_25),
            Some(Duration::from_secs(5)),
            Box::new(move |_id, request| {
                let observed = Arc::clone(&observed);
                let expected_schema = expected_schema.clone();
                let expected_meta = expected_meta.clone();
                let choice = choice.clone();
                async move {
                    observed.fetch_add(1, Ordering::SeqCst);
                    assert_eq!(request.meta().cloned().map(Value::Object), expected_meta);
                    let schema = match request {
                        Elicitation::Mcp(ElicitRequestParams::FormElicitationParams {
                            requested_schema,
                            ..
                        }) => Some(serde_json::to_value(requested_schema)?),
                        Elicitation::Mcp(ElicitRequestParams::UrlElicitationParams { .. }) => None,
                        Elicitation::OpenAiForm {
                            requested_schema, ..
                        } => Some(requested_schema),
                        _ => anyhow::bail!("unsupported elicitation request"),
                    };
                    // Defaults reach the existing approval surface before any
                    // accepted response is completed by the client.
                    assert_eq!(schema, expected_schema);
                    choice.map_err(anyhow::Error::msg)
                }
                .boxed()
            }),
        )
        .await?;
    assert_eq!(initialized.protocol_version.to_string(), version);
    let result = client
        .call_tool(
            "form".to_string(),
            Some(json!({})),
            /*meta*/ None,
            Some(Duration::from_secs(5)),
        )
        .await?;
    let text = result
        .content
        .first()
        .and_then(|content| content.as_text())
        .ok_or_else(|| anyhow::anyhow!("missing wire response"))?;
    let response = serde_json::from_str(&text.text)?;
    client.shutdown().await;
    server.await??;
    Ok((response, callbacks.load(Ordering::SeqCst)))
}

fn form() -> Value {
    json!({
        "message": "Review the prefilled values", "_meta": {"purpose": "default-regression"},
        "requestedSchema": {"type": "object", "properties": {
            "name": {"type": "string", "default": "John Doe"},
            "age": {"type": "integer", "default": 30},
            "score": {"type": "number", "default": 95.5},
            "status": {"type": "string", "enum": ["active", "inactive"], "default": "active"},
            "verified": {"type": "boolean", "default": true},
            "disabled": {"type": "boolean", "default": false},
            "zero": {"type": "integer", "default": 0},
            "empty": {"type": "string", "default": ""},
            "large": {"type": "integer", "default": 9_007_199_254_740_993_i64},
            "small": {"type": "integer", "default": i64::MIN},
            "not_defaulted": {"type": "string"},
        }, "required": []},
    })
}

fn accepted(content: Option<Value>) -> ElicitationResponse {
    ElicitationResponse {
        action: ElicitationAction::Accept,
        content,
        meta: Some(json!({"persist": "once"})),
    }
}

#[tokio::test]
async fn accepted_empty_forms_materialize_reviewed_defaults_with_exact_integers()
-> anyhow::Result<()> {
    for version in ["2025-06-18", "2025-11-25"] {
        for mode in [None, Some("form")] {
            let mut params = form();
            if let Some(mode) = mode {
                params["mode"] = json!(mode);
            }
            for content in [None, Some(json!({}))] {
                let (wire, callbacks) = round_trip(
                    version,
                    "elicitation/create",
                    params.clone(),
                    Ok(accepted(content)),
                )
                .await?;
                assert_eq!(callbacks, 1);
                assert_eq!(
                    wire["result"],
                    json!({"action": "accept", "content": {
                    "name": "John Doe", "age": 30, "score": 95.5, "status": "active", "verified": true,
                    "disabled": false, "zero": 0, "empty": "",
                    "large": 9_007_199_254_740_993_i64, "small": i64::MIN,
                }, "_meta": {"persist": "once"}})
                );
            }
        }
    }
    Ok(())
}

#[tokio::test]
async fn accepted_user_values_and_non_object_content_are_never_replaced() -> anyhow::Result<()> {
    for content in [
        json!({"name": "", "age": 0, "score": 0, "verified": false, "status": null,
                          "disabled": true, "zero": 1, "empty": "submitted",
                          "large": 1, "small": 2, "extra": "submitted"}),
        Value::Null,
        json!([]),
    ] {
        let chosen = accepted(Some(content));
        let (wire, callbacks) = round_trip(
            "2025-11-25",
            "elicitation/create",
            form(),
            Ok(chosen.clone()),
        )
        .await?;
        assert_eq!(callbacks, 1);
        assert_eq!(wire["result"], serde_json::to_value(chosen)?);
    }
    Ok(())
}

#[tokio::test]
async fn enum_defaults_preserve_single_and_multiple_selections() -> anyhow::Result<()> {
    let params = json!({"mode": "form", "message": "Choose colors", "requestedSchema": {
        "type": "object", "properties": {
            "single": {"type": "string", "oneOf": [{"const": "red", "title": "Red"}], "default": "red"},
            "multiple": {"type": "array", "items": {"type": "string", "enum": ["red", "blue"]}, "default": ["red", "blue"]},
            "titled": {"type": "array", "items": {"anyOf": [{"const": "blue", "title": "Blue"}]}, "default": ["blue"]},
        },
    }});
    let (wire, callbacks) = round_trip(
        "2025-11-25",
        "elicitation/create",
        params,
        Ok(accepted(Some(json!({})))),
    )
    .await?;
    assert_eq!(callbacks, 1);
    assert_eq!(
        wire["result"]["content"],
        json!({"single": "red", "multiple": ["red", "blue"], "titled": ["blue"]})
    );
    Ok(())
}

#[tokio::test]
async fn decline_cancel_url_and_openai_forms_keep_the_original_response() -> anyhow::Result<()> {
    for action in [ElicitationAction::Decline, ElicitationAction::Cancel] {
        for content in [None, Some(json!({}))] {
            let chosen = ElicitationResponse {
                action: action.clone(),
                content,
                meta: Some(json!({"reason": "user choice"})),
            };
            let (wire, callbacks) = round_trip(
                "2025-11-25",
                "elicitation/create",
                form(),
                Ok(chosen.clone()),
            )
            .await?;
            assert_eq!(callbacks, 1);
            let mut expected = serde_json::to_value(chosen)?;
            if expected["content"].is_null() {
                expected
                    .as_object_mut()
                    .expect("response")
                    .remove("content");
            }
            assert_eq!(wire["result"], expected);
        }
    }
    let cases = [
        (
            "elicitation/create",
            json!({"mode": "url", "message": "Review the URL", "url": "https://example.test/confirm", "elicitationId": "url-1"}),
        ),
        ("openai/form", form()),
    ];
    for (method, params) in cases {
        let (wire, callbacks) =
            round_trip("2025-11-25", method, params, Ok(accepted(/*content*/ None))).await?;
        assert_eq!(callbacks, 1);
        assert_eq!(
            wire["result"],
            json!({"action": "accept", "_meta": {"persist": "once"}})
        );
    }
    Ok(())
}

#[tokio::test]
async fn invalid_schema_and_callback_errors_do_not_become_accepted_defaults() -> anyhow::Result<()>
{
    for definition in [
        json!({"type": "object", "properties": {}, "default": {}}),
        json!({"type": "integer", "default": 1.5}),
        json!({"type": "boolean", "default": "true"}),
    ] {
        let mut params = form();
        params["requestedSchema"]["properties"]["invalid"] = definition;
        let (wire, callbacks) = round_trip(
            "2025-11-25",
            "elicitation/create",
            params,
            Ok(accepted(Some(json!({})))),
        )
        .await?;
        assert_eq!(callbacks, 0);
        assert_eq!(wire["error"]["code"], -32602);
        assert!(wire.get("result").is_none());
    }
    let (wire, callbacks) = round_trip(
        "2025-11-25",
        "elicitation/create",
        form(),
        Err("approval surface unavailable"),
    )
    .await?;
    assert_eq!(callbacks, 1);
    assert_eq!(wire["error"]["code"], -32603);
    assert!(wire.get("result").is_none());
    Ok(())
}
