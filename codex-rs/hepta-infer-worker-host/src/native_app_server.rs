//! Hosted model execution through the existing exact-generation Agent/App Server.
//!
//! This profile observes real turn events and token usage. It makes no claim
//! about local weights, accelerator memory, artifact selection or training.

use std::collections::HashMap;
use std::future::Future;
use std::path::PathBuf;
use std::pin::Pin;
use std::sync::Arc;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerClient;
use codex_app_server_client::RemoteAppServerConnectArgs;
use codex_app_server_client::RemoteAppServerEndpoint;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_client::RemoteObservedTypedRequestError;
use codex_app_server_protocol::AdditionalContextEntry;
use codex_app_server_protocol::AdditionalContextKind;
use codex_app_server_protocol::AskForApproval;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::SandboxMode;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::ThreadReadParams;
use codex_app_server_protocol::ThreadReadResponse;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_app_server_protocol::ThreadUnsubscribeParams;
use codex_app_server_protocol::TurnInterruptParams;
use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::TurnStartResponse;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use codex_hepta_agentd::AgentRunPhase;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::COGNITIVE_CONTEXT_REVALIDATION_CAPABILITY;
use codex_hepta_agentd::HealthSnapshot;
use codex_hepta_agentd::MAX_COGNITIVE_CONTEXT_BYTES;
use codex_hepta_codex_adapter::APP_SERVER_V2_PROTOCOL_ID;
use codex_hepta_codex_adapter::AdapterStatus;
use codex_hepta_codex_adapter::AppServerRequestBinding;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_codex_adapter::TURN_START_METHOD_ID;
use codex_hepta_codex_adapter::adapt_observed_event;
use codex_hepta_codex_adapter::adapt_observed_server_rejection;
use codex_hepta_codex_adapter::adapt_observed_thread_read_reconciliation;
use codex_hepta_codex_adapter::adapt_product_wire_v3;
use codex_hepta_codex_adapter::request_digest as codex_request_digest;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::EnteredUseToken;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
pub use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
use codex_hepta_infer_core::durable_control::native::NativeDispatchRejectionStatus;
pub use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
pub use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
pub use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use codex_utils_absolute_path::AbsolutePathBuf;

#[path = "native_agent_output.rs"]
mod agent_output;
use agent_output::AgentOutput;

#[path = "native_output.rs"]
mod native_output;

#[path = "native_turn_capture.rs"]
mod capture;
#[path = "native_run_control.rs"]
mod control;
#[path = "native_control_backend.rs"]
mod control_backend;
#[path = "native_reconciliation_history.rs"]
mod reconciliation_history;
#[path = "native_turn_replay.rs"]
mod replay;
use control_backend::NativeRunControl;
#[path = "native_observation_validation.rs"]
mod validation;
pub use capture::NativeCellActionSampleV1;
pub use capture::NativeCellInputCapacityV1;
pub use capture::NativeFiniteCellProfileV1;
pub use capture::NativeLexicalCaptureCapacityV1;
pub use capture::NativeLexicalInputCostV1;
pub use capture::NativeLexicalRecipeV1;
pub use capture::NativeObservedTurnV1;
pub use capture::NativePlainTurnReplayV1;
pub use capture::NativePlainTurnSaveFailureV1;
pub use capture::NativePlainTurnSavePhaseV1;
pub use capture::NativePreTargetCellInputV1;
pub use capture::NativePreTargetLexicalInputV1;
pub use capture::NativeStoredPlainTurnV1;
pub use capture::NativeTurnCaptureCapacityV1;
pub use capture::NativeTurnObservationOwnerV1;
use capture::PendingNativeTurn;
pub use capture::native_byte_class64_feature_space_digest_v1;
#[path = "native_turn_material.rs"]
mod material_capture;
#[path = "native_passive_output.rs"]
mod passive_capture;
#[path = "native_teacher_capture.rs"]
mod teacher_capture;
pub use control::NativeAdmission;
pub use control::NativeAuthorizedRunInput;
pub use control::NativeIntelligenceRunBinding;
pub use replay::NativeDevOwnerRecordReceiptV1;
pub use replay::NativeDevOwnerStoredTurnV1;
pub use replay::NativeStoredTurnV1;
pub use replay::NativeTurnRecordDestinationV1;
pub use replay::NativeTurnRecordReceiptV1;
pub use replay::NativeTurnReplayInputV1;

#[path = "native_turn_memory.rs"]
mod memory;
pub use memory::MAX_NATIVE_MEMORY_DOCUMENT_BYTES_V1;
pub use memory::NativeReplayTurnV1;
pub use memory::NativeStoredTurnV1 as NativeMemoryStoredTurnV1;
pub use memory::NativeTurnReplayErrorV1;
pub use passive_capture::NATIVE_PASSIVE_VISIBLE_PROFILE_V1;
pub use passive_capture::NativePassiveVisibleAnswerV1;
use passive_capture::PassiveAnswerCapture;
use passive_capture::PendingPassiveAnswer;
pub use teacher_capture::NativeTeacherProfileV1;
pub use teacher_capture::NativeVisibleTeacherAnswerV1;
use teacher_capture::PendingTeacherAnswer;
use teacher_capture::TeacherAnswerCapture;

#[path = "native_terminal_learning.rs"]
mod learning;
pub use learning::NativeIntelligenceLearningRunV1;
pub use learning::NativeLearningCaptureV1;
pub use learning::NativeLearningRunOutputV1;
pub use learning::NativeTerminalLearningV1;
pub use learning::NativeTerminalObserverV1;
#[path = "native_terminal_observer_wire.rs"]
mod observer_wire;
pub use observer_wire::NATIVE_OBSERVER_SCHEMA_V1;
pub use observer_wire::NativeObserverOperationV1;
pub use observer_wire::NativeObserverPayloadV1;
pub use observer_wire::NativeObserverRequestV1;
pub use observer_wire::NativeObserverResponseStateV1;
pub use observer_wire::NativeObserverResponseV1;

#[path = "native_terminal_observer_transport.rs"]
mod observer_transport;
pub use observer_transport::UnixNativeObserverConfigV1;
pub use observer_transport::UnixNativeTerminalObserverV1;

#[cfg(unix)]
#[path = "native_terminal_observer_server.rs"]
mod observer_server;
#[cfg(unix)]
pub use observer_server::NativeObservedOutcomeAuthorityV1;
#[cfg(unix)]
pub use observer_server::NativeObserverAttemptStorageV1;
#[cfg(unix)]
pub use observer_server::UnixNativeTerminalObserverServerV1;

#[path = "native_terminal_durable_learning.rs"]
mod durable_learning;
pub use durable_learning::NativeDurableCaptureRecoveryV1;
pub use durable_learning::NativeDurableCaptureV1;
pub use durable_learning::NativeDurableLearningRunOutputV1;
pub use durable_learning::NativeDurableTerminalLearningV1;

use tokio::time::Instant;
use tokio::time::timeout;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

// Fixed semantics of the persistent-history admission domain, shared with
// request construction. Embedding-owned policies retain their own authority.
const PERSISTENT_HISTORY_POLICY: [(&str, bool); 2] = [
    ("features.memories", false),
    ("memories.generate_memories", false),
];

const MAX_PROMPT_BYTES: usize = 32 * 1024;
const MAX_OUTPUT_BYTES: usize = 1024 * 1024;
const MAX_STOP_REASON_BYTES: usize = 4096;
const RPC_TIMEOUT: Duration = Duration::from_secs(5);
const INTERRUPT_GRACE: Duration = Duration::from_secs(3);
const TURN_START_RECONCILE_GRACE: Duration = Duration::from_secs(2);
const LOCAL_CANCELLED: &str = "cancelled";
const LOCAL_DEADLINE_ELAPSED: &str = "deadline elapsed";

fn truncate_utf8(value: &str, maximum_bytes: usize) -> &str {
    let mut end = value.len().min(maximum_bytes);
    while !value.is_char_boundary(end) {
        end -= 1;
    }
    &value[..end]
}

