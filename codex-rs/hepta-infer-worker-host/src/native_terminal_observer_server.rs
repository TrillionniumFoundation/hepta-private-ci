//! Protected v1 Observer listener embedded beside the actual native turn owner.
//! This is not a standalone remote Observer or an authority/key loader. Only
//! process-local observed turns reach the injected, separately authorized owner.

use std::fs::File;
use std::future::Future;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::fs::MetadataExt;
use std::sync::Arc;

use codex_hepta_agentd::NativeTerminalCaptureBindingV1;
use codex_hepta_agentd::NativeTerminalSignedOutcomeWireV1;
use codex_hepta_agentd::SignedNativeTerminalOutcomeV1;
#[cfg(test)]
use codex_hepta_agentd::native_terminal_outcome_relation_payload_v1;
use codex_hepta_infer_core::durable_control::capture::MAX_CAPTURE_REQUEST_BYTES_V1;
use codex_hepta_neuron::AnchorWitnessStore;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::net::UnixStream;
use tokio_util::sync::CancellationToken;

use super::Digest32;
use super::NativeObservedTurnV1;
use super::NativeTurnObservationOwnerV1;
use super::Result;
use super::codex_request_digest;
use super::observer_transport::UnixNativeObserverConfigV1;
use super::observer_transport::UnixNativeTerminalObserverV1;
use super::observer_wire::*;

#[path = "native_terminal_observer_store.rs"]
mod store;
use store::AttemptStore;

/// The trusted embedding supplies an existing Outcome authority, never a wire
/// caller. Implementations must check current source/ledger/Decision authority,
/// independently assess the outcome, and sign both original v2 Outcome and v1
/// relation with the active Observer identity. Physical completion is not value.
/// A cancelled/failed call stays Pending and must never be invoked again for
/// that attempt; this listener's Query returns only its retained exact response.
pub trait NativeObservedOutcomeAuthorityV1: Send + Sync {
    fn observe(
        &self,
        request: &NativeObserverRequestV1,
        payload: &NativeObserverPayloadV1,
        observed: &NativeObservedTurnV1,
    ) -> impl Future<Output = Result<SignedNativeTerminalOutcomeV1>> + Send;

    /// Explicit typed-profile opt-in. The implementation checks current owner
    /// authority and independently signs the complete V3 relation and Outcome.
    /// Existing authorities reject this profile without manufacturing a label.
    fn observe_typed_retrieval(
        &self,
        _request: &NativeObserverRequestV1,
        _payload: &NativeTypedRetrievalObserverPayloadV3,
        _observed: &NativeObservedTurnV1,
    ) -> impl Future<Output = Result<SignedNativeTerminalOutcomeV1>> + Send {
        async { Err("typed retrieval Observer authority is not configured".into()) }
    }
}

/// Original private journal plus an independently durable host-owned frontier.
/// The host authenticates witness scope/generation and protects it from rollback
/// with the journal; replacing both by matching old snapshots defeats recovery.
pub struct NativeObserverAttemptStorageV1 {
    pub file: File,
    pub witness: Box<dyn AnchorWitnessStore + Send>,
    pub maximum_attempts: usize,
}

pub struct UnixNativeTerminalObserverServerV1<A> {
    listener: UnixListener,
    config: UnixNativeObserverConfigV1,
    endpoint: Digest32,
    socket_identity: (u64, u64),
    worker_uid: u32,
    observations: Arc<NativeTurnObservationOwnerV1>,
    authority: A,
    store: AttemptStore,
}

impl<A: NativeObservedOutcomeAuthorityV1> UnixNativeTerminalObserverServerV1<A> {
    /// The host binds a private socket and durably names its original private
    /// attempt file before construction. Neither path is accepted from requests.
    /// This server does not remove socket paths or mutate process-wide umask.
    pub fn new(
        listener: UnixListener,
        config: UnixNativeObserverConfigV1,
        worker_uid: u32,
        observations: Arc<NativeTurnObservationOwnerV1>,
        authority: A,
        storage: NativeObserverAttemptStorageV1,
    ) -> Result<Self> {
        let client = UnixNativeTerminalObserverV1::new(config.clone())?;
        if config.uid != rustix::process::geteuid().as_raw()
            || listener.local_addr()?.as_pathname() != Some(config.socket.as_path())
        {
            return Err("Observer listener differs from trusted endpoint".into());
        }
        let identity = protected_socket(&config)?;
        let endpoint = client.endpoint_digest();
        Ok(Self {
            listener,
            config,
            endpoint,
            socket_identity: identity,
            worker_uid,
            observations,
            authority,
            store: AttemptStore::open(
                storage.file,
                storage.witness,
                endpoint,
                storage.maximum_attempts,
            )?,
        })
    }

