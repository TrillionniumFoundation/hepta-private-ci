use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_memory::H7SignedArtifactEnvelope;
use codex_uds::UnixStream;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::time::Instant;
use tokio::time::timeout_at;

use crate::DurableReleaseTransaction;
use crate::H7H89ProductionGrant;
use crate::ProductionMutationState;
use crate::ProductionRecoveryDecision;
use crate::SupervisorError;
use crate::daemon_protocol::MAX_SUPERVISORD_CONTROL_FRAME_BYTES;
use crate::daemon_protocol::SUPERVISORD_CONTROL_SCHEMA_VERSION;
use crate::daemon_protocol::SupervisordAgentStatus;
use crate::daemon_protocol::SupervisordControlFence;
use crate::daemon_protocol::SupervisordHealth;
use crate::daemon_protocol::SupervisordMethod;
use crate::daemon_protocol::SupervisordMutationAccepted;
use crate::daemon_protocol::SupervisordPayload;
use crate::daemon_protocol::SupervisordRequest;
use crate::daemon_protocol::SupervisordResponse;

#[path = "daemon_client_roster.rs"]
mod roster;

struct ReceivedPayload {
    payload: SupervisordPayload,
    frame_bytes: usize,
}

pub struct SupervisordClient {
    socket_path: PathBuf,
    next_request_id: AtomicU64,
    timeout: Duration,
}

impl SupervisordClient {
    pub fn new(socket_path: PathBuf) -> Result<Self, SupervisorError> {
        if !socket_path.is_absolute() {
            return Err(SupervisorError::Invalid(
                "supervisord client requires an absolute socket path".to_string(),
            ));
        }
        Ok(Self {
            socket_path,
            next_request_id: AtomicU64::new(1),
            timeout: Duration::from_secs(2),
        })
    }

    /// Read one selected module from the existing durable Supervisor owner.
    pub async fn runtime_module_selection(
        &self,
        module_id: String,
    ) -> Result<codex_hepta_agent_protocol::RuntimeModuleSelectionV1, SupervisorError> {
        codex_hepta_agent_protocol::validate_runtime_module_id(&module_id)
            .map_err(SupervisorError::Invalid)?;
        match self
            .send(SupervisordMethod::RuntimeModuleSelection {
                module_id: module_id.clone(),
            })
            .await?
        {
            SupervisordPayload::RuntimeModuleSelection { selection } => {
                selection.validate().map_err(SupervisorError::Invalid)?;
                if selection.module_id != module_id {
                    return Err(SupervisorError::Invalid(
                        "runtime module response identity mismatch".to_string(),
                    ));
                }
                Ok(selection)
            }
            payload => unexpected(payload),
        }
    }

    pub async fn health(&self) -> Result<SupervisordHealth, SupervisorError> {
        match self.send(SupervisordMethod::Health).await? {
            SupervisordPayload::Health(health) => Ok(health),
            payload => unexpected(payload),
        }
    }

    pub async fn roster(&self, limit: u16) -> Result<Vec<SupervisordAgentStatus>, SupervisorError> {
        roster::collect(self, limit).await
    }

    pub async fn snapshot(
        &self,
        agent_id: AgentId,
    ) -> Result<SupervisordAgentStatus, SupervisorError> {
        self.agent(SupervisordMethod::Snapshot { agent_id }).await
    }

    pub async fn release_selection(
        &self,
        agent_id: AgentId,
    ) -> Result<Option<DurableReleaseTransaction>, SupervisorError> {
        match self
            .send(SupervisordMethod::ReleaseSelection { agent_id })
            .await?
        {
            SupervisordPayload::ReleaseSelection { selection } => Ok(selection),
            payload => unexpected(payload),
        }
    }

    pub async fn production_mutation_status(
        &self,
        agent_id: AgentId,
    ) -> Result<Option<ProductionMutationState>, SupervisorError> {
        match self
            .send(SupervisordMethod::ProductionMutationStatus { agent_id })
            .await?
        {
            SupervisordPayload::ProductionMutationStatus { state } => Ok(state),
            payload => unexpected(payload),
        }
    }

