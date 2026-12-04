//! Explicit process opt-in. This file carries only existing public claims and
//! endpoint identities; it supplies no learning signer, root or source grant.

use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_agentd::NativeCaptureDecisionWireV1;
use codex_hepta_agentd::NativeCapturePreflightReceiptV1;
use codex_hepta_agentd::NativeCapturePreflightV1;
use codex_hepta_agentd::NativeCaptureProcessClientV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_types::StableId;
use serde::Deserialize;

use super::super::NativeWorkerConfig;
use super::super::control::native_source_payload_digest;
use super::super::observer_transport::UnixNativeObserverConfigV1;
use super::*;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    schema: String,
    agent_id: AgentId,
    generation: u64,
    owner_socket: PathBuf,
    owner_descriptor_digest: String,
    policy_id: String,
    decision: NativeCaptureDecisionWireV1,
    observer_socket: PathBuf,
    observer_uid: u32,
    observer_principal: String,
    timeout_ms: u64,
}

impl NativeDurableTerminalLearningV1 {
    pub fn open_process(
        path: &Path,
        expected_digest: Digest32,
        worker: &NativeWorkerConfig,
    ) -> Result<Self> {
        let bytes = crate::final_use_authorizer::read_private_config(path)?;
        if expected_digest.is_zero() || Digest32::of_bytes(&bytes) != expected_digest {
            return Err("native capture configuration digest".into());
        }
        let value: Config = serde_json::from_slice(&bytes)?;
        let owner_socket = codex_hepta_agentd::native_capture_socket_path_v1(&worker.agentd_socket);
        if value.schema != "hepta.worker.native-capture.v1"
            || value.agent_id != worker.agent_id
            || value.generation != worker.generation
            || value.owner_socket != owner_socket
        {
            return Err("native capture configuration identity or owner endpoint".into());
        }
        let timeout = Duration::from_millis(value.timeout_ms);
        let client = NativeCaptureProcessClientV1::new(
            value.owner_socket,
            value.owner_descriptor_digest.parse()?,
            timeout,
        )?;
        let observer = UnixNativeTerminalObserverV1::new(UnixNativeObserverConfigV1 {
            socket: value.observer_socket,
            uid: value.observer_uid,
            principal_id: StableId::new(value.observer_principal)?,
            timeout,
        })?;
        Ok(Self {
            runtime: CaptureEndpointV1::Process(client),
            policy_id: Sha256Digest::parse(value.policy_id)?,
            decision: value.decision.original,
            observer,
            timeout,
        })
    }

    pub(super) async fn process_preflight(
        &self,
        driver: &AppServerModelDriver,
        control: &DurableInferenceControl,
        request: &NativeIntelligenceLearningRunV1,
        cancellation: &CancellationToken,
    ) -> Result<Option<NativeCapturePreflightReceiptV1>> {
        let CaptureEndpointV1::Process(client) = &self.runtime else {
            return Ok(None);
        };
        // An uncertain/terminal provider run is recovery-only. In particular a
        // lost append reply cannot mint another preflight or prepared handle.
        if control
            .native_capture_record(&request.admission.request_id)?
            .is_some()
            || control
                .native_record(&request.admission.request_id)
                .is_some_and(|record| record.state != NativeReservationState::Reserved)
        {
            return Ok(None);
        }
        let deadline = Instant::now() + self.timeout;
        self.observer
            .preflight_endpoint(deadline, cancellation)
            .await?;
        let now_ms = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
        let lifetime = u64::try_from((driver.config.timeout + self.timeout).as_millis())?;
        let deadline_ms = now_ms
            .checked_add(lifetime)
            .ok_or("capture deadline overflow")?;
        let receipt = tokio::select! {
            biased;
            _ = cancellation.cancelled() => return Err("capture preflight cancelled before provider dispatch".into()),
            reply = client.preflight(NativeCapturePreflightV1 {
                agent_id: driver.config.agent_id.clone(), spawn_generation: driver.config.generation,
                operation_id: StableId::new(&request.admission.request_id)?,
                run_id: StableId::new(&request.intelligence.run_id)?,
                handoff_revision: request.intelligence.expected_revision,
                context_digest: request.intelligence.context_digest.parse()?,
                envelope_digest: request.intelligence.envelope_digest.parse()?,
                native_payload_digest: native_source_payload_digest(&request.prompt, &request.context_query,
                    &driver.config.agentd_socket, driver.config.timeout.as_millis(), Some(&request.intelligence))?.parse()?,
                model: driver.config.model.clone(), policy_id: self.policy_id.as_str().to_owned(),
                decision: NativeCaptureDecisionWireV1 { original: self.decision.clone() },
                observer_principal: self.observer.principal_id().clone(),
                observer_endpoint_digest: self.observer.endpoint_digest(), deadline_ms,
            }) => reply?,
        };
        Ok(Some(receipt))
    }
}
