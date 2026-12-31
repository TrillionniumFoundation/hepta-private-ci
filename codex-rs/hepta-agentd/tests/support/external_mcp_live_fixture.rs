//! One ordinary external App Server client, actual MCP HTTP/effect receipts,
//! and independently explicit Memory Store/Replay. The original model-only
//! DriverHost.driver is never called or renamed by this fixture.
use std::collections::BTreeMap;
use std::time::Duration;
use codex_app_server_client::{AppServerEvent, RemoteAppServerClient, RemoteAppServerConnectArgs,
    RemoteAppServerEndpoint, RemoteAppServerObservedResponse};
use codex_app_server_protocol::{ClientRequest, RequestId, ServerNotification, ThreadStartParams,
    ThreadStartResponse, TurnStartParams, UserInput};
use codex_hepta_agentd::{AgentdClient, ExternalMcpCaptureErrorV1, ExternalMcpCaptureProfileV1,
    ExternalMcpPublicToolV1, ExternalObservedMcpTurnV1, ExternalReplayMcpTurnV1};
use codex_hepta_contracts::AgentId;
use codex_hepta_evidence::HeptaEvidenceStore;
use codex_hepta_infer_worker_host::ExternalMcpCellProfileV1;
use codex_hepta_memory::*;
use codex_hepta_neuron::{TrajectoryActionMapV1, external_mcp_single_call_schema_v1,
    native_mcp_single_call_label_v1};
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use core_test_support::responses;
use serde_json::{Value, json};
use crate::{TestResult, host, mcp_support};
use crate::cell_support::{digest, id};
use crate::q24_publication::milliseconds;

#[derive(Clone, Copy, Debug)]
pub enum Scenario { Single, Empty, Multiple, Failed, Pair }

pub struct ExternalLive {
    pub host: host::DriverHost,
    pub client: RemoteAppServerClient,
    pub thread: RemoteAppServerObservedResponse<ThreadStartResponse>,
    pub evidence: HeptaEvidenceStore,
    pub model: wiremock::MockServer,
    pub mcp: wiremock::MockServer,
    pub service: mcp_support::McpFixture,
    pub response: responses::ResponseMock,
    pub store: CognitiveStore,
    pub owner: CognitiveAccess,
    pub consumer: FederationConsumerAccess,
}