fn append_stop_reason(existing: Option<String>, note: String) -> String {
    let Some(existing) = existing.filter(|reason| !reason.is_empty()) else {
        return truncate_utf8(&note, MAX_STOP_REASON_BYTES).to_string();
    };
    let note = truncate_utf8(&note, MAX_STOP_REASON_BYTES.saturating_sub(2));
    let existing = truncate_utf8(
        &existing,
        MAX_STOP_REASON_BYTES.saturating_sub(note.len() + 2),
    );
    format!("{existing}; {note}")
}

#[cfg(test)]
struct FinalRevalidationTestHook {
    request_id: &'static str,
    reached: tokio::sync::Notify,
    release: tokio::sync::Notify,
}

#[cfg(test)]
static FINAL_REVALIDATION_TEST_HOOK: std::sync::OnceLock<
    std::sync::Mutex<Option<std::sync::Arc<FinalRevalidationTestHook>>>,
> = std::sync::OnceLock::new();

#[cfg(test)]
fn install_final_revalidation_test_hook(hook: std::sync::Arc<FinalRevalidationTestHook>) {
    *FINAL_REVALIDATION_TEST_HOOK
        .get_or_init(|| std::sync::Mutex::new(None))
        .lock()
        .expect("final revalidation test hook lock") = Some(hook);
}

#[cfg(test)]
async fn pause_before_final_revalidation_for_test(request_id: &str) {
    let hook = {
        let mut installed = FINAL_REVALIDATION_TEST_HOOK
            .get_or_init(|| std::sync::Mutex::new(None))
            .lock()
            .expect("final revalidation test hook lock");
        if installed
            .as_ref()
            .is_some_and(|hook| hook.request_id == request_id)
        {
            installed.take()
        } else {
            None
        }
    };
    if let Some(hook) = hook {
        hook.reached.notify_one();
        hook.release.notified().await;
    }
}

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub type TurnStartAuthorityFuture<'a> =
    Pin<Box<dyn Future<Output = Result<VerifiedUseToken>> + Send + 'a>>;

/// Host-owned final-use port. runtime.codex can request a claim for the exact
/// final binding, but it cannot construct a VerifiedUseToken itself.
pub trait TurnStartAuthorizer: Send + Sync {
    fn claim<'a>(&'a self, binding: FinalUseBinding) -> TurnStartAuthorityFuture<'a>;
}

/// Local operator-selected connection, fenced by the existing Agent identity.
pub struct NativeWorkerConfig {
    pub agentd_socket: PathBuf,
    pub agent_id: AgentId,
    pub generation: u64,
    pub model: String,
    pub timeout: Duration,
}

/// A real provider client. New requests use fresh ephemeral threads by default.
/// Persistent thread history requires explicit local-owner opt-in. The control
/// journal owns dispatch identity, local slot admission and settlement;
/// duplicate requests never start a turn.
pub struct AppServerModelDriver {
    config: NativeWorkerConfig,
    turn_start_authorizer: Option<Arc<dyn TurnStartAuthorizer>>,
    observation_owner: Option<Arc<NativeTurnObservationOwnerV1>>,
    persistent_thread_history: bool,
}

struct NativeRunRequest<'a> {
    request_id: &'a str,
    prompt: String,
    context_query: Option<String>,
    intelligence: Option<&'a NativeIntelligenceRunBinding>,
}

#[derive(Clone)]
struct CodexTurnBinding {
    intent: CodexOperationIntent,
    turn_id: StableId,
}

type ObservedTerminal = (
    RemoteAppServerObservedEvent,
    Option<PendingTeacherAnswer>,
    Option<PendingPassiveAnswer>,
);

impl AppServerModelDriver {
    pub fn new(config: NativeWorkerConfig) -> Result<Self> {
        if !config.agentd_socket.is_absolute()
            || config.generation == 0
            || config.model.is_empty()
            || config.model.len() > 256
            || config.timeout.is_zero()
            || config.timeout > Duration::from_secs(3600)
        {
            return Err("invalid native worker configuration".into());
        }
        Ok(Self {
            config,
            turn_start_authorizer: None,
            observation_owner: None,
            persistent_thread_history: false,
        })
    }

    /// Explicitly retain this driver's new thread histories in the exact Agent's
    /// existing Codex history store for later reconciliation. Prompts, attached
    /// context and responses may be retained; default drivers remain ephemeral.
    /// This mode requests ordinary automatic memories be disabled. Independent
    /// host policies still apply; it cannot guarantee no background work or fees.
    /// It grants no Hepta capture, training, sharing, replay or payment authority.
    /// Recovery still requires an actually readable, exactly correlated terminal;
    /// a completed notification alone does not prove durable history.
    pub fn with_persistent_thread_history(mut self) -> Self {
        self.persistent_thread_history = true;
        self
    }

    /// Attach the trusted-host final-use port. The production CLI requires this
    /// port and never owns an issuer private key.
    pub fn with_turn_start_authorizer(mut self, authorizer: Arc<dyn TurnStartAuthorizer>) -> Self {
        self.turn_start_authorizer = Some(authorizer);
        self
    }

    /// Explicit local capture only; it grants no training/sharing permission.
    pub fn with_observation_owner(
        mut self,
        owner: Arc<NativeTurnObservationOwnerV1>,
    ) -> Result<Self> {
        owner.require_config(&self.config)?;
        self.observation_owner = Some(owner);
        Ok(self)
    }

    /// Reconcile a previously prepared/dispatched operation without issuing a
    /// new turn/start. Only an opaque thread/read response from the current
    /// exact-generation Agent/App Server may settle the durable record.
    pub(super) async fn reconcile_existing(
        &self,
        record: &NativeRunRecord,
        expected_prompt: &str,
    ) -> Result<Option<NativeRunOutput>> {
        if record.request.principal_id != self.config.agent_id.to_string()
            || record.request.worker_generation != self.config.generation
            || record.request.model != self.config.model
        {
            return Err("durable native request no longer matches configured Agent/model".into());
        }
        let Some(dispatch) = record.dispatch.as_ref() else {
            return Ok(None);
        };
        let (
            Some(payload_digest),
            Some(expected_request_digest),
            Some(app_server_version),
            Some(protocol_id),
            Some(source_admission_digest),
            Some(codex_home_digest),
            Some(original_connection_id),
            Some(session_id),
            Some(deadline_ms),
            Some(_authority_witness),
        ) = (
            dispatch.codex_payload_digest.as_deref(),
            dispatch.codex_request_digest.as_deref(),
            dispatch.app_server_version.as_deref(),
            dispatch.protocol_id.as_deref(),
            dispatch.codex_source_admission_digest.as_deref(),
            dispatch.codex_home_digest.as_deref(),
            dispatch.codex_connection_id,
            dispatch.codex_session_id.as_deref(),
            dispatch.codex_deadline_ms,
            dispatch.codex_authority_witness_sha256.as_deref(),
        )
        else {
            // Historical dispatches predate exact runtime.codex recovery binding.
            return Ok(None);
        };
        if protocol_id != APP_SERVER_V2_PROTOCOL_ID {
            return Err("durable runtime.codex protocol is not App Server v2".into());
        }

        let owner = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )?;
        let health = owner.health().await?;
        if !health.ready || health.fenced {
            return Ok(None);
        }
        let ingress = owner.session_ingress().await?;
        let socket_path = AbsolutePathBuf::from_absolute_path(ingress.socket_path)?;
        let client = match timeout(
            RPC_TIMEOUT,
            RemoteAppServerClient::connect_with_bounded_events(
                RemoteAppServerConnectArgs {
                    endpoint: RemoteAppServerEndpoint::UnixSocket { socket_path },
                    client_name: "hepta-infer-worker-reconciler".to_string(),
                    client_version: env!("CARGO_PKG_VERSION").to_string(),
                    experimental_api: true,
                    mcp_server_openai_form_elicitation: false,
                    opt_out_notification_methods: Vec::new(),
                    channel_capacity: 32,
                },
                /*event_channel_capacity*/ 64,
            ),
        )
        .await
        {
            Ok(Ok(client)) => client,
            _ => return Ok(None),
        };
        let observed_home = match client.codex_home() {
            Some(home) => home.to_string(),
            None => {
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Ok(None);
            }
        };
        let expected_home_digest: Digest32 = codex_home_digest.parse()?;
        if Digest32::of_bytes(observed_home.as_bytes()) != expected_home_digest
            || Some(observed_home.as_str()) != health.home_root.to_str()
            || client.server_version() != Some(app_server_version)
        {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err(
                "reconciliation App Server identity does not match durable dispatch".into(),
            );
        }