    /// Bounded serial admission; stopping or timing out an admitted owner call
    /// preserves Pending. Invalid owner replies also stay Pending. Completed
    /// responses are retained before socket writes, so Query recovers lost replies.
    /// Query never invokes authority; an intact independent witness
    /// fences journal rollback instead of forgetting an admitted attempt.
    pub async fn serve(mut self, cancellation: CancellationToken) -> Result<()> {
        loop {
            let (stream, _) = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Ok(()),
                accepted = self.listener.accept() => accepted?,
            };
            let duration = self.config.timeout;
            tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Ok(()),
                _ = tokio::time::timeout(duration, self.exchange(stream)) => {},
            }
            if self.store.poisoned {
                return Err("Observer persistence uncertain; reopen original attempt file".into());
            }
        }
    }

    async fn exchange(&mut self, mut stream: UnixStream) -> Result<()> {
        if stream.peer_cred()?.uid() != self.worker_uid
            || protected_socket(&self.config)? != self.socket_identity
        {
            return Err("Observer caller or endpoint changed".into());
        }
        let mut prefix = [0_u8; 4];
        stream.read_exact(&mut prefix).await?;
        let size = usize::try_from(u32::from_be_bytes(prefix))?;
        if size == 0 || size > MAX_CAPTURE_REQUEST_BYTES_V1 * 6 + 4096 {
            return Err("Observer request frame exceeds bound".into());
        }
        let mut bytes = vec![0; size];
        stream.read_exact(&mut bytes).await?;
        let response = self.process(serde_json::from_slice(&bytes)?).await?;
        if stream.peer_cred()?.uid() != self.worker_uid
            || protected_socket(&self.config)? != self.socket_identity
        {
            return Err("Observer caller or endpoint changed before reply".into());
        }
        stream
            .write_all(&u32::try_from(response.len())?.to_be_bytes())
            .await?;
        stream.write_all(response.as_bytes()).await?;
        stream.flush().await?;
        Ok(())
    }

    async fn process(&mut self, request: NativeObserverRequestV1) -> Result<String> {
        validate_identity(&request)?;
        let response = |result| NativeObserverResponseV1 {
            schema_version: NATIVE_OBSERVER_SCHEMA_V1,
            attempt_id: request.attempt_id.clone(),
            request_digest: request.request_digest.clone(),
            result,
        };
        match request.operation {
            NativeObserverOperationV1::Query => {
                if request.request_json.is_some() {
                    return Err("Observer Query must not submit a task".into());
                }
                return Ok(self.store.query(&request)?.unwrap_or(serde_json::to_string(
                    &response(NativeObserverResponseStateV1::Pending),
                )?));
            }
            NativeObserverOperationV1::Submit => {}
        }
        let (payload, binding) = decode_submission(&request, self.endpoint)?;
        let observed = &binding.observation;
        let (output, support) = match &payload {
            VersionedNativeObserverPayload::Native(value) => {
                (&value.output, binding.outcome_support_digest()?)
            }
            VersionedNativeObserverPayload::TypedRetrieval(value) => {
                (&value.output, value.binding()?.outcome_support_digest()?)
            }
            VersionedNativeObserverPayload::Retrieval(_) => {
                return Err("unsupported Observer listener profile".into());
            }
        };
        if !self.store.begin(request.clone())? {
            return Ok(self
                .store
                .query(&request)?
                .unwrap_or(serde_json::to_string(&response(
                    NativeObserverResponseStateV1::Pending,
                ))?));
        }
        let captured = self.observations.get(observed.operation_id.as_str())?;
        let Some(captured) = captured else {
            return self
                .store
                .finish(response(NativeObserverResponseStateV1::Refused {
                    reason: "original process-local turn observation is unavailable".into(),
                }));
        };
        let intent = captured.binding();
        let physical = intent
            .app_server_binding
            .as_ref()
            .ok_or("missing observed request binding")?;
        if captured.owner() != &observed.agent_id
            || captured.generation() != observed.spawn_generation
            || physical.client_user_message_id != observed.operation_id
            || intent.operation_id.as_str()
                != format!(
                    "native:{}",
                    Digest32::of_bytes(observed.operation_id.as_str().as_bytes())
                )
            || intent.thread_id != observed.thread_id
            || physical.source_admission_digest != observed.native_payload_digest
            || physical.source_admission_digest != observed.source_admission_digest
            || codex_request_digest(intent) != observed.codex_request_digest
            || captured.output_payload() != serde_json::to_vec(output)?
        {
            return self
                .store
                .finish(response(NativeObserverResponseStateV1::Refused {
                    reason: "submitted capture differs from the original observed turn".into(),
                }));
        }
        if let VersionedNativeObserverPayload::TypedRetrieval(value) = &payload
            && value.require_observed_context(&captured).is_err()
        {
            return self
                .store
                .finish(response(NativeObserverResponseStateV1::Refused {
                    reason: "typed capture differs from original observed Context bytes".into(),
                }));
        }
        let result = match &payload {
            VersionedNativeObserverPayload::Native(value) => {
                self.authority.observe(&request, value, &captured).await
            }
            VersionedNativeObserverPayload::TypedRetrieval(value) => {
                self.authority
                    .observe_typed_retrieval(&request, value, &captured)
                    .await
            }
            VersionedNativeObserverPayload::Retrieval(_) => {
                return Err("unsupported Observer listener profile".into());
            }
        };
        let signed = match result {
            Ok(signed) => signed,
            Err(_) => {
                return Ok(serde_json::to_string(&response(
                    NativeObserverResponseStateV1::Pending,
                ))?);
            }
        };
        let principal = &self.config.principal_id;
        if signed.outcome.episode_id != observed.run_id
            || signed.outcome.support_digest != support
            || &signed.outcome.observer.principal_id != principal
            || &signed.outcome_evidence.principal_id != principal
            || &signed.relation_evidence.principal_id != principal
            || signed.relation_evidence.payload_digest
                != Digest32::of_bytes(&payload.relation_payload(&signed)?)
        {
            return Err("Observer authority returned an unrelated signed outcome".into());
        }
        let wire = NativeTerminalSignedOutcomeWireV1::from_signed(&signed);
        wire.clone().into_signed()?;
        self.store
            .finish(response(NativeObserverResponseStateV1::Signed {
                signed: Box::new(wire),
            }))
    }
}

