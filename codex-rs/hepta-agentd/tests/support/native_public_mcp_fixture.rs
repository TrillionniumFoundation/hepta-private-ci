//! Real local MCP JSON-RPC HTTP server using the crate's existing wiremock.
//! Only nonsecret integer addition inputs are used. We retain only the received
//! callId and arguments for correlation; no auth headers/config/request _meta dump.
use std::sync::{Arc, Mutex};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

use serde_json::{Value, json};
use tokio::sync::Notify;
use wiremock::{Mock, MockServer, Request, Respond, ResponseTemplate};
use wiremock::matchers::path;

#[derive(Clone, Debug, PartialEq)]
pub(super) struct PhysicalCall {
    pub call_id: String,
    pub arguments: Value,
}
#[derive(Clone, Default)]
pub(super) struct McpFixture {
    calls: Arc<Mutex<Vec<PhysicalCall>>>,
    pub initialized: Arc<AtomicUsize>,
    pub listed: Arc<AtomicUsize>,
    changed: Arc<Notify>,
}
impl McpFixture {
    pub async fn start() -> (MockServer, Self) {
        let server = MockServer::start().await;
        let service = Self::default();
        Mock::given(path("/mcp")).respond_with(service.clone()).mount(&server).await;
        (server, service)
    }
    pub fn calls(&self) -> Vec<PhysicalCall> { self.calls.lock().expect("MCP fixture call log").clone() }
    pub async fn wait_for_calls(&self, count: usize) -> Result<(), tokio::time::error::Elapsed> {
        tokio::time::timeout(Duration::from_secs(10), async {
            loop {
                if self.calls().len() >= count { break; }
                self.changed.notified().await;
            }
        }).await
    }
}

impl Respond for McpFixture {
    fn respond(&self, request: &Request) -> ResponseTemplate {
        if request.method.as_str() != "POST" {
            return ResponseTemplate::new(405).insert_header("allow", "POST");
        }
        let message: Value = serde_json::from_slice(&request.body).expect("actual MCP JSON request");
        let Some(id) = message.get("id").cloned() else { return ResponseTemplate::new(202); };
        let method = message["method"].as_str().expect("MCP method");
        let mut delay = Duration::ZERO;
        let result = match method {
            "initialize" => {
                self.initialized.fetch_add(1, Ordering::SeqCst);
                json!({
                    "protocolVersion":message["params"]["protocolVersion"],
                    "capabilities":{"tools":{}},
                    "serverInfo":{"name":"native-public-projection-fixture","version":"1"}
                })
            }
            "tools/list" => {
                self.listed.fetch_add(1, Ordering::SeqCst);
                json!({"tools":[{
                    "name":"visible_add","description":"Add two nonsecret fixture integers.",
                    "inputSchema":{"type":"object","properties":{"left":{"type":"integer"},"right":{"type":"integer"}},
                        "required":["left","right"],"additionalProperties":false},
                    "annotations":{"readOnlyHint":true,"destructiveHint":false,"openWorldHint":false}
                }]})
            }
            "tools/call" => {
                assert_eq!(message["params"]["name"], "visible_add");
                let arguments = message["params"]["arguments"].clone();
                let left = arguments["left"].as_i64().expect("fixture integer left");
                let right = arguments["right"].as_i64().expect("fixture integer right");
                let call_id = message["params"]["_meta"]["callId"].as_str().expect("real manager callId").to_owned();
                self.calls.lock().expect("MCP fixture call log").push(PhysicalCall {
                    call_id, arguments,
                });
                self.changed.notify_one();
                delay = match left {
                    1 => Duration::from_millis(500),
                    99 => Duration::from_secs(5),
                    _ => Duration::from_millis(10),
                };
                let sum = left.checked_add(right).expect("fixture sum");
                json!({
                    "content":[{"type":"text","text":format!("sum = {sum}"),
                        "_meta":{"excludedBlockMeta":"not-part-of-public-projection-block"}}],
                    "structuredContent":{"sum":sum},
                    "isError":left < 0,
                    "_meta":{"excludedFixtureMeta":"not-part-of-public-projection"}
                })
            }
            _ => return ResponseTemplate::new(200).set_body_json(json!({
                "jsonrpc":"2.0","id":id,"error":{"code":-32601,"message":"fixture method not found"}
            })),
        };
        ResponseTemplate::new(200).set_body_json(json!({"jsonrpc":"2.0","id":id,"result":result}))
            .insert_header("mcp-session-id", "native-public-projection-fixture")
            .set_delay(delay)
    }
}