        let expected_input = vec![UserInput::Text {
            text: expected_prompt.to_string(),
            text_elements: Vec::new(),
        }];
        let payload_digest: Digest32 = payload_digest.parse()?;
        let source_admission_digest: Digest32 = source_admission_digest.parse()?;
        if source_admission_digest.to_string() != record.request.payload_digest {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("durable runtime.codex source admission binding drifted".into());
        }
        let intent = CodexOperationIntent {
            operation_id: StableId::new(format!(
                "native:{}",
                Digest32::of_bytes(record.request.request_id.as_bytes())
            ))?,
            thread_id: StableId::new(dispatch.thread_id.clone())?,
            method_id: StableId::new(TURN_START_METHOD_ID)?,
            payload_digest,
            lease_payload_digest: payload_digest,
            deadline_ms,
            app_server_binding: Some(AppServerRequestBinding {
                source_admission_digest,
                agent_generation: Generation::new(record.request.worker_generation)?,
                session_id: StableId::new(session_id.to_string())?,
                client_user_message_id: StableId::new(record.request.request_id.clone())?,
                user_input_digest: Digest32::of_bytes(&serde_json::to_vec(&expected_input)?),
                protocol_id: StableId::new(protocol_id.to_string())?,
                app_server_version: app_server_version.to_string(),
                codex_home_digest: expected_home_digest,
                connection_id: original_connection_id,
            }),
        };
        if codex_request_digest(&intent).to_string() != expected_request_digest {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("durable runtime.codex request digest mismatch during recovery".into());
        }

        let observed = match timeout(
            RPC_TIMEOUT,
            client.request_typed_observed_response::<ThreadReadResponse>(
                ClientRequest::ThreadRead {
                    request_id: RequestId::Integer(20),
                    params: ThreadReadParams {
                        thread_id: dispatch.thread_id.clone(),
                        include_turns: true,
                    },
                },
            ),
        )
        .await
        {
            Ok(Ok(observed)) => observed,
            _ => {
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Ok(None);
            }
        };
        if observed.response().thread.model_provider != dispatch.model_provider {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("reconciled model provider does not match durable dispatch".into());
        }
        let receipt = adapt_observed_thread_read_reconciliation(
            &intent,
            &record.request.request_id,
            &expected_input,
            &observed,
        )?;
        let Some(receipt) = receipt else {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Ok(None);
        };
        let turn_id = receipt
            .turn_id
            .as_ref()
            .ok_or("reconciled terminal receipt omitted turn id")?
            .as_str();
        let turn = match validation::reconciled_turn(
            record,
            &observed.response().thread.turns,
            turn_id,
        ) {
            Ok(turn) => turn,
            Err(error) => {
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err(error);
            }
        };