impl ExternalLive {
    pub async fn start(scenario: Scenario) -> TestResult<Self> {
        let model = responses::start_mock_server().await;
        let (mcp, service) = mcp_support::McpFixture::start().await;
        let calls = match scenario {
            Scenario::Single | Scenario::Pair => vec![call("external-single", /*left*/ 3)],
            Scenario::Empty => vec![],
            Scenario::Multiple => vec![call("external-first", /*left*/ 3), call("external-second", /*left*/ 5)],
            Scenario::Failed => vec![call("external-failed", /*left*/ -1)],
        };
        let mut sequence = Vec::new();
        if !calls.is_empty() {
            let mut events = vec![responses::ev_response_created("external-mcp-call")];
            events.extend(calls);
            events.push(responses::ev_completed("external-mcp-call"));
            sequence.push(responses::sse(events));
        }
        sequence.push(responses::sse(vec![
            responses::ev_response_created("external-mcp-final"),
            responses::ev_message_item_added("external-mcp-message", ""),
            responses::ev_output_text_delta("The public fixture call has finished."),
            responses::ev_assistant_message("external-mcp-message", "The public fixture call has finished."),
            responses::ev_completed("external-mcp-final"),
        ]));
        if matches!(scenario, Scenario::Pair) {
            sequence.push(responses::sse(vec![
                responses::ev_response_created("external-next-mcp-call"),
                call("external-next-independent", /*left*/ 5),
                responses::ev_completed("external-next-mcp-call"),
            ]));
            sequence.push(responses::sse(vec![
                responses::ev_response_created("external-next-mcp-final"),
                responses::ev_message_item_added("external-next-message", ""),
                responses::ev_output_text_delta("The second public call has finished."),
                responses::ev_assistant_message("external-next-message", "The second public call has finished."),
                responses::ev_completed("external-next-mcp-final"),
            ]));
        }
        let response = responses::mount_sse_sequence(&model, sequence).await;
        let host = host::DriverHost::start_with_mcp_fixture(&model.uri(), &mcp.uri()).await?;
        let owner_client = AgentdClient::new(host.identity.control_socket.clone(),
            host.identity.agent_id.clone(), host.identity.spawn_generation)?;
        let ingress = owner_client.session_ingress().await?;
        // This is a separate ordinary client on the actual admitted Agentd
        // ingress, not a changed Native driver identity or direct MCP RPC.
        let client = RemoteAppServerClient::connect_with_bounded_events(RemoteAppServerConnectArgs {
            endpoint: RemoteAppServerEndpoint::UnixSocket {
                socket_path: AbsolutePathBuf::from_absolute_path(ingress.socket_path)?,
            },
            client_name: "hepta-external-public-observer-fixture".into(),
            client_version: env!("CARGO_PKG_VERSION").into(), experimental_api: true,
            mcp_server_openai_form_elicitation: false, opt_out_notification_methods: Vec::new(),
            channel_capacity: 32,
        }, /*event_channel_capacity*/ 256).await?;
        std::assert_eq!(client.codex_home(), host.identity.home_root.to_str());
        let thread = client.request_typed_observed_response::<ThreadStartResponse>(ClientRequest::ThreadStart {
            request_id: RequestId::Integer(1), params: ThreadStartParams {
                model: Some("mock-model".into()), cwd: host.identity.workspace.to_str().map(str::to_owned),
                ephemeral: Some(true), environments: Some(Vec::new()), ..Default::default()
            },
        }).await?;
        let sqlite = SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::from_absolute_path(host.identity.home_root.clone())?);
        // Only the actual governance owner may have initialized/written this.
        let evidence = HeptaEvidenceStore::open_existing_read_only(&sqlite).await?;
        let store = CognitiveStore::open(&host.identity.layout).await?;
        let owner = CognitiveAccess::agent_private(host.identity.agent_id.clone());
        let consumer = FederationConsumerAccess::new(
            AgentId::parse("00000000-0000-4000-8000-000000000031")?,
            workspace_binding_digest(&host.root.path().canonicalize()?.join("external-q24-consumer")));
        Ok(Self { host, client, thread, evidence, model, mcp, service, response, store, owner, consumer })
    }

    pub fn params(&self) -> TurnStartParams {
        TurnStartParams {
            thread_id: self.thread.response().thread.id.clone(),
            client_user_message_id: Some("external-mcp.original-request".into()),
            input: vec![UserInput::Text { text: "Use the public addition fixture for the original request.".into(),
                text_elements: Vec::new() }], ..Default::default()
        }
    }

    pub async fn capture(&mut self) -> Result<ExternalObservedMcpTurnV1, ExternalMcpCaptureErrorV1> {
        let params = self.params();
        self.capture_params(RequestId::Integer(2), params).await
    }

    /// A genuinely new teacher turn on a new observed thread of the same
    /// ordinary connection. No second home override or Native driver is used.
    pub async fn next_original(&mut self) -> TestResult<ExternalObservedMcpTurnV1> {
        self.thread = self.client.request_typed_observed_response::<ThreadStartResponse>(ClientRequest::ThreadStart {
            request_id: RequestId::Integer(3), params: ThreadStartParams {
                model: Some("mock-model".into()), cwd: self.host.identity.workspace.to_str().map(str::to_owned),
                ephemeral: Some(true), environments: Some(Vec::new()), ..Default::default()
            },
        }).await?;
        let mut params = self.params();
        params.client_user_message_id = Some("external-mcp.next-independent".into());
        params.input = vec![UserInput::Text { text: "Use the public addition fixture for this separate second request.".into(),
            text_elements: Vec::new() }];
        Ok(self.capture_params(RequestId::Integer(4), params).await?)
    }

    async fn capture_params(&mut self, request_id: RequestId, params: TurnStartParams)
        -> Result<ExternalObservedMcpTurnV1, ExternalMcpCaptureErrorV1>
    {
        ExternalMcpCaptureProfileV1 {
            owner: self.host.identity.agent_id.clone(), namespace: digest("fixture:external-mcp-capture"),
            public_tools: vec![ExternalMcpPublicToolV1 {
                server: "native_projection".into(), tool: "visible_add".into(),
                // Exact original ToolName Display used by the governance owner.
                governed_tool_name: "mcp__native_projectionvisible_add".into(),
            }], maximum_events: 1024, maximum_payload_bytes: 16 * 1024,
            timeout: Duration::from_secs(/*secs*/ 20),
        }.capture(&mut self.client, &self.thread, request_id, params, &self.evidence).await
    }

    pub async fn grant(&self, observed: &ExternalObservedMcpTurnV1, scope: &str)
        -> TestResult<(ExternalReplayMcpTurnV1, SharedExperienceUseV1)>
    {
        let saved = observed.save_for_replay(&self.store, &self.owner, seconds()?).await?;
        let purpose = SharedExperiencePurposeV1::Replay {
            parameter_scope: scope.into(), artifact_consumer: self.consumer.agent_id().clone(),
        };
        let grant = self.store.grant_shared_experience(&self.owner, &SharedExperienceGrantV1 {
            memory_id: saved.memory().id.memory_id.clone(), memory_revision: saved.memory().id.revision,
            consumer: self.consumer.clone(), purpose: purpose.clone(), expires_at_unix_seconds: seconds()? + 3600,
        }, /*expected_revision*/ 0).await?;
        let replay = saved.admit_replay(&self.store, &self.consumer, grant.policy_id(), &purpose).await?;
        Ok((replay, grant))
    }

    pub fn profile(&self, scope: &str, server: &str) -> TestResult<ExternalMcpCellProfileV1> {
        Ok(ExternalMcpCellProfileV1::new(self.consumer.clone(), scope.into(),
            digest("fixture:external-mcp-capture"), digest("fixture:external-declared-teacher"),
            TrajectoryActionMapV1 { source_schema_digest: external_mcp_single_call_schema_v1(),
                label_to_action: BTreeMap::from([(native_mcp_single_call_label_v1(server, "visible_add")?, id("left"))]) })?)
    }

    /// A rejected projection need not stop the external action. Finish reading
    /// its actual terminal so the fixture does not pretend that work rolled back.
    pub async fn drain_terminal(&mut self, turn_id: &str) -> TestResult<()> {
        tokio::time::timeout(Duration::from_secs(/*secs*/ 20), async {
            loop {
                let event = self.client.next_observed_event().await.ok_or("external connection ended")?;
                if let AppServerEvent::ServerNotification(notification) = event.event()
                    && let ServerNotification::TurnCompleted(value) = notification.as_ref()
                    && value.thread_id == self.thread.response().thread.id && value.turn.id == turn_id
                { return Ok::<_, Box<dyn std::error::Error + Send + Sync>>(()); }
            }
        }).await??;
        Ok(())
    }

    pub async fn shutdown(self) {
        let _ = self.client.shutdown().await;
        self.evidence.close().await;
        self.store.close().await;
        self.host.shutdown().await;
    }
}
fn call(id: &str, left: i64) -> Value {
    responses::ev_function_call_with_namespace(id, "mcp__native_projection", "visible_add",
        &json!({"left":left,"right":4}).to_string())
}
pub fn seconds() -> TestResult<i64> { Ok(i64::try_from(milliseconds()? / 1000)?) }