    pub async fn resolve_production_recovery(
        &self,
        fence: SupervisordControlFence,
        decision: ProductionRecoveryDecision,
    ) -> Result<ProductionMutationState, SupervisorError> {
        match self
            .send(SupervisordMethod::ResolveProductionRecovery { fence, decision })
            .await?
        {
            SupervisordPayload::ProductionMutationStatus { state: Some(state) } => Ok(state),
            payload => unexpected(payload),
        }
    }

    pub async fn start(
        &self,
        fence: SupervisordControlFence,
        release_id: ReleaseId,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Start { fence, release_id })
            .await
    }

    pub async fn drain(
        &self,
        fence: SupervisordControlFence,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Drain { fence }).await
    }

    pub async fn stop(
        &self,
        fence: SupervisordControlFence,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Stop { fence }).await
    }

    pub async fn kill(
        &self,
        fence: SupervisordControlFence,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Kill { fence }).await
    }

    pub async fn restart(
        &self,
        fence: SupervisordControlFence,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Restart { fence }).await
    }

    pub async fn upgrade(
        &self,
        fence: SupervisordControlFence,
        release_id: ReleaseId,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Upgrade { fence, release_id })
            .await
    }

    pub async fn rollback(
        &self,
        fence: SupervisordControlFence,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::Rollback { fence }).await
    }

    pub async fn signed_upgrade(
        &self,
        fence: SupervisordControlFence,
        grant: H7H89ProductionGrant,
        h7_envelope: H7SignedArtifactEnvelope,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::SignedUpgrade {
            fence,
            grant,
            h7_envelope,
        })
        .await
    }

    pub async fn signed_rollback(
        &self,
        fence: SupervisordControlFence,
        grant: H7H89ProductionGrant,
        h7_envelope: H7SignedArtifactEnvelope,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        self.mutation(SupervisordMethod::SignedRollback {
            fence,
            grant,
            h7_envelope,
        })
        .await
    }

    async fn agent(
        &self,
        method: SupervisordMethod,
    ) -> Result<SupervisordAgentStatus, SupervisorError> {
        match self.send(method).await? {
            SupervisordPayload::Agent(status) => Ok(status),
            payload => unexpected(payload),
        }
    }

    async fn mutation(
        &self,
        method: SupervisordMethod,
    ) -> Result<SupervisordMutationAccepted, SupervisorError> {
        match self.send(method).await? {
            SupervisordPayload::MutationAccepted {
                operation,
                accepted_state_digest,
                agent,
                production_receipt,
            } => Ok(SupervisordMutationAccepted {
                operation,
                accepted_state_digest,
                agent,
                production_receipt,
            }),
            payload => unexpected(payload),
        }
    }

    async fn send(&self, method: SupervisordMethod) -> Result<SupervisordPayload, SupervisorError> {
        let received = self
            .send_response(
                method, /*deadline*/ None, /*response_budget*/ None,
            )
            .await?;
        payload_or_error(received.payload)
    }

    async fn send_response(
        &self,
        method: SupervisordMethod,
        deadline: Option<Instant>,
        response_budget: Option<usize>,
    ) -> Result<ReceivedPayload, SupervisorError> {
        let read_bound = response_budget
            .map_or(MAX_SUPERVISORD_CONTROL_FRAME_BYTES + 1, |remaining| {
                (remaining as u64).min(MAX_SUPERVISORD_CONTROL_FRAME_BYTES + 1)
            });
        if read_bound == 0 {
            return Err(SupervisorError::Invalid(
                "roster response byte budget exhausted".to_string(),
            ));
        }
        let phase_deadline = || deadline.unwrap_or_else(|| Instant::now() + self.timeout);
        let request_id = self.next_request_id.fetch_add(1, Ordering::Relaxed);
        // Keep timeout diagnostics independent of request fields and signed payloads.
        let method_name = match &method {
            SupervisordMethod::RuntimeModuleSelection { .. } => "runtime_module_selection",
            SupervisordMethod::Health => "health",
            SupervisordMethod::Roster { .. } => "roster",
            SupervisordMethod::RosterPage { .. } => "roster_page",
            SupervisordMethod::Snapshot { .. } => "snapshot",
            SupervisordMethod::ReleaseSelection { .. } => "release_selection",
            SupervisordMethod::ProductionMutationStatus { .. } => "production_mutation_status",
            SupervisordMethod::Start { .. } => "start",
            SupervisordMethod::Drain { .. } => "drain",
            SupervisordMethod::Stop { .. } => "stop",
            SupervisordMethod::Kill { .. } => "kill",
            SupervisordMethod::Restart { .. } => "restart",
            SupervisordMethod::Upgrade { .. } => "upgrade",
            SupervisordMethod::Rollback { .. } => "rollback",
            SupervisordMethod::SignedUpgrade { .. } => "signed_upgrade",
            SupervisordMethod::SignedRollback { .. } => "signed_rollback",
            SupervisordMethod::ResolveProductionRecovery { .. } => "resolve_production_recovery",
        };
        let request = SupervisordRequest::new(request_id, method);
        request
            .validate()
            .map_err(|_| SupervisorError::Invalid("invalid supervisord request".to_string()))?;
        let stream = timeout_at(phase_deadline(), UnixStream::connect(&self.socket_path))
            .await
            .map_err(|_| {
                SupervisorError::Invalid(format!(
                    "supervisord connect timed out: method={method_name}, request_id={request_id}"
                ))
            })??;
        let (reader, mut writer) = tokio::io::split(stream);
        let mut bytes = serde_json::to_vec(&request)
            .map_err(|error| SupervisorError::Invalid(format!("encode request: {error}")))?;
        bytes.push(b'\n');
        if bytes.len() as u64 > MAX_SUPERVISORD_CONTROL_FRAME_BYTES {
            return Err(SupervisorError::Invalid(
                "supervisord request exceeded frame bound".to_string(),
            ));
        }
        timeout_at(phase_deadline(), writer.write_all(&bytes))
            .await
            .map_err(|_| {
                SupervisorError::Invalid(format!(
                    "supervisord write timed out: method={method_name}, request_id={request_id}"
                ))
            })??;
        // The newline completes the request. The peer can already have sent its
        // response and closed, so a successful write-half shutdown is not a
        // prerequisite for reading and validating that response.
        // Apply the aggregate byte allowance before buffering socket reads.
        let mut reader = BufReader::new(reader.take(read_bound));
        let mut response_bytes = Vec::new();
        let count = timeout_at(phase_deadline(), reader.read_until(b'\n', &mut response_bytes))
            .await
            .map_err(|_| {
                let received_bytes = response_bytes.len();
                SupervisorError::Invalid(format!(
                    "supervisord read timed out: method={method_name}, request_id={request_id}, received_bytes={received_bytes}"
                ))
            })??;
        if count == 0
            || count as u64 > MAX_SUPERVISORD_CONTROL_FRAME_BYTES
            || !response_bytes.ends_with(b"\n")
        {
            let frame_limit = MAX_SUPERVISORD_CONTROL_FRAME_BYTES;
            let newline_terminated = response_bytes.ends_with(b"\n");
            return Err(SupervisorError::Invalid(format!(
                "supervisord returned an invalid bounded response: method={method_name}, request_id={request_id}, received_bytes={count}, frame_limit={frame_limit}, newline_terminated={newline_terminated}"
            )));
        }
        let response: SupervisordResponse = serde_json::from_slice(&response_bytes)
            .map_err(|error| SupervisorError::Invalid(format!("decode response: {error}")))?;
        if response.schema_version != SUPERVISORD_CONTROL_SCHEMA_VERSION
            || response.request_id != request_id
        {
            return Err(SupervisorError::Invalid(
                "supervisord response identity does not match request".to_string(),
            ));
        }
        Ok(ReceivedPayload {
            payload: response.payload,
            frame_bytes: count,
        })
    }
}

fn payload_or_error(payload: SupervisordPayload) -> Result<SupervisordPayload, SupervisorError> {
    match payload {
        SupervisordPayload::Error {
            code,
            message,
            actual: _,
        } => Err(SupervisorError::Invalid(format!(
            "supervisord rejected request ({code}): {message}"
        ))),
        payload => Ok(payload),
    }
}

fn unexpected<T>(payload: SupervisordPayload) -> Result<T, SupervisorError> {
    Err(SupervisorError::Invalid(format!(
        "supervisord returned unexpected payload {payload:?}"
    )))
}