        let mut output_text = String::new();
        for item in &turn.items {
            if let ThreadItem::AgentMessage { text, .. } = item {
                if text.len() > MAX_OUTPUT_BYTES.saturating_sub(output_text.len()) {
                    let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                    return Err("reconciled output byte limit exceeded".into());
                }
                output_text.push_str(text);
            }
        }
        let (status, boundary_status) = match receipt.status {
            AdapterStatus::Succeeded => {
                (NativeRunStatus::Completed, NativeBoundaryStatus::Succeeded)
            }
            AdapterStatus::Failed => (NativeRunStatus::Failed, NativeBoundaryStatus::Failed),
            AdapterStatus::Interrupted => (
                NativeRunStatus::Interrupted,
                NativeBoundaryStatus::Interrupted,
            ),
            _ => {
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err("thread/read reconciliation produced nonterminal status".into());
            }
        };
        let mut output = NativeRunOutput {
            thread_id: dispatch.thread_id.clone(),
            turn_id: turn.id.clone(),
            model: record.request.model.clone(),
            model_provider: dispatch.model_provider.clone(),
            status,
            boundary_status,
            output: output_text,
            observed_output_tokens: None,
            terminal_observed: true,
            owner_authority: NativeOwnerAuthority::Unverified,
            stop_reason: turn
                .error
                .as_ref()
                .map(|error| error.message.chars().take(1024).collect()),
            codex_terminal_correlation_digest: Some(
                receipt
                    .correlation_digest
                    .ok_or("reconciled terminal receipt omitted correlation digest")?
                    .to_string(),
            ),
        };
        if let Err(error) = reconciliation_history::retain_local_history(record, &mut output) {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err(error);
        }
        let _ =
            verify_owner_health(&mut output, owner.health(), Instant::now() + RPC_TIMEOUT).await;
        downgrade_for_owner_loss(&mut output);
        let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
        Ok(Some(output))
    }

    /// Execute once. Transport loss after turn/start remains indeterminate and
    /// must never be automatically replayed as a fresh request.
    async fn run_once(
        &self,
        control: &mut NativeRunControl<'_>,
        request: NativeRunRequest<'_>,
        cancellation: &CancellationToken,
        pending_capture: &mut Option<PendingNativeTurn>,
    ) -> Result<NativeRunOutput> {
        let NativeRunRequest {
            request_id,
            prompt,
            context_query,
            intelligence,
        } = request;
        if prompt.is_empty() || prompt.len() > MAX_PROMPT_BYTES {
            return Err("prompt must contain 1..32768 bytes".into());
        }
        if cancellation.is_cancelled() {
            return Err("cancelled before admission".into());
        }
        let owner = AgentdClient::new(
            self.config.agentd_socket.clone(),
            self.config.agent_id.clone(),
            self.config.generation,
        )?;
        let health = owner.health().await?;
        if !health.ready || health.fenced {
            return Err("Agent is not ready".into());
        }
        if context_query.is_some() {
            let capabilities = owner.capabilities().await?;
            let supports_revalidation = capabilities.capabilities.iter().any(|capability| {
                capability.id == COGNITIVE_CONTEXT_REVALIDATION_CAPABILITY && capability.major == 1
            });
            if !supports_revalidation {
                return Err(
                    "owning Agent does not support final-use cognitive revalidation".into(),
                );
            }
        }
        let intelligence_handoff = match intelligence {
            Some(binding) => Some(require_intelligence_handoff(&owner, binding).await?),
            None => None,
        };
        let mut intelligence_revision = intelligence_handoff.map(|handoff| handoff.revision);
        let ingress = owner.session_ingress().await?;
        let ingress_socket_path = ingress.socket_path;
        let socket_path = AbsolutePathBuf::from_absolute_path(ingress_socket_path.clone())?;
        #[cfg(test)]
        let test_connect_started = std::time::Instant::now();
        #[cfg(test)]
        eprintln!("INFER_TEST_RPC stage=connect event=start");
        let connection_result = timeout(
            RPC_TIMEOUT,
            RemoteAppServerClient::connect_with_bounded_events(
                RemoteAppServerConnectArgs {
                    endpoint: RemoteAppServerEndpoint::UnixSocket { socket_path },
                    client_name: "hepta-infer-worker".to_string(),
                    client_version: env!("CARGO_PKG_VERSION").to_string(),
                    experimental_api: true,
                    mcp_server_openai_form_elicitation: false,
                    opt_out_notification_methods: Vec::new(),
                    channel_capacity: 32,
                },
                /*event_channel_capacity*/ 256,
            ),
        )
        .await;
        #[cfg(test)]
        eprintln!(
            "INFER_TEST_RPC stage=connect event=finish elapsed_ms={} outcome={}",
            test_connect_started.elapsed().as_millis(),
            match &connection_result {
                Err(_) => "outer_timeout",
                Ok(Err(_)) => "inner_error",
                Ok(Ok(_)) => "ok",
            }
        );
        let mut client = connection_result
            .map_err(|error| format!("App Server connect/initialize RPC timed out: {error}"))??;
        let codex_home = client
            .codex_home()
            .ok_or("App Server initialize response omitted codex home")?
            .to_string();
        if Some(codex_home.as_str()) != health.home_root.to_str() {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("App Server home does not match the owning Agent".into());
        }
        let codex_home_digest = Digest32::of_bytes(codex_home.as_bytes());
        let connection_id = client.connection_id();
        let app_server_version = client
            .server_version()
            .ok_or("App Server initialize response omitted server version")?
            .to_string();
        #[cfg(test)]
        let test_thread_start_started = std::time::Instant::now();
        #[cfg(test)]
        eprintln!("INFER_TEST_RPC stage=thread_start event=start");
        let thread_start_result = timeout(
            RPC_TIMEOUT,
            client.request_typed(ClientRequest::ThreadStart {
                request_id: RequestId::Integer(1),
                params: ThreadStartParams {
                    model: Some(self.config.model.clone()),
                    cwd: health.workspace.to_str().map(str::to_string),
                    approval_policy: Some(AskForApproval::Never),
                    sandbox: Some(SandboxMode::ReadOnly),
                    ephemeral: Some(!self.persistent_thread_history),
                    config: self.persistent_thread_history.then(|| {
                        PERSISTENT_HISTORY_POLICY
                            .into_iter()
                            .map(|(key, value)| (key.to_string(), serde_json::Value::Bool(value)))
                            .collect()
                    }),
                    environments: Some(Vec::new()),
                    ..Default::default()
                },
            }),
        )
        .await;
        #[cfg(test)]
        eprintln!(
            "INFER_TEST_RPC stage=thread_start event=finish elapsed_ms={} outcome={}",
            test_thread_start_started.elapsed().as_millis(),
            match &thread_start_result {
                Err(_) => "outer_timeout",
                Ok(Err(_)) => "inner_error",
                Ok(Ok(_)) => "ok",
            }
        );
        let started: ThreadStartResponse = thread_start_result
            .map_err(|error| format!("App Server thread/start RPC timed out: {error}"))??;
        if started.thread.ephemeral == self.persistent_thread_history {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("provider substituted the requested thread history mode".into());
        }
        if started.model != self.config.model {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("provider substituted the requested model".into());
        }
        // Recheck the actual generation after connecting and creating the
        // thread. Only now acquire the retrieval result that will be
        // attached to turn/start. Agentd performs exact owner-cut, candidate
        // and retrieval-context revalidation before returning this value, so
        // preparatory provider I/O cannot leave an older context parked across
        // the final model-request attachment boundary.
        owner.session_ingress().await?;
        // Only this actual branch can mark a capture as plain client input.
        // Some(query), including an empty retrieval result, remains excluded.
        let plain_without_cognitive_context = intelligence.is_none() && context_query.is_none();
        let context = match context_query {
            Some(query) => Some(owner.cognitive_context(query, /*limit*/ 4).await?),
            None => None,
        };
        let owner_context_digest = context
            .as_ref()
            .map(|snapshot| -> Result<_> { Ok(control::digest(&serde_json::to_vec(snapshot)?)) })
            .transpose()?;
        let additional_context = context
            .as_ref()
            .map(|snapshot| -> Result<_> {
                let value = serde_json::to_string(&snapshot)?;
                if value.len() > MAX_COGNITIVE_CONTEXT_BYTES {
                    return Err("verified context exceeds the model attachment byte limit".into());
                }
                Ok(HashMap::from([(
                    "hepta-cognitive-owner".to_string(),
                    AdditionalContextEntry {
                        value,
                        kind: AdditionalContextKind::Untrusted,
                    },
                )]))
            })
            .transpose()?;
        if cancellation.is_cancelled() {
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err("cancelled before model dispatch".into());
        }
        if let Some(binding) = intelligence {
            let current_handoff = require_intelligence_handoff(&owner, binding).await?;
            if Some(current_handoff) != intelligence_handoff {
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err("intelligence handoff fence changed before dispatch".into());
            }
        }
        let turn_params = TurnStartParams {
            thread_id: started.thread.id.clone(),
            client_user_message_id: Some(request_id.to_string()),
            input: vec![UserInput::Text {
                text: prompt,
                text_elements: Vec::new(),
            }],
            additional_context,
            output_schema: self
                .observation_owner
                .as_ref()
                .and_then(|owner| owner.teacher_profile())
                .map(|profile| profile.output_schema().clone()),
            environments: Some(Vec::new()),
            ..Default::default()
        };
        let turn_payload = serde_json::to_vec(&turn_params)?;
        let payload_digest = Digest32::of_bytes(&turn_payload);
        let user_input_digest = Digest32::of_bytes(&serde_json::to_vec(&turn_params.input)?);
        let monotonic_deadline = Instant::now()
            .checked_add(self.config.timeout)
            .ok_or("native execution deadline overflow")?;
        let adapted_at_ms = unix_time_ms()?;
        let execution_timeout_ms = u64::try_from(self.config.timeout.as_millis())
            .map_err(|_| "native execution timeout does not fit u64 milliseconds")?;
        let source_admission_digest: Digest32 = control
            .native_record(request_id)
            .await?
            .ok_or("missing durable native admission")?
            .request
            .payload_digest
            .parse()?;
        let adapter_intent = CodexOperationIntent {
            operation_id: StableId::new(format!(
                "native:{}",
                Digest32::of_bytes(request_id.as_bytes())
            ))?,
            thread_id: StableId::new(started.thread.id.clone())?,
            method_id: StableId::new(TURN_START_METHOD_ID)?,
            payload_digest,
            lease_payload_digest: payload_digest,
            deadline_ms: control.execution_deadline_ms(
                adapted_at_ms
                    .checked_add(execution_timeout_ms)
                    .ok_or("native execution deadline overflow")?,
            ),
            app_server_binding: Some(AppServerRequestBinding {
                source_admission_digest,
                agent_generation: Generation::new(self.config.generation)?,
                session_id: StableId::new(started.thread.session_id.clone())?,
                client_user_message_id: StableId::new(request_id.to_string())?,
                user_input_digest,
                protocol_id: StableId::new(APP_SERVER_V2_PROTOCOL_ID)?,
                app_server_version: app_server_version.clone(),
                codex_home_digest,
                connection_id,
            }),
        };
        let request_receipt = adapt_product_wire_v3(
            adapted_at_ms,
            &adapter_intent,
            Generation::new(self.config.generation)?,
        )?;
        let authority_binding = final_use_binding(
            &self.config.agent_id,
            &adapter_intent,
            &started.model,
            &started.model_provider,
        )?;
        let authorizer = self
            .turn_start_authorizer
            .as_ref()
            .ok_or("runtime.codex turn/start final-use authorizer is required")?;
        let claim_budget = remaining_before(adapter_intent.deadline_ms, monotonic_deadline)?;
        let verified_use = timeout(claim_budget, authorizer.claim(authority_binding.clone()))
            .await
            .map_err(|_| "final-use authority request exceeded runtime.codex deadline")??;
        let authority_epoch = verified_use.claimed_authority_epoch();
        let revocation_revision = verified_use.claimed_revocation_revision();
        let revocation_head_digest =
            Digest32::from_array(verified_use.claimed_revocation_head_sha256()).to_string();
        let authority_witness = Digest32::from_array(verified_use.witness_sha256()).to_string();

        let expected_dispatch = NativeDispatch {
            thread_id: started.thread.id.clone(),
            model_provider: started.model_provider.clone(),
            context_digest: control::digest(&serde_json::to_vec(&turn_params.additional_context)?),
            owner_context_digest,
            codex_payload_digest: Some(payload_digest.to_string()),
            codex_request_digest: Some(request_receipt.request_digest.to_string()),
            app_server_version: Some(app_server_version.clone()),
            protocol_id: Some(APP_SERVER_V2_PROTOCOL_ID.to_string()),
            codex_source_admission_digest: Some(source_admission_digest.to_string()),
            codex_home_digest: Some(codex_home_digest.to_string()),
            codex_connection_id: Some(connection_id),
            codex_session_id: Some(started.thread.session_id.clone()),
            codex_deadline_ms: Some(adapter_intent.deadline_ms),
            codex_authority_epoch: Some(authority_epoch),
            codex_revocation_revision: Some(revocation_revision),
            codex_revocation_head_sha256: Some(revocation_head_digest),
            codex_authority_witness_sha256: Some(authority_witness),
        };
        let (_, pre_effect_abort) = control
            .dispatch_native_with_pre_effect_abort(request_id, expected_dispatch.clone())
            .await?;
        control
            .verify_dispatch(request_id, &expected_dispatch)
            .await?;
        if let NativeRunControl::Direct(direct) = control {
            self.capture_material_before_send(direct, request_id, &turn_payload)?;
        }
        if let Some(capture) = &self.observation_owner {
            capture.capture_lexical_input_before_send(
                &self.config,
                &turn_params,
                &turn_payload,
                &adapter_intent,
                plain_without_cognitive_context,
            )?;
            capture
                .capture_cell_input_before_send(&adapter_intent, plain_without_cognitive_context);
        }

        if let Some(binding) = intelligence {
            let dispatched = match owner
                .run_mark_dispatched(binding.run_id.clone(), binding.expected_revision)
                .await
            {
                Ok(receipt) => receipt,
                Err(error) => {
                    let reason: String = format!(
                        "Agentd dispatch acknowledgement unknown before physical send: {error}"
                    )
                    .chars()
                    .take(1024)
                    .collect();
                    control
                        .abort_native_before_effect(pre_effect_abort, reason.clone())
                        .await?;
                    let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                    return Err(reason.into());
                }
            };
            // Idempotent acknowledgement is reconciliation, not a second
            // physical-send permit. A competing worker must not redispatch.
            if dispatched.phase != AgentRunPhase::Dispatched
                || dispatched.idempotent
                || Some(dispatched.generation)
                    != intelligence_handoff.map(|handoff| handoff.generation)
                || dispatched.terminal_observed
                || dispatched.context_digest.as_deref() != Some(binding.context_digest.as_str())
                || dispatched.compilation_receipt_digest.as_deref()
                    != Some(binding.envelope_digest.as_str())
            {
                let reason =
                    "Agentd did not newly commit this exact intelligence dispatch".to_string();
                control
                    .abort_native_before_effect(pre_effect_abort, reason.clone())
                    .await?;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err(reason.into());
            }
            intelligence_revision = Some(dispatched.revision);
        }

        let post_health = match owner.health().await {
            Ok(health) => health,
            Err(error) => {
                let reason = format!("owner health failed before final-use entry: {error}");
                control
                    .abort_native_before_effect(pre_effect_abort, reason.clone())
                    .await?;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err(reason.into());
            }
        };
        let current_ingress = match owner.session_ingress().await {
            Ok(ingress) => ingress,
            Err(error) => {
                let reason = format!("owner ingress failed before final-use entry: {error}");
                control
                    .abort_native_before_effect(pre_effect_abort, reason.clone())
                    .await?;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err(reason.into());
            }
        };
        if let Err(error) = validate_post_authority_fence(
            &post_health,
            &ingress_socket_path,
            &current_ingress.socket_path,
            cancellation.is_cancelled(),
            unix_time_ms()?,
            adapter_intent.deadline_ms,
        ) {
            let reason: String = error.to_string().chars().take(1024).collect();
            control
                .abort_native_before_effect(pre_effect_abort, reason.clone())
                .await?;
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err(reason.into());
        }
        #[cfg(test)]
        if context.is_some()
            || self
                .observation_owner
                .as_ref()
                .is_some_and(|capture| capture.has_finite_cell_inputs_for_test())
        {
            pause_before_final_revalidation_for_test(request_id).await;
        }
        if let Some(snapshot) = context.as_ref() {
            let revalidated = match owner.revalidate_cognitive_context(snapshot).await {
                Ok(revalidated) => revalidated,
                Err(error) => {
                    let reason: String =
                        format!("cognitive final-use revalidation failed: {error}")
                            .chars()
                            .take(1024)
                            .collect();
                    let stopped = control
                        .abort_native_before_effect(pre_effect_abort, reason)
                        .await;
                    let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                    stopped?;
                    return Err(error.into());
                }
            };
            if revalidated.snapshot_digest != snapshot.snapshot_digest
                || revalidated.read_digest != snapshot.read_digest
                || usize::from(revalidated.verified_item_count) != snapshot.items.len()
            {
                let stopped = control
                    .abort_native_before_effect(
                        pre_effect_abort,
                        "cognitive final-use revalidation returned a mismatched receipt"
                            .to_string(),
                    )
                    .await;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                stopped?;
                return Err(
                    "cognitive final-use revalidation returned a mismatched receipt".into(),
                );
            }
        }
        if cancellation.is_cancelled() {
            let stopped = control
                .abort_native_before_effect(
                    pre_effect_abort,
                    "cancelled before model dispatch".to_string(),
                )
                .await;
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            stopped?;
            return Err("cancelled before model dispatch".into());
        }

        let send_budget = match remaining_before(adapter_intent.deadline_ms, monotonic_deadline) {
            Ok(budget) => budget.min(RPC_TIMEOUT),
            Err(error) => {
                let stopped = control
                    .abort_native_before_effect(pre_effect_abort, error.to_string())
                    .await;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                stopped?;
                return Err(error);
            }
        };
        // The signed resource lease remains live at the actual final-use entry.
        // No new await occurs between this check and the authority token entry.
        if let Err(error) = control.assert_execution_live() {
            let stopped = control
                .abort_native_before_effect(
                    pre_effect_abort,
                    error.to_string().chars().take(1024).collect(),
                )
                .await;
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            stopped?;
            return Err(error);
        }
        let entered_use = match verified_use.enter(&authority_binding) {
            Ok(entered) if entered.matches(&authority_binding) => entered,
            Ok(_) => {
                let reason = "kernel.authority final-use binding mismatch at entry".to_string();
                control
                    .abort_native_before_effect(pre_effect_abort, reason.clone())
                    .await?;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err(reason.into());
            }
            Err(error) => {
                let reason = format!("kernel.authority final-use entry denied: {error}");
                control
                    .abort_native_before_effect(pre_effect_abort, reason.clone())
                    .await?;
                let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                return Err(reason.into());
            }
        };
        // From here on, a missing acknowledgement is reconcile-only. Recovery
        // cannot recreate the local pre-effect proof that is deliberately lost.
        drop(pre_effect_abort);
        let response = timeout(
            send_budget,
            send_authorized_turn_start(&mut client, entered_use, turn_params),
        )
        .await;
        let turn = match response {
            Ok(Ok(response)) => response.turn,
            Ok(Err(RemoteObservedTypedRequestError::Server { observed })) => {
                let receipt = adapt_observed_server_rejection(&adapter_intent, &observed)?;
                let reason: String = observed.error().message.chars().take(1024).collect();
                match receipt.status {
                    AdapterStatus::Overloaded | AdapterStatus::Rejected => {
                        let overloaded = receipt.status == AdapterStatus::Overloaded;
                        let status = if overloaded {
                            NativeDispatchRejectionStatus::Overloaded
                        } else {
                            NativeDispatchRejectionStatus::Rejected
                        };
                        let retry_safe_before_admission = overloaded;
                        let response_digest = receipt
                            .response_digest
                            .ok_or("server rejection receipt omitted response digest")?;
                        control
                            .reject_native_before_start(
                                request_id,
                                NativeDispatchRejection {
                                    status,
                                    reason: reason.clone(),
                                    response_digest: response_digest.to_string(),
                                    retry_safe_before_admission,
                                },
                            )
                            .await?;
                        let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                        return Err(format!("turn/start rejected by App Server: {reason}").into());
                    }
                    AdapterStatus::Indeterminate => {
                        if let Some(turn) =
                            reconcile_turn_start(&mut client, &started.thread.id).await?
                        {
                            turn
                        } else {
                            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                            return Ok(reconcile_intelligence_start_unknown(&owner, intelligence, intelligence_revision, indeterminate_start_output(
                                started,
                                format!(
                                    "turn/start returned an accepted-or-unknown JSON-RPC error ({reason}); reconciliation found no exact turn; do not replay"
                                ),
                            )).await);
                        }
                    }
                    _ => return Err("unexpected adapter server-error status".into()),
                }
            }
            Ok(Err(error)) => {
                if let Some(turn) = reconcile_turn_start(&mut client, &started.thread.id).await? {
                    turn
                } else {
                    let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                    return Ok(reconcile_intelligence_start_unknown(&owner, intelligence, intelligence_revision, indeterminate_start_output(
                        started,
                        format!(
                            "turn/start transport outcome unknown ({error}); reconciliation found no exact turn; do not replay"
                        ),
                    )).await);
                }
            }
            Err(_) => {
                if let Some(turn) = reconcile_turn_start(&mut client, &started.thread.id).await? {
                    turn
                } else {
                    let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
                    return Ok(reconcile_intelligence_start_unknown(&owner, intelligence, intelligence_revision, indeterminate_start_output(
                        started,
                        "turn/start timed out; reconciliation found no exact turn; do not replay"
                            .to_string(),
                    )).await);
                }
            }
        };
        let binding = CodexTurnBinding {
            intent: adapter_intent,
            turn_id: StableId::new(turn.id.clone())?,
        };
        let mut output = NativeRunOutput {
            thread_id: started.thread.id,
            turn_id: turn.id,
            model: started.model,
            model_provider: started.model_provider,
            status: NativeRunStatus::Indeterminate,
            boundary_status: NativeBoundaryStatus::Indeterminate,
            output: String::new(),
            observed_output_tokens: None,
            terminal_observed: false,
            owner_authority: NativeOwnerAuthority::Unverified,
            stop_reason: None,
            codex_terminal_correlation_digest: None,
        };
        if let Err(error) = control
            .native_started(request_id, output.turn_id.clone())
            .await
        {
            if let (Some(binding), Some(revision)) = (intelligence, intelligence_revision) {
                let _ = owner
                    .run_cancel(
                        binding.run_id.clone(),
                        revision,
                        "native start journal update failed".to_string(),
                    )
                    .await;
            }
            interrupt(&mut client, &output).await;
            let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
            return Err(error);
        }
        let wall_now_ms = unix_time_ms()?;
        let now = Instant::now();
        let deadline = now
            + remaining_budget(
                wall_now_ms,
                binding.intent.deadline_ms,
                monotonic_deadline.saturating_duration_since(now),
            );
        let mut agent_output = AgentOutput::default();
        let result = self
            .observe(
                &mut client,
                (&mut output, &mut agent_output),
                deadline,
                cancellation,
                Some(&owner),
                &binding,
            )
            .await;
        if let Err(reason) = &result {
            output.boundary_status = classify_observation_failure(reason);
            output.stop_reason = Some(reason.clone());
            if let (Some(binding), Some(revision)) = (intelligence, intelligence_revision)
                && let Ok(cancelled) = owner
                    .run_cancel(
                        binding.run_id.clone(),
                        revision,
                        reason.chars().take(512).collect(),
                    )
                    .await
            {
                intelligence_revision = Some(cancelled.receipt.revision);
            }
            // Persist cancellation intent, but still interrupt if that write
            // fails. A failed journal write fences later admission/settlement.
            // Commit observed authority loss before waiting for interruption:
            // a process crash must not erase it from a later settlement.
            let loss_recorded =
                if matches!(output.owner_authority, NativeOwnerAuthority::Lost { .. }) {
                    control
                        .settle_owner_loss(request_id, output.clone())
                        .await
                        .map(|_| ())
                } else {
                    Ok(())
                };
            let cancel_recorded = control.cancel_native(request_id).await;
            interrupt(&mut client, &output).await;
            let grace = CancellationToken::new();
            let _ = self
                .observe(
                    &mut client,
                    (&mut output, &mut agent_output),
                    Instant::now() + INTERRUPT_GRACE,
                    &grace,
                    /*owner*/ None,
                    &binding,
                )
                .await;
            loss_recorded?;
            cancel_recorded?;
            if !output.terminal_observed
                && let (Some(binding), Some(revision)) = (intelligence, intelligence_revision)
                && let Err(error) = owner
                    .run_observe_terminal(
                        binding.run_id.clone(),
                        revision,
                        AgentRunPhase::Indeterminate,
                        /*terminal_observed*/ false,
                    )
                    .await
            {
                let note = format!("Agentd indeterminate reconciliation required: {error}");
                output.stop_reason = Some(append_stop_reason(output.stop_reason.take(), note));
            }
        }
        if output.terminal_observed {
            let _ = timeout(
                RPC_TIMEOUT,
                client.request(ClientRequest::ThreadUnsubscribe {
                    request_id: RequestId::Integer(4),
                    params: ThreadUnsubscribeParams {
                        thread_id: output.thread_id.clone(),
                    },
                }),
            )
            .await;
        }
        let _ = timeout(RPC_TIMEOUT, client.shutdown()).await;
        if output.terminal_observed {
            // Even if select! saw Completed before a ready health tick, verify
            // this exact owner again unless already lost. Grace observes facts and
            // cannot restore authority lost earlier in the run.
            let _ = verify_owner_health(&mut output, owner.health(), Instant::now() + RPC_TIMEOUT)
                .await;
            downgrade_for_owner_loss(&mut output);
            if let (Some(binding), Some(revision)) = (intelligence, intelligence_revision)
                && let Err(error) =
                    commit_intelligence_terminal(&owner, binding, revision, &output).await
            {
                let note = format!("Agentd terminal reconciliation required: {error}");
                output.stop_reason = Some(append_stop_reason(output.stop_reason.take(), note));
            }
        }
        // Only a fresh terminal from this physical call can be published.
        // run_bound publishes it after the original durable settlement succeeds.
        if output.succeeded()
            && let Ok(Some((event, teacher_answer, passive_answer))) = result
        {
            *pending_capture = Some(PendingNativeTurn {
                payload: turn_payload,
                binding,
                event,
                teacher_answer,
                passive_answer,
                plain_without_cognitive_context,
            });
        }
        Ok(output)
    }

    async fn observe(
        &self,
        client: &mut RemoteAppServerClient,
        observation: (&mut NativeRunOutput, &mut AgentOutput),
        deadline: Instant,
        cancellation: &CancellationToken,
        owner: Option<&AgentdClient>,
        binding: &CodexTurnBinding,
    ) -> std::result::Result<Option<ObservedTerminal>, String> {
        let (output, agent_output) = observation;
        let mut teacher = self
            .observation_owner
            .as_ref()
            .and_then(|owner| owner.teacher_profile())
            .map(TeacherAnswerCapture::new);
        let mut passive = self
            .observation_owner
            .as_ref()
            .filter(|owner| owner.passive_visible_enabled())
            .map(|_| PassiveAnswerCapture::new());
        let mut health_tick = tokio::time::interval(Duration::from_millis(500));
        loop {
            let event = tokio::select! {
                _ = cancellation.cancelled() => return Err(LOCAL_CANCELLED.to_string()),
                _ = health_tick.tick(), if owner.is_some() => {
                    if let Some(owner) = owner {
                        verify_owner_health(output, owner.health(), deadline).await?;
                    }
                    continue;
                },
                event = timeout_at(deadline, client.next_observed_event()) => event
                    .map_err(|_| LOCAL_DEADLINE_ELAPSED.to_string())?
                    .ok_or_else(|| "provider event stream ended".to_string())?,
            };
            match event.event() {
                AppServerEvent::ServerNotification(_) => {
                    if let Some(teacher) = &mut teacher {
                        teacher.observe(&event, binding);
                    }
                    if let Some(passive) = &mut passive {
                        passive.observe(&event, binding);
                    }
                    if observe_event(output, agent_output, &event, binding)? {
                        return Ok(self.observation_owner.as_ref().map(|_| {
                            (
                                event,
                                teacher.and_then(TeacherAnswerCapture::finish),
                                passive.and_then(PassiveAnswerCapture::finish),
                            )
                        }));
                    }
                }
                AppServerEvent::ServerRequest(request) => {
                    // Inference does not grant tool/approval authority.
                    timeout_at(
                        deadline,
                        client.reject_server_request(
                            request.id().clone(),
                            JSONRPCErrorError {
                                code: -32000,
                                message: "native inference worker does not grant approvals"
                                    .to_string(),
                                data: None,
                            },
                        ),
                    )
                    .await
                    .map_err(|_| "approval rejection timed out".to_string())?
                    .map_err(|error| error.to_string())?;
                }
                AppServerEvent::Lagged { .. } => return Err("provider events lost".to_string()),
                AppServerEvent::Disconnected { message } => return Err(message.clone()),
            }
        }
    }
}

