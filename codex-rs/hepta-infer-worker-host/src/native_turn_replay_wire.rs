//! Bounded native observation export, with no implicit context-source grants.
use std::io::Write;

use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use serde::Serialize;

use super::NativeObservedTurnV1;
use super::Result;

const MAX_MEMORY_BYTES: usize = 64 * 1024;

#[derive(Serialize)]
struct Document<'a> {
    profile: &'static str,
    owner: &'a str,
    generation: u64,
    observation_digest: [u8; 32],
    operation_id: &'a str,
    thread_id: &'a str,
    method_id: &'a str,
    payload_digest: [u8; 32],
    lease_payload_digest: [u8; 32],
    deadline_ms: u64,
    source_admission_digest: [u8; 32],
    agent_generation: u64,
    session_id: &'a str,
    client_user_message_id: &'a str,
    user_input_digest: [u8; 32],
    protocol_id: &'a str,
    app_server_version: &'a str,
    codex_home_digest: [u8; 32],
    connection_id: u64,
    request_payload: &'a [u8],
    terminal_payload: &'a [u8],
    output_payload: &'a [u8],
}

pub(super) fn document(observation: &NativeObservedTurnV1) -> Result<String> {
    if observation.request_payload().len()
        + observation.terminal_payload().len()
        + observation.output_payload().len()
        > MAX_MEMORY_BYTES
    {
        return Err("native turn Replay Memory bound".into());
    }
    require_plain_request(observation)?;
    // Exhaustive fields make future binding changes a compile-time export
    // obligation. A request digest does not authorize an omitted context source.
    let CodexOperationIntent {
        operation_id,
        thread_id,
        method_id,
        payload_digest,
        lease_payload_digest,
        deadline_ms,
        app_server_binding,
    } = observation.binding();
    let Some(AppServerRequestBinding {
        source_admission_digest,
        agent_generation,
        session_id,
        client_user_message_id,
        user_input_digest,
        protocol_id,
        app_server_version,
        codex_home_digest,
        connection_id,
    }) = app_server_binding
    else {
        return Err("native turn Replay missing App Server binding".into());
    };
    let value = Document {
        profile: "hepta.native.observed-turn-memory.v1",
        owner: observation.owner().as_str(),
        generation: observation.generation(),
        observation_digest: observation.digest().into_array(),
        operation_id: operation_id.as_str(),
        thread_id: thread_id.as_str(),
        method_id: method_id.as_str(),
        payload_digest: payload_digest.into_array(),
        lease_payload_digest: lease_payload_digest.into_array(),
        deadline_ms: *deadline_ms,
        source_admission_digest: source_admission_digest.into_array(),
        agent_generation: agent_generation.get(),
        session_id: session_id.as_str(),
        client_user_message_id: client_user_message_id.as_str(),
        user_input_digest: user_input_digest.into_array(),
        protocol_id: protocol_id.as_str(),
        app_server_version,
        codex_home_digest: codex_home_digest.into_array(),
        connection_id: *connection_id,
        request_payload: observation.request_payload(),
        terminal_payload: observation.terminal_payload(),
        output_payload: observation.output_payload(),
    };
    let mut output = BoundedDocument {
        bytes: Vec::with_capacity(MAX_MEMORY_BYTES),
        exceeded: false,
    };
    let encoded = serde_json::to_writer(&mut output, &value);
    if output.exceeded {
        return Err("native turn Replay Memory bound".into());
    }
    encoded?;
    Ok(String::from_utf8(output.bytes)?)
}

fn require_plain_request(observation: &NativeObservedTurnV1) -> Result<()> {
    // Only the current producer's one plain-text input with explicitly disabled
    // environments is exportable. In particular, inference-time retrieval
    // permission never becomes Replay permission for additional_context.
    let TurnStartParams {
        thread_id,
        client_user_message_id,
        input,
        responsesapi_client_metadata,
        additional_context,
        environments,
        cwd,
        runtime_workspace_roots,
        approval_policy,
        approvals_reviewer,
        sandbox_policy,
        permissions,
        model,
        service_tier,
        effort,
        summary,
        personality,
        output_schema,
        collaboration_mode,
        multi_agent_mode,
    } = serde_json::from_slice(observation.request_payload())?;
    let binding = observation
        .binding()
        .app_server_binding
        .as_ref()
        .ok_or("native turn Replay missing request binding")?;
    if !observation.has_plain_visible_input_profile()
        || thread_id != observation.binding().thread_id.as_str()
        || client_user_message_id.as_deref() != Some(binding.client_user_message_id.as_str())
        || additional_context.is_some()
        || responsesapi_client_metadata.is_some()
        || environments
            .as_ref()
            .is_none_or(|values| !values.is_empty())
        || cwd.is_some()
        || runtime_workspace_roots.is_some()
        || approval_policy.is_some()
        || approvals_reviewer.is_some()
        || sandbox_policy.is_some()
        || permissions.is_some()
        || model.is_some()
        || service_tier.is_some()
        || effort.is_some()
        || summary.is_some()
        || personality.is_some()
        || output_schema.is_some()
        || collaboration_mode.is_some()
        || multi_agent_mode.is_some()
    {
        return Err(
            "native turn Replay requires plain input without inherited context fields".into(),
        );
    }
    let [
        UserInput::Text {
            text,
            text_elements,
        },
    ] = input.as_slice()
    else {
        return Err("native turn Replay requires one plain-text input".into());
    };
    if text.is_empty() || !text_elements.is_empty() {
        return Err("native turn Replay requires one plain-text input".into());
    }
    Ok(())
}

struct BoundedDocument {
    bytes: Vec<u8>,
    exceeded: bool,
}

impl Write for BoundedDocument {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > MAX_MEMORY_BYTES - self.bytes.len() {
            self.exceeded = true;
            return Err(std::io::Error::other("native turn Replay Memory bound"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
