//! Existing owner control requests retain their original identities and bounds.

use super::AgentdClient;
use super::unexpected;
use crate::AGENTD_CONTROL_SCHEMA_VERSION;
use crate::AgentRunCancellation;
use crate::AgentRunReceipt;
use crate::AgentdError;
use crate::AgentdPayload;
use crate::AgentdRequest;
use crate::HealthSnapshot;

impl AgentdClient {
    /// Operate the explicitly configured generation owner over its existing
    /// private socket. An uncertain response must be retried with the exact
    /// original request or inspected by its retained request digest.
    pub async fn generation(
        &self,
        request: codex_hepta_agent_protocol::GenerationControlRequestV1,
    ) -> Result<codex_hepta_agent_protocol::GenerationControlResponseV1, AgentdError> {
        match self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::Generation {
                    request: Box::new(request),
                },
            })
            .await?
            .payload
        {
            AgentdPayload::Generation(response) => Ok(response),
            payload => unexpected(payload),
        }
    }

    /// Read health and its lifecycle generation from the same identity-checked
    /// response. This generation can initialize a new admission; it must not
    /// replace the original generation of an already admitted run.
    pub async fn health_with_current_generation(
        &self,
    ) -> Result<(u64, HealthSnapshot), AgentdError> {
        let response = self
            .send(AgentdRequest::health(
                self.request_id(),
                self.spawn_generation,
            ))
            .await?;
        match response.payload {
            AgentdPayload::Health(snapshot) => Ok((response.current_generation, snapshot)),
            payload => unexpected(payload),
        }
    }

    /// Synchronize an already admitted source snapshot into the original owner.
    /// On an uncertain acknowledgement, retry identical bytes and source events.
    pub async fn import_episodic_snapshot(
        &self,
        snapshot_json: String,
    ) -> Result<crate::EpisodicSnapshotImportResult, AgentdError> {
        if snapshot_json.len() > codex_hepta_agent_protocol::MAX_EPISODIC_SNAPSHOT_IMPORT_BYTES {
            return Err(AgentdError::Invalid(
                "episodic control input exceeds 20 KiB".into(),
            ));
        }
        match self
            .send(AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: self.request_id(),
                spawn_generation: self.spawn_generation,
                method: crate::AgentdMethod::EpisodicSnapshotImport { snapshot_json },
            })
            .await?
            .payload
        {
            AgentdPayload::EpisodicSnapshotImported(receipt) => Ok(receipt),
            payload => unexpected(payload),
        }
    }

    pub async fn run_mark_bound_dispatched(
        &self,
        binding: crate::AgentRunBinding,
    ) -> Result<AgentRunReceipt, AgentdError> {
        match self
            .send(AgentdRequest::run_mark_bound_dispatched(
                self.request_id(),
                self.spawn_generation,
                binding,
            ))
            .await?
            .payload
        {
            AgentdPayload::RunReceipt(receipt) => Ok(receipt),
            payload => unexpected(payload),
        }
    }

    pub async fn run_cancel_bound(
        &self,
        binding: crate::AgentRunBinding,
        reason: String,
    ) -> Result<AgentRunCancellation, AgentdError> {
        match self
            .send(AgentdRequest::run_cancel_bound(
                self.request_id(),
                self.spawn_generation,
                binding,
                reason,
            ))
            .await?
            .payload
        {
            AgentdPayload::RunCancellation(cancellation) => Ok(cancellation),
            payload => unexpected(payload),
        }
    }

    /// Compare the frozen snapshot and context in the same lock as terminal CAS.
    pub async fn run_observe_bound_terminal(
        &self,
        observation: crate::AgentRunTerminalObservation,
    ) -> Result<AgentRunReceipt, AgentdError> {
        match self
            .send(AgentdRequest::run_observe_bound_terminal(
                self.request_id(),
                self.spawn_generation,
                observation,
            ))
            .await?
            .payload
        {
            AgentdPayload::RunReceipt(receipt) => Ok(receipt),
            payload => unexpected(payload),
        }
    }

    /// Read the original admitted tuple and current receipt in one owner lock.
    pub async fn run_reconciliation_state(
        &self,
        run_id: String,
    ) -> Result<Option<crate::AgentRunReconciliationState>, AgentdError> {
        match self
            .send(AgentdRequest::run_reconciliation_state(
                self.request_id(),
                self.spawn_generation,
                run_id,
            ))
            .await?
            .payload
        {
            AgentdPayload::RunReconciliationState { run } => Ok(run),
            payload => unexpected(payload),
        }
    }
}