fn final_use_binding(
    agent_id: &AgentId,
    intent: &CodexOperationIntent,
    model: &str,
    model_provider: &str,
) -> Result<FinalUseBinding> {
    let binding = intent
        .app_server_binding
        .as_ref()
        .ok_or("runtime.codex product binding is required for final-use authority")?;
    let scope = serde_json::to_vec(&(
        "hepta.runtime.codex.turn-start.scope.v2",
        agent_id.to_string(),
        binding.session_id.as_str(),
        intent.thread_id.as_str(),
        model,
        model_provider,
        binding.agent_generation.get(),
        binding.protocol_id.as_str(),
        binding.app_server_version.as_str(),
        binding.codex_home_digest.to_string(),
        binding.connection_id,
    ))?;
    Ok(FinalUseBinding {
        subject_id: agent_id.to_string(),
        destination_id: format!("codex-app-server:{}", binding.connection_id),
        request_sha256: codex_request_digest(intent).into_array(),
        scope_sha256: Digest32::of_bytes(&scope).into_array(),
        payload_sha256: intent.payload_digest.into_array(),
    })
}

fn remaining_before(wall_deadline_ms: u64, monotonic_deadline: Instant) -> Result<Duration> {
    let wall_now_ms = unix_time_ms()?;
    let remaining = remaining_budget(
        wall_now_ms,
        wall_deadline_ms,
        monotonic_deadline.saturating_duration_since(Instant::now()),
    );
    if remaining.is_zero() {
        return Err("runtime.codex request deadline elapsed before effect entry".into());
    }
    Ok(remaining)
}

