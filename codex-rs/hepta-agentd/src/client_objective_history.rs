//! Read-only objective history through the existing bounded control client.

use super::AgentdClient;
use super::unexpected;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;

impl AgentdClient {
    /// Read one exact request's historical publication. This never retries the
    /// request and cannot prove non-admission or an external-effect outcome.
    pub async fn objective_admission(
        &self,
        query: crate::ObjectiveAdmissionQuery,
    ) -> Result<crate::ObjectiveAdmissionOutcome, AgentdError> {
        match self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::ObjectiveAdmission { query },
            })
            .await?
            .payload
        {
            AgentdPayload::ObjectiveAdmission { outcome } => Ok(outcome),
            payload => unexpected(payload),
        }
    }
}