fn validate_identity(request: &NativeObserverRequestV1) -> Result<()> {
    if request.schema_version != NATIVE_OBSERVER_SCHEMA_V1 {
        return Err("unsupported Observer request schema".into());
    }
    for value in [&request.attempt_id, &request.request_digest] {
        let digest: Digest32 = value.parse()?;
        if digest.is_zero() || digest.to_string() != *value {
            return Err("invalid Observer request identity".into());
        }
    }
    Ok(())
}

fn decode_submission(
    request: &NativeObserverRequestV1,
    endpoint: Digest32,
) -> Result<(
    VersionedNativeObserverPayload,
    NativeTerminalCaptureBindingV1,
)> {
    validate_identity(request)?;
    if request.operation != NativeObserverOperationV1::Submit {
        return Err("Observer attempt must begin with Submit".into());
    }
    let body = request
        .request_json
        .as_ref()
        .ok_or("missing Observer payload")?;
    if body.is_empty()
        || body.len() > MAX_CAPTURE_REQUEST_BYTES_V1
        || Digest32::of_bytes(body.as_bytes()).to_string() != request.request_digest
    {
        return Err("Observer payload size or digest mismatch".into());
    }
    let payload = VersionedNativeObserverPayload::decode(body)?;
    let (binding, physical, ledger, observer, predecessor) = match &payload {
        VersionedNativeObserverPayload::Native(value) => (
            value.binding()?,
            &value.native_record_digest,
            &value.ledger_binding_digest,
            &value.observer_endpoint_digest,
            &value.expected_predecessor,
        ),
        VersionedNativeObserverPayload::TypedRetrieval(value) => (
            value.binding()?.terminal,
            &value.native_record_digest,
            &value.ledger_binding_digest,
            &value.observer_endpoint_digest,
            &value.expected_predecessor,
        ),
        VersionedNativeObserverPayload::Retrieval(_) => {
            return Err("unsupported Observer listener profile".into());
        }
    };
    let identity = serde_json::to_vec(&(
        binding.observation.operation_id.as_str(),
        physical,
        ledger,
        observer,
        predecessor,
        &request.request_digest,
        body,
    ))?;
    if observer != &endpoint.to_string()
        || Digest32::of_parts(&[b"hepta.native-capture.attempt.v1\0", &identity]).to_string()
            != request.attempt_id
    {
        return Err("Observer attempt or endpoint binding mismatch".into());
    }
    Ok((payload, binding))
}

fn protected_socket(config: &UnixNativeObserverConfigV1) -> Result<(u64, u64)> {
    let socket = std::fs::symlink_metadata(&config.socket)?;
    if !socket.file_type().is_socket() || socket.uid() != config.uid || socket.mode() & 0o077 != 0 {
        return Err("Observer socket must be private and owner-bound".into());
    }
    for directory in config
        .socket
        .parent()
        .ok_or("Observer socket parent")?
        .ancestors()
    {
        let metadata = std::fs::symlink_metadata(directory)?;
        let sticky_root = metadata.uid() == 0 && metadata.mode() & 0o1000 != 0;
        if !metadata.is_dir()
            || ![0, config.uid].contains(&metadata.uid())
            || (metadata.mode() & 0o022 != 0 && !sticky_root)
        {
            return Err("Observer socket ancestry is not protected".into());
        }
    }
    Ok((socket.dev(), socket.ino()))
}

#[cfg(test)]
#[path = "native_terminal_observer_server_tests.rs"]
mod tests;