fn remaining_budget(
    wall_now_ms: u64,
    wall_deadline_ms: u64,
    monotonic_remaining: Duration,
) -> Duration {
    // A wall-clock correction must not extend the local signed request budget.
    Duration::from_millis(wall_deadline_ms.saturating_sub(wall_now_ms)).min(monotonic_remaining)
}

fn classify_observation_failure(reason: &str) -> NativeBoundaryStatus {
    match reason {
        LOCAL_CANCELLED => NativeBoundaryStatus::Cancelled,
        LOCAL_DEADLINE_ELAPSED => NativeBoundaryStatus::TimedOut,
        _ => NativeBoundaryStatus::Quarantined,
    }
}

fn validate_post_authority_fence(
    health: &HealthSnapshot,
    expected_ingress: &std::path::Path,
    current_ingress: &std::path::Path,
    cancelled: bool,
    now_ms: u64,
    deadline_ms: u64,
) -> Result<()> {
    if !health.ready || health.fenced {
        return Err("Agent owner is not ready at final-use entry".into());
    }
    if expected_ingress != current_ingress {
        return Err("Agent App Server ingress changed before final-use entry".into());
    }
    if cancelled {
        return Err("cancelled before final-use entry".into());
    }
    if now_ms >= deadline_ms {
        return Err("runtime.codex deadline elapsed before final-use entry".into());
    }
    Ok(())
}

