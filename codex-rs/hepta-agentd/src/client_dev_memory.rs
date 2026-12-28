//! One bounded request to the explicitly configured development owner path.
use codex_hepta_agent_protocol::MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES;

use crate::AgentdError;
use crate::AgentdMethod;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::dev_native_record_diagnostics::DevNativeRecordStage;

use super::AgentdClient;

impl AgentdClient {
    /// Send owner-approved record bytes once. This never imports a live turn or
    /// grants Replay. Any timeout or rejected response is unresolved; callers
    /// must not retry the original write or infer its absence.
    pub async fn remember_dev_native_record(
        &self,
        record_json: String,
    ) -> Result<serde_json::Value, AgentdError> {
        if serde_json::to_vec(&record_json)?.len() > MAX_DEV_NATIVE_RECORD_JSON_STRING_BYTES {
            return Err(AgentdError::Invalid(
                "native record cannot fit its complete response frame".to_string(),
            ));
        }
        let expected_running_generation =
            self.spawn_generation
                .checked_add(/*rhs*/ 1)
                .ok_or_else(|| {
                    AgentdError::Invalid(
                        "dev native record running generation overflow".to_string(),
                    )
                })?;
        let response = self
            .send(AgentdRequest {
                schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: AgentdMethod::DevNativeRecordRemember { record_json },
            })
            .await?;
        match response.payload {
            AgentdPayload::DevNativeRecordStored { record } => {
                if response.current_generation != expected_running_generation {
                    return Err(AgentdError::Protocol(
                        "dev native record response generation is not Running".to_string(),
                    ));
                }
                Ok(record)
            }
            AgentdPayload::Error { code, message } => {
                // The existing control server serializes AgentdError::Display.
                // Its error envelope echoes the request's spawn generation;
                // this diagnostic is never a live generation or write Ack.
                // Accept its exact Protocol envelope, then re-create only a
                // fixed stage. Never expose the received arbitrary message.
                let message = match (
                    code.as_str(),
                    message
                        .strip_prefix("agentd protocol error: ")
                        .and_then(DevNativeRecordStage::from_public_stage_message),
                ) {
                    ("request_rejected", Some(stage)) => stage.public_stage_message(),
                    _ => "dev native record response did not confirm the write",
                };
                Err(AgentdError::Protocol(message.to_string()))
            }
            _ => Err(AgentdError::Protocol(
                "dev native record response did not confirm the write".to_string(),
            )),
        }
    }
}

#[cfg(all(test, unix))]
#[path = "client_dev_memory_tests.rs"]
mod tests;
