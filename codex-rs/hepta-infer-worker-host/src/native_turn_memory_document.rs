//! Private complete document codec. Decoding creates stored claims, never a live
//! NativeObservedTurnV1 or a transport observation capability.

use std::io::Write;

use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStatus;
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::TURN_START_METHOD_ID;
use codex_hepta_codex_adapter::adapt_request;
use codex_hepta_codex_adapter::request_digest;
use codex_hepta_contracts::AgentId;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::super::NativeRunOutput;
use super::MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1;
use super::NativeObservedTurnV1;
use super::NativeTurnReplayErrorV1 as Error;

const PROFILE: &str = "hepta.native.stored-turn-memory.v1";

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Document {
    profile: String,
    pub(super) owner: String,
    pub(super) generation: u64,
    pub(super) observation_digest: [u8; 32],
    pub(super) request_digest: [u8; 32],
    authority_mask: u8,
    binding: Intent,
    pub(super) request_payload: Vec<u8>,
    pub(super) terminal_payload: Vec<u8>,
    pub(super) output_payload: Vec<u8>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Intent {
    operation_id: String,
    thread_id: String,
    method_id: String,
    payload_digest: [u8; 32],
    lease_payload_digest: [u8; 32],
    deadline_ms: u64,
    app_server: AppServer,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct AppServer {
    source_admission_digest: [u8; 32],
    agent_generation: u64,
    session_id: String,
    client_user_message_id: String,
    user_input_digest: [u8; 32],
    protocol_id: String,
    app_server_version: String,
    codex_home_digest: [u8; 32],
    connection_id: u64,
}

impl Document {
    pub(super) fn from_observed(value: &NativeObservedTurnV1) -> Result<Self, Error> {
        // Keep the original V1 identity domain. Never erase a finite teacher
        // profile to make a newer live observation fit the historical codec.
        if value.teacher_profile_digest().is_some() {
            return Err(Error::Binding("finite teacher profile is not Memory V1"));
        }
        // This is only a cheap pre-clone bound. The complete encoded document
        // has a separate enforced ceiling, before any source/Memory append.
        if value
            .request_payload()
            .len()
            .saturating_add(value.terminal_payload().len())
            .saturating_add(value.output_payload().len())
            > MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1
        {
            return Err(Error::MemoryBound);
        }
        // Future binding fields are a compile-time obligation; no product
        // binding is silently dropped through the older intent wire profile.
        let CodexOperationIntent {
            operation_id,
            thread_id,
            method_id,
            payload_digest,
            lease_payload_digest,
            deadline_ms,
            app_server_binding,
        } = value.binding();
        let AppServerRequestBinding {
            source_admission_digest,
            agent_generation,
            session_id,
            client_user_message_id,
            user_input_digest,
            protocol_id,
            app_server_version,
            codex_home_digest,
            connection_id,
        } = app_server_binding
            .as_ref()
            .ok_or(Error::Binding("missing product binding"))?;
        Ok(Self {
            profile: PROFILE.into(),
            owner: value.owner().as_str().into(),
            generation: value.generation(),
            observation_digest: value.digest().into_array(),
            request_digest: request_digest(value.binding()).into_array(),
            authority_mask: value.authority().flags().wire_mask(),
            binding: Intent {
                operation_id: operation_id.to_string(),
                thread_id: thread_id.to_string(),
                method_id: method_id.to_string(),
                payload_digest: payload_digest.into_array(),
                lease_payload_digest: lease_payload_digest.into_array(),
                deadline_ms: *deadline_ms,
                app_server: AppServer {
                    source_admission_digest: source_admission_digest.into_array(),
                    agent_generation: agent_generation.get(),
                    session_id: session_id.to_string(),
                    client_user_message_id: client_user_message_id.to_string(),
                    user_input_digest: user_input_digest.into_array(),
                    protocol_id: protocol_id.to_string(),
                    app_server_version: app_server_version.clone(),
                    codex_home_digest: codex_home_digest.into_array(),
                    connection_id: *connection_id,
                },
            },
            request_payload: value.request_payload().to_vec(),
            terminal_payload: value.terminal_payload().to_vec(),
            output_payload: value.output_payload().to_vec(),
        })
    }

    pub(super) fn encode(&self) -> Result<String, Error> {
        let mut writer = BoundedDocument {
            bytes: Vec::with_capacity(MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1),
            exceeded: false,
        };
        let result = serde_json::to_writer(&mut writer, self);
        if writer.exceeded {
            return Err(Error::MemoryBound);
        }
        result?;
        String::from_utf8(writer.bytes).map_err(|_| Error::Binding("document UTF-8"))
    }

    pub(super) fn decode(content: &str) -> Result<(Self, AgentId), Error> {
        if content.len() > MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1 {
            return Err(Error::MemoryBound);
        }
        let document: Self = serde_json::from_str(content)?;
        if document.encode()? != content {
            return Err(Error::Binding("noncanonical stored document"));
        }
        let owner = document.validate()?;
        Ok((document, owner))
    }

    pub(super) fn validate(&self) -> Result<AgentId, Error> {
        let owner =
            AgentId::parse(self.owner.as_str()).map_err(|_| Error::Binding("owner identity"))?;
        if self.profile != PROFILE
            || self.authority_mask != 0
            || self.generation == 0
            || owner.as_str() != self.owner
            || self.binding.app_server.agent_generation != self.generation
        {
            return Err(Error::Binding("profile, owner, generation or authority"));
        }
        let id = |value: &str| {
            StableId::new(value).map_err(|_| Error::Binding("stored stable identity"))
        };
        let product = &self.binding.app_server;
        let intent = CodexOperationIntent {
            operation_id: id(&self.binding.operation_id)?,
            thread_id: id(&self.binding.thread_id)?,
            method_id: id(&self.binding.method_id)?,
            payload_digest: Digest32::from_array(self.binding.payload_digest),
            lease_payload_digest: Digest32::from_array(self.binding.lease_payload_digest),
            deadline_ms: self.binding.deadline_ms,
            app_server_binding: Some(AppServerRequestBinding {
                source_admission_digest: Digest32::from_array(product.source_admission_digest),
                agent_generation: Generation::new(product.agent_generation)
                    .map_err(|_| Error::Binding("stored generation"))?,
                session_id: id(&product.session_id)?,
                client_user_message_id: id(&product.client_user_message_id)?,
                user_input_digest: Digest32::from_array(product.user_input_digest),
                protocol_id: id(&product.protocol_id)?,
                app_server_version: product.app_server_version.clone(),
                codex_home_digest: Digest32::from_array(product.codex_home_digest),
                connection_id: product.connection_id,
            }),
        };
        // Reuse the original static metadata validator at the historical zero
        // clock. This is not a fresh admission, lease or observed event.
        adapt_request(/*now_ms*/ 0, intent.clone())
            .map_err(|_| Error::Binding("stored request metadata"))?;
        let digest = request_digest(&intent);
        if intent.method_id.as_str() != TURN_START_METHOD_ID
            || intent.payload_digest != Digest32::of_bytes(&self.request_payload)
            || digest.into_array() != self.request_digest
            || Digest32::of_parts(&[
                b"hepta.native.observed-turn.v1",
                owner.as_str().as_bytes(),
                &self.generation.to_be_bytes(),
                digest.as_array(),
                intent.payload_digest.as_array(),
                Digest32::of_bytes(&self.terminal_payload).as_array(),
                Digest32::of_bytes(&self.output_payload).as_array(),
            ])
            .into_array()
                != self.observation_digest
        {
            return Err(Error::Binding("stored observation content"));
        }
        let request: TurnStartParams = serde_json::from_slice(&self.request_payload)?;
        let terminal: TurnCompletedNotification = serde_json::from_slice(&self.terminal_payload)?;
        let output: NativeRunOutput = serde_json::from_slice(&self.output_payload)?;
        if request.thread_id != self.binding.thread_id
            || request.client_user_message_id.as_deref()
                != Some(product.client_user_message_id.as_str())
            || Digest32::of_bytes(&serde_json::to_vec(&request.input)?).into_array()
                != product.user_input_digest
            || terminal.thread_id != self.binding.thread_id
            || terminal.turn.id != output.turn_id
            || terminal.turn.status != TurnStatus::Completed
            || output.thread_id != self.binding.thread_id
            || !output.succeeded()
            || StableId::new(output.turn_id.as_str()).is_err()
            || output.model.is_empty()
            || output.model.len() > 256
            || output.model_provider.is_empty()
            || output.model_provider.len() > 256
            || output
                .codex_terminal_correlation_digest
                .as_deref()
                .is_none_or(|value| value.parse::<Digest32>().is_err())
        {
            return Err(Error::Binding("stored request/terminal/output relation"));
        }
        Ok(owner)
    }
}

struct BoundedDocument {
    bytes: Vec<u8>,
    exceeded: bool,
}
impl Write for BoundedDocument {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        if bytes.len() > MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1 - self.bytes.len() {
            self.exceeded = true;
            return Err(std::io::Error::other("native Memory document bound"));
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }
    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}