async fn send_authorized_turn_start(
    client: &mut RemoteAppServerClient,
    _entered: EnteredUseToken,
    params: TurnStartParams,
) -> std::result::Result<TurnStartResponse, RemoteObservedTypedRequestError> {
    client
        .request_typed_observed(ClientRequest::TurnStart {
            request_id: RequestId::Integer(2),
            params,
        })
        .await
}

fn verify_persisted_dispatch_binding(
    control: &DurableInferenceControl,
    request_id: &str,
    expected: &NativeDispatch,
) -> Result<()> {
    let persisted = control
        .native_record(request_id)
        .and_then(|record| record.dispatch.as_ref())
        .ok_or("runtime.codex dispatch binding was not durably published")?;
    if persisted != expected {
        return Err("durable runtime.codex dispatch binding changed before physical send".into());
    }
    Ok(())
}

fn unix_time_ms() -> Result<u64> {
    let elapsed = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| "system clock is before the Unix epoch")?;
    u64::try_from(elapsed.as_millis()).map_err(|_| "system clock milliseconds overflow".into())
}

fn indeterminate_start_output(started: ThreadStartResponse, reason: String) -> NativeRunOutput {
    NativeRunOutput {
        thread_id: started.thread.id,
        turn_id: String::new(),
        model: started.model,
        model_provider: started.model_provider,
        status: NativeRunStatus::Indeterminate,
        boundary_status: NativeBoundaryStatus::Indeterminate,
        output: String::new(),
        observed_output_tokens: None,
        terminal_observed: false,
        owner_authority: NativeOwnerAuthority::Unverified,
        stop_reason: Some(reason.chars().take(1024).collect()),
        codex_terminal_correlation_digest: None,
    }
}

/// A lost turn/start response is not replayed. On the same exact App Server
/// connection, the worker may recover only from the authoritative
/// turn/started notification for this fresh per-request thread.
async fn reconcile_turn_start(
    client: &mut RemoteAppServerClient,
    thread_id: &str,
) -> Result<Option<codex_app_server_protocol::Turn>> {
    let deadline = Instant::now() + TURN_START_RECONCILE_GRACE;
    loop {
        let event = match timeout_at(deadline, client.next_observed_event()).await {
            Ok(Some(event)) => event,
            Ok(None) | Err(_) => return Ok(None),
        };
        match event.event() {
            AppServerEvent::ServerNotification(_) => {
                if let Some(turn) = exact_reconciled_turn(thread_id, &event)? {
                    return Ok(Some(turn));
                }
            }
            AppServerEvent::ServerRequest(request) => {
                timeout_at(
                    deadline,
                    client.reject_server_request(
                        request.id().clone(),
                        JSONRPCErrorError {
                            code: -32000,
                            message: "native inference worker does not grant approvals".to_string(),
                            data: None,
                        },
                    ),
                )
                .await
                .map_err(|_| "approval rejection timed out during turn/start reconciliation")??;
            }
            AppServerEvent::Lagged { .. } | AppServerEvent::Disconnected { .. } => {
                return Ok(None);
            }
        }
    }
}

fn exact_reconciled_turn(
    thread_id: &str,
    observed: &RemoteAppServerObservedEvent,
) -> std::result::Result<Option<codex_app_server_protocol::Turn>, String> {
    let AppServerEvent::ServerNotification(notification) = observed.event() else {
        return Ok(None);
    };
    match notification.as_ref() {
        ServerNotification::TurnStarted(started) if started.thread_id == thread_id => {
            if started.turn.status != TurnStatus::InProgress {
                return Err("turn/started carried a non-in-progress status".to_string());
            }
            Ok(Some(started.turn.clone()))
        }
        _ => Ok(None),
    }
}

async fn reconcile_intelligence_start_unknown(
    owner: &AgentdClient,
    binding: Option<&NativeIntelligenceRunBinding>,
    revision: Option<u64>,
    mut output: NativeRunOutput,
) -> NativeRunOutput {
    if let (Some(binding), Some(revision)) = (binding, revision)
        && let Err(error) = owner
            .run_observe_terminal(
                binding.run_id.clone(),
                revision,
                AgentRunPhase::Indeterminate,
                /*terminal_observed*/ false,
            )
            .await
    {
        let reason = output.stop_reason.take().unwrap_or_default();
        output.stop_reason = Some(append_stop_reason(
            Some(reason),
            format!("Agentd reconciliation remains required: {error}"),
        ));
    }
    output
}

