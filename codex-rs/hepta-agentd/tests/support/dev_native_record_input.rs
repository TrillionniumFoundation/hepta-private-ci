//! Explicit synthetic input only; this never constructs a NativeObservedTurn.
use anyhow::Context;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_codex_adapter::APP_SERVER_V2_PROTOCOL_ID;
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::TURN_START_METHOD_ID;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::json;

fn plain_request(name: &str) -> TurnStartParams {
    TurnStartParams {
        thread_id: format!("synthetic-thread-{name}"),
        client_user_message_id: Some(format!("synthetic-message-{name}")),
        input: vec![UserInput::Text {
            text: "Synthetic data, not an observed teacher response.".to_string(),
            text_elements: Vec::new(),
        }],
        environments: Some(Vec::new()),
        ..Default::default()
    }
}

pub(crate) fn record(owner: &AgentId, name: &str) -> anyhow::Result<String> {
    let params = plain_request(name);
    let request = serde_json::to_vec(&params)?;
    let terminal = serde_json::to_vec(&json!({"fixture": "terminal, not authenticated"}))?;
    let output = serde_json::to_vec(&json!({"fixture": "output, not verified"}))?;
    let payload = Digest32::of_bytes(&request);
    let intent = CodexOperationIntent {
        operation_id: StableId::new(format!("synthetic-operation-{name}"))?,
        thread_id: StableId::new(params.thread_id)?,
        method_id: StableId::new(TURN_START_METHOD_ID)?,
        payload_digest: payload,
        lease_payload_digest: payload,
        deadline_ms: 123456789,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: Digest32::of_bytes(b"synthetic admission"),
            agent_generation: Generation::new(/*value*/ 1)?,
            session_id: StableId::new("synthetic-session")?,
            client_user_message_id: StableId::new(
                params.client_user_message_id.context("fixture message")?,
            )?,
            user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&params.input)?),
            protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID)?,
            app_server_version: "synthetic-fixture-v1".to_string(),
            codex_home_digest: Digest32::of_bytes(b"synthetic private home"),
            connection_id: 1,
        }),
    };
    let binding = intent
        .app_server_binding
        .as_ref()
        .context("fixture binding")?;
    let observed = Digest32::of_parts(&[
        b"hepta.native.observed-turn.v1",
        owner.as_str().as_bytes(),
        &1_u64.to_be_bytes(),
        request_digest(&intent).as_array(),
        payload.as_array(),
        Digest32::of_bytes(&terminal).as_array(),
        Digest32::of_bytes(&output).as_array(),
    ]);
    Ok(serde_json::to_string(&json!({
        "profile": "hepta.native.observed-turn-memory.v1",
        "owner": owner,
        "generation": 1,
        "observation_digest": observed.into_array(),
        "operation_id": intent.operation_id.as_str(),
        "thread_id": intent.thread_id.as_str(),
        "method_id": intent.method_id.as_str(),
        "payload_digest": payload.into_array(),
        "lease_payload_digest": payload.into_array(),
        "deadline_ms": intent.deadline_ms,
        "source_admission_digest": binding.source_admission_digest.into_array(),
        "agent_generation": 1,
        "session_id": binding.session_id.as_str(),
        "client_user_message_id": binding.client_user_message_id.as_str(),
        "user_input_digest": binding.user_input_digest.into_array(),
        "protocol_id": binding.protocol_id.as_str(),
        "app_server_version": binding.app_server_version.clone(),
        "codex_home_digest": binding.codex_home_digest.into_array(),
        "connection_id": binding.connection_id,
        "request_payload": request,
        "terminal_payload": terminal,
        "output_payload": output
    }))?)
}
