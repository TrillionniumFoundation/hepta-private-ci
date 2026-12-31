//! Real model-only Native turns reject model-proposed MCP effects.
//! The configured HTTP fixture remains available, but no proposal is execution.
//! Capture and Memory/Replay still come from the original physical Native turn.
use std::sync::Arc;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_memory::*;
use core_test_support::responses;
use serde_json::{Value, json};
use tokio_util::sync::CancellationToken;
use crate::{TestResult, effect, host, mcp_support};
use super::{Live, seconds};

#[derive(Clone, Copy, Debug)]
pub enum McpScenario { Single, Empty, Multiple, Failed }

impl Live {
    pub async fn start_mcp(scenario: McpScenario)
        -> TestResult<(Self, wiremock::MockServer, mcp_support::McpFixture)>
    {
        // Failed preserves the original scenario's negative service argument;
        // the model-only worker must reject it before any service can fail.
        let proposals: &[(&str, i64)] = match scenario {
            McpScenario::Single => &[("single", 3)],
            McpScenario::Empty => &[],
            McpScenario::Multiple => &[("first", 3), ("second", 5)],
            McpScenario::Failed => &[("failed", -1)],
        };
        let calls = proposals.iter().map(|(id, left)| call(id, *left)).collect::<Vec<_>>();
        let expected_model_requests = if proposals.is_empty() { 1 } else { 2 };
        let server = responses::start_mock_server().await;
        let (mcp, service) = mcp_support::McpFixture::start().await;
        let mut sequence = Vec::new();
        if !calls.is_empty() {
            let mut events = vec![responses::ev_response_created("native-mcp-training-call")];
            events.extend(calls);
            events.push(responses::ev_completed("native-mcp-training-call"));
            sequence.push(responses::sse(events));
        }
        sequence.push(responses::sse(vec![
            responses::ev_response_created("native-mcp-training-final"),
            responses::ev_message_item_added("native-mcp-training-final", ""),
            responses::ev_output_text_delta("The fixture call has finished."),
            responses::ev_assistant_message("native-mcp-training-final", "The fixture call has finished."),
            responses::ev_completed("native-mcp-training-final"),
        ]));
        let response = responses::mount_sse_sequence(&server, sequence).await;
        let mut host = host::DriverHost::start_with_mcp_fixture(&server.uri(), &mcp.uri()).await?;
        let root = host.root.path().canonicalize()?;
        let capture = Arc::new(NativeTurnObservationOwnerV1::new(
            host.identity.agent_id.clone(), host.identity.spawn_generation, "mock-model".into(),
            NativeTurnCaptureCapacityV1 { maximum_records: 1, maximum_payload_bytes: 1024 * 1024 },
        )?.with_public_mcp_projection(NativeMcpProjectionCapacityV1 {
            maximum_events: 16, maximum_calls: 4, maximum_payload_bytes: 16 * 1024,
        })?);
        let (authorizer, issuer) = effect::start(&root.join("q24-mcp-effect"),
            host.identity.agent_id.to_string(), /*expected_claims*/ 1).await?;
        host.driver = host.driver.with_turn_start_authorizer(Arc::new(authorizer))
            .with_observation_owner(Arc::clone(&capture))?;
        let mut control = DurableInferenceControl::open(root.join("q24-mcp-native.journal"), /*capacity*/ 8)?;
        let request_id = "native-q24.mcp-actual";
        let output = host.driver.run(&mut control, NativeAdmission {
            request_id: request_id.into(), maximum_in_flight: 1,
        }, "Use the configured nonsecret addition fixture.".into(), /*context_query*/ None,
            &CancellationToken::new()).await?;
        assert!(output.succeeded(), "{output:?}");
        let requests = response.requests();
        std::assert_eq!(requests.len(), expected_model_requests);
        for request in &requests {
            std::assert_eq!(request.body_json()["tools"], json!([]));
        }
        for (call_id, _) in proposals {
            let (text, success) = requests.last().ok_or("missing model request")?
                .function_call_output_content_and_success(call_id)
                .ok_or("the actual follow-up omitted the unsupported call")?;
            std::assert_eq!(text.as_deref(),
                Some("unsupported call: mcp__native_projectionvisible_add"));
            std::assert_ne!(success, Some(true));
        }
        std::assert_eq!(service.calls().len(), 0);
        let observed = capture.get(request_id)?.ok_or("actual MCP Native capture missing")?;
        std::assert_eq!(serde_json::from_slice::<NativeRunOutput>(observed.output_payload())?, output);
        let projection = observed.mcp_projection().ok_or("actual public projection missing")?;
        std::assert_eq!(projection.call_count(), 0);
        std::assert_eq!(projection.failed_call_count(), 0);
        std::assert_eq!(projection.event_count(), 0);
        std::assert_eq!(serde_json::from_slice::<Value>(projection.payload())?["events"], json!([]));
        let store = CognitiveStore::open(&host.identity.layout).await?;
        let owner = CognitiveAccess::agent_private(host.identity.agent_id.clone());
        let saved = observed.save_for_replay(&store, &owner, seconds()?).await?;
        let consumer = FederationConsumerAccess::new(
            AgentId::parse("00000000-0000-4000-8000-000000000031")?,
            workspace_binding_digest(&root.join("q24-mcp-consumer")));
        Ok((Self { host, control, store, owner, consumer, observed, saved,
            server, issuer, capture }, mcp, service))
    }
}

fn call(id: &str, left: i64) -> Value {
    responses::ev_function_call_with_namespace(id, "mcp__native_projection", "visible_add",
        &json!({"left":left,"right":4}).to_string())
}
