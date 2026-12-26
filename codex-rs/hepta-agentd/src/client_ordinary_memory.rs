use super::*;

impl AgentdClient {
    /// Explicit operator request over the existing authenticated local socket.
    /// No automatic save, Replay policy change, or provider retry is performed.
    pub async fn ordinary_memory_control(
        &self,
        request: crate::OrdinaryMemoryControlV1,
    ) -> Result<crate::OrdinaryMemoryResponseV1, AgentdError> {
        request.validate().map_err(AgentdError::Protocol)?;
        let response = self
            .send(AgentdRequest {
                schema_version: crate::AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::OrdinaryMemory { request },
            })
            .await?;
        match response.payload {
            AgentdPayload::OrdinaryMemory(response) => Ok(response),
            payload => unexpected(payload),
        }
    }
}