// Control requests pin the process spawn generation. Run receipts instead
// carry the Fleet lifecycle generation admitted for this intelligence run.
#[derive(Clone, Copy, Eq, PartialEq)]
struct IntelligenceHandoffFence {
    revision: u64,
    generation: u64,
}

async fn require_intelligence_handoff(
    owner: &AgentdClient,
    binding: &NativeIntelligenceRunBinding,
) -> Result<IntelligenceHandoffFence> {
    if binding.run_id.is_empty()
        || binding.expected_revision == 0
        || binding.context_digest.is_empty()
        || binding.envelope_digest.is_empty()
    {
        return Err("invalid intelligence execution binding".into());
    }
    StableId::new(binding.run_id.clone())?;
    let context: Digest32 = binding.context_digest.parse()?;
    let envelope: Digest32 = binding.envelope_digest.parse()?;
    if context.is_zero() || envelope.is_zero() {
        return Err("zero intelligence binding".into());
    }
    let run = owner
        .run_status(binding.run_id.clone())
        .await?
        .ok_or("intelligence run is not admitted in Agentd")?;
    if run.phase != AgentRunPhase::ContextAttached
        || run.revision != binding.expected_revision
        || run.context_digest.as_deref() != Some(binding.context_digest.as_str())
        || run.compilation_receipt_digest.as_deref() != Some(binding.envelope_digest.as_str())
        || run.terminal_observed
    {
        return Err("Agentd intelligence handoff is stale or mixed".into());
    }
    Ok(IntelligenceHandoffFence {
        revision: run.revision,
        generation: run.generation,
    })
}

async fn commit_intelligence_terminal(
    owner: &AgentdClient,
    binding: &NativeIntelligenceRunBinding,
    expected_revision: u64,
    output: &NativeRunOutput,
) -> Result<()> {
    let phase = validation::intelligence_terminal_phase(output)?;
    let receipt = owner
        .run_observe_terminal(
            binding.run_id.clone(),
            expected_revision,
            phase,
            /*terminal_observed*/ true,
        )
        .await?;
    if receipt.phase != phase
        || !receipt.terminal_observed
        || receipt.context_digest.as_deref() != Some(binding.context_digest.as_str())
        || receipt.compilation_receipt_digest.as_deref() != Some(binding.envelope_digest.as_str())
    {
        return Err("Agentd terminal receipt lost the intelligence handoff binding".into());
    }
    Ok(())
}

fn retain_reconciled_native_facts(
    recovered: &mut NativeRunOutput,
    previous: Option<&NativeRunOutput>,
) {
    let Some(previous) = previous else {
        return;
    };
    // A thread read contains terminal truth but not turn-local token usage.
    recovered.observed_output_tokens = recovered
        .observed_output_tokens
        .max(previous.observed_output_tokens);
    if matches!(previous.owner_authority, NativeOwnerAuthority::Lost { .. }) {
        recovered
            .owner_authority
            .clone_from(&previous.owner_authority);
    }
    if matches!(
        previous.boundary_status,
        NativeBoundaryStatus::Cancelled
            | NativeBoundaryStatus::TimedOut
            | NativeBoundaryStatus::Quarantined
    ) {
        recovered.boundary_status = previous.boundary_status;
        if let Some(reason) = &previous.stop_reason
            && recovered.stop_reason.as_ref() != Some(reason)
        {
            recovered.stop_reason = Some(append_stop_reason(
                recovered.stop_reason.take(),
                reason.clone(),
            ));
        }
    }
}

async fn verify_owner_health(
    output: &mut NativeRunOutput,
    health: impl Future<Output = std::result::Result<HealthSnapshot, AgentdError>>,
    deadline: Instant,
) -> std::result::Result<(), String> {
    if let NativeOwnerAuthority::Lost { reason } = &output.owner_authority {
        return Err(reason.clone());
    }
    let checked = timeout_at(deadline.min(Instant::now() + RPC_TIMEOUT), health).await;
    let failure = match checked {
        Ok(Ok(health)) if health.ready && !health.fenced => {
            output.owner_authority = NativeOwnerAuthority::ObservedReady;
            return Ok(());
        }
        Ok(Ok(_)) => "owning Agent is no longer ready or is fenced".to_string(),
        Ok(Err(error)) => format!("owner health check failed: {error}"),
        Err(_) => "owner health check timed out".to_string(),
    };
    let reason: String = failure.chars().take(1024).collect();
    output.owner_authority = NativeOwnerAuthority::Lost {
        reason: reason.clone(),
    };
    downgrade_for_owner_loss(output);
    Err(reason)
}

fn downgrade_for_owner_loss(output: &mut NativeRunOutput) {
    if matches!(output.owner_authority, NativeOwnerAuthority::Lost { .. }) {
        output.boundary_status = NativeBoundaryStatus::Quarantined;
    }
}

async fn interrupt(client: &mut RemoteAppServerClient, output: &NativeRunOutput) {
    // An interrupt acknowledgement is not a terminal model outcome.
    let _ = timeout(
        RPC_TIMEOUT,
        client.request(ClientRequest::TurnInterrupt {
            request_id: RequestId::Integer(3),
            params: TurnInterruptParams {
                thread_id: output.thread_id.clone(),
                turn_id: output.turn_id.clone(),
            },
        }),
    )
    .await;
}

fn observe_event(
    output: &mut NativeRunOutput,
    agent_output: &mut AgentOutput,
    observed: &RemoteAppServerObservedEvent,
    binding: &CodexTurnBinding,
) -> std::result::Result<bool, String> {
    let AppServerEvent::ServerNotification(notification) = observed.event() else {
        return Ok(false);
    };
    agent_output.observe(output, notification)?;
    match notification.as_ref() {
        ServerNotification::ThreadTokenUsageUpdated(usage)
            if usage.thread_id == output.thread_id && usage.turn_id == output.turn_id =>
        {
            let observed_tokens = u64::try_from(usage.token_usage.total.output_tokens)
                .map_err(|_| "invalid negative provider usage".to_string())?;
            if output
                .observed_output_tokens
                .is_some_and(|previous| observed_tokens < previous)
            {
                return Err("provider cumulative usage regressed".to_string());
            }
            output.observed_output_tokens = Some(observed_tokens);
        }
        ServerNotification::TurnCompleted(completed)
            if completed.thread_id == output.thread_id && completed.turn.id == output.turn_id =>
        {
            let receipt = adapt_observed_event(&binding.intent, &binding.turn_id, observed)
                .map_err(|error| format!("invalid App Server terminal witness: {error}"))?
                .ok_or_else(|| "turn/completed did not produce terminal receipt".to_string())?;
            let (status, physical_boundary) = match receipt.status {
                AdapterStatus::Succeeded => {
                    (NativeRunStatus::Completed, NativeBoundaryStatus::Succeeded)
                }
                AdapterStatus::Failed => (NativeRunStatus::Failed, NativeBoundaryStatus::Failed),
                AdapterStatus::Interrupted => (
                    NativeRunStatus::Interrupted,
                    NativeBoundaryStatus::Interrupted,
                ),
                _ => return Err("nonterminal adapter status for turn/completed".to_string()),
            };
            let correlation_digest = receipt
                .correlation_digest
                .ok_or_else(|| "terminal receipt omitted correlation digest".to_string())?
                .to_string();
            agent_output.complete_turn(&completed.turn.items, output)?;
            output.status = status;
            if output.boundary_status == NativeBoundaryStatus::Indeterminate {
                output.boundary_status = physical_boundary;
            }
            output.codex_terminal_correlation_digest = Some(correlation_digest);
            if let Some(error) = &completed.turn.error {
                output.stop_reason = Some(error.message.chars().take(1024).collect());
            }
            output.terminal_observed = true;
            downgrade_for_owner_loss(output);
            return Ok(true);
        }
        _ => {}
    }
    Ok(false)
}

#[cfg(test)]
#[path = "native_app_server_tests.rs"]
mod tests;
