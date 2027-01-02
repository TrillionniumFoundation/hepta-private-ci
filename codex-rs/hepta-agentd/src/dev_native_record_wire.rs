//! Shape and byte binding for an owner-approved record, never a live observation.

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
use serde::Deserialize;

pub(super) const MAX_RECORD_BYTES: usize = 64 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Record {
    profile: String,
    owner: String,
    generation: u64,
    observation_digest: [u8; 32],
    operation_id: String,
    thread_id: String,
    method_id: String,
    payload_digest: [u8; 32],
    lease_payload_digest: [u8; 32],
    deadline_ms: u64,
    source_admission_digest: [u8; 32],
    agent_generation: u64,
    session_id: String,
    client_user_message_id: String,
    user_input_digest: [u8; 32],
    protocol_id: String,
    app_server_version: String,
    codex_home_digest: [u8; 32],
    connection_id: u64,
    request_payload: Vec<u8>,
    terminal_payload: Vec<u8>,
    output_payload: Vec<u8>,
}

pub(super) fn validate(raw: &str, owner: &AgentId, generation: u64) -> anyhow::Result<Digest32> {
    anyhow::ensure!(
        !raw.is_empty() && raw.len() <= MAX_RECORD_BYTES,
        "native record byte bound"
    );
    let record: Record = serde_json::from_str(raw)?;
    anyhow::ensure!(
        record.profile == "hepta.native.observed-turn-memory.v1"
            && record.owner == owner.as_str()
            && generation > 0
            && record.generation == generation
            && record.agent_generation == generation,
        "native record owner or generation differs"
    );
    anyhow::ensure!(
        record.method_id == TURN_START_METHOD_ID
            && record.protocol_id == APP_SERVER_V2_PROTOCOL_ID
            && record.deadline_ms > 0
            && record.connection_id > 0
            && !record.app_server_version.is_empty()
            && record.app_server_version.len() <= 128
            && !record
                .app_server_version
                .bytes()
                .any(|byte| byte.is_ascii_control())
            && record.source_admission_digest != [0; 32]
            && record.codex_home_digest != [0; 32]
            && record.user_input_digest != [0; 32]
            && record.payload_digest == record.lease_payload_digest
            && record.payload_digest == Digest32::of_bytes(&record.request_payload).into_array(),
        "native record request binding differs"
    );
    require_plain_request(&record)?;
    // Opaque payloads remain data. Parsing them does not authenticate a connection,
    // create a terminal observation, or establish provider correctness.
    for payload in [&record.terminal_payload, &record.output_payload] {
        anyhow::ensure!(
            serde_json::from_slice::<serde_json::Value>(payload)?.is_object(),
            "native record payload must be a JSON object"
        );
    }
    let intent = CodexOperationIntent {
        operation_id: StableId::new(record.operation_id)?,
        thread_id: StableId::new(record.thread_id)?,
        method_id: StableId::new(record.method_id)?,
        payload_digest: Digest32::from_array(record.payload_digest),
        lease_payload_digest: Digest32::from_array(record.lease_payload_digest),
        deadline_ms: record.deadline_ms,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: Digest32::from_array(record.source_admission_digest),
            agent_generation: Generation::new(generation)?,
            session_id: StableId::new(record.session_id)?,
            client_user_message_id: StableId::new(record.client_user_message_id)?,
            user_input_digest: Digest32::from_array(record.user_input_digest),
            protocol_id: StableId::new(record.protocol_id)?,
            app_server_version: record.app_server_version,
            codex_home_digest: Digest32::from_array(record.codex_home_digest),
            connection_id: record.connection_id,
        }),
    };
    let observed = Digest32::of_parts(&[
        b"hepta.native.observed-turn.v1",
        owner.as_str().as_bytes(),
        &generation.to_be_bytes(),
        request_digest(&intent).as_array(),
        &record.payload_digest,
        Digest32::of_bytes(&record.terminal_payload).as_array(),
        Digest32::of_bytes(&record.output_payload).as_array(),
    ]);
    anyhow::ensure!(
        observed.into_array() == record.observation_digest,
        "native record observation digest differs"
    );
    Ok(observed)
}

fn require_plain_request(record: &Record) -> anyhow::Result<()> {
    let request: TurnStartParams = serde_json::from_slice(&record.request_payload)?;
    anyhow::ensure!(
        serde_json::to_vec(&request)? == record.request_payload,
        "native record request is not the exact canonical producer DTO"
    );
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
    } = request;
    anyhow::ensure!(
        thread_id == record.thread_id
            && client_user_message_id.as_deref() == Some(record.client_user_message_id.as_str())
            && additional_context.is_none()
            && responsesapi_client_metadata.is_none()
            && environments.as_ref().is_some_and(Vec::is_empty)
            && cwd.is_none()
            && runtime_workspace_roots.is_none()
            && approval_policy.is_none()
            && approvals_reviewer.is_none()
            && sandbox_policy.is_none()
            && permissions.is_none()
            && model.is_none()
            && service_tier.is_none()
            && effort.is_none()
            && summary.is_none()
            && personality.is_none()
            && output_schema.is_none()
            && collaboration_mode.is_none()
            && multi_agent_mode.is_none(),
        "native record contains an inherited context or override"
    );
    let [
        UserInput::Text {
            text,
            text_elements,
        },
    ] = input.as_slice()
    else {
        anyhow::bail!("native record requires one plain text input");
    };
    anyhow::ensure!(
        !text.is_empty() && text_elements.is_empty(),
        "native record requires one plain text input"
    );
    anyhow::ensure!(
        Digest32::of_bytes(&serde_json::to_vec(&input)?).into_array() == record.user_input_digest,
        "native record user input digest differs"
    );
    Ok(())
}
