//! Exact-bound Codex App Server request and observation adapter.
//!
//! Product terminality and retry-safe server rejection require process-local
//! evidence produced by the exact RemoteAppServerClient connection. A plain
//! protocol DTO or wire decode cannot be promoted into terminal success.

#![forbid(unsafe_code)]

// Compatibility exports of the sole server-side extension implementation.
use codex_hepta_prompt_extension as runtime_prompt;
mod execution_contract;
mod wire;

/// Owner-bound, bounded HMI attachment to an existing App Server thread.
pub mod hmi;

use std::error::Error as StdError;
use std::fmt;

use codex_app_server_client::AppServerEvent;
use codex_app_server_client::RemoteAppServerObservedEvent;
use codex_app_server_client::RemoteAppServerObservedResponse;
use codex_app_server_client::RemoteAppServerObservedServerError;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::ServerNotification;
use codex_app_server_protocol::Thread;
use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::ThreadReadLiveResponse;
use codex_app_server_protocol::ThreadReadResponse;
use codex_app_server_protocol::TurnCompletedNotification;
use codex_app_server_protocol::TurnStatus;
use codex_app_server_protocol::UserInput;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use codex_hepta_types::PromptDeliveryErrorV1;
pub use codex_hepta_types::PromptDeliveryObservationV1;
pub use codex_hepta_types::PromptDeliveryRejectReasonV1;
pub use wire::CODEX_OPERATION_INTENT_WIRE_PRODUCER_V2;

pub use execution_contract::CellExecutionIntentV1;
pub use execution_contract::CodexTurnBindingV1;
pub use execution_contract::ExecutionContractError;
pub use execution_contract::ExecutionContractErrorV2;
pub use execution_contract::ExecutionIntentKindV1;
pub use execution_contract::ExecutionReceiptV1;
pub use execution_contract::ExecutionStatusV1;
pub use execution_contract::FinalPayloadDigestV1;
pub use execution_contract::GenerationFenceWitnessV1;
pub use execution_contract::NativeExecutionAdapter;
pub use execution_contract::NativeExecutionAdapterV2;
pub use execution_contract::RecoveryDispositionV1;
pub use execution_contract::RuntimeExecutionError;
pub use execution_contract::RuntimeExecutionErrorV2;
pub use execution_contract::RuntimeReceiptV1;
pub use execution_contract::RuntimeReceiptV2;
pub use execution_contract::RuntimeToolIntentV1;
pub use execution_contract::ToolOutcomeV1;
pub use execution_contract::execute_native_tool_intent;
pub use runtime_prompt::ContextCompilerRuntimeAttachmentMetadataV2;
pub use runtime_prompt::ContextCompilerRuntimeAttachmentV2;
pub use runtime_prompt::ContextCompilerRuntimeDispatchFutureV2;
pub use runtime_prompt::ContextCompilerRuntimeDispatchV2;
pub use runtime_prompt::ContextCompilerRuntimeFinalUseFutureV2;
pub use runtime_prompt::ContextCompilerRuntimeFinalUseV2;
pub use runtime_prompt::ContextCompilerRuntimeHostErrorV2;
pub use runtime_prompt::ContextCompilerRuntimeHostV2;
pub use runtime_prompt::ContextCompilerRuntimePrepareFutureV2;
pub use runtime_prompt::ContextCompilerRuntimePrepareRequestV2;
pub use runtime_prompt::ContextCompilerRuntimeRecordFutureV2;
pub use runtime_prompt::ContextCompilerRuntimeTerminalV2;
pub use runtime_prompt::PromptRuntimeAttachmentV1;
pub use runtime_prompt::PromptRuntimeDeveloperFragmentV1;
pub use runtime_prompt::PromptRuntimeDispatchFuture;
pub use runtime_prompt::PromptRuntimeDispatchRecordV1;
pub use runtime_prompt::PromptRuntimeError;
pub use runtime_prompt::PromptRuntimeHost;
pub use runtime_prompt::PromptRuntimeHostError;
pub use runtime_prompt::PromptRuntimeMode;
pub use runtime_prompt::PromptRuntimePrepareFuture;
pub use runtime_prompt::PromptRuntimePrepareRequest;
pub use runtime_prompt::PromptRuntimeRecordFuture;
pub use runtime_prompt::PromptRuntimeTerminalOutcomeV1;
pub use runtime_prompt::PromptRuntimeTerminalRecordV1;
pub use runtime_prompt::install_prompt_runtime;
pub use wire::CODEX_OPERATION_INTENT_WIRE_SCHEMA_V2;
pub use wire::CodexOperationIntentWireV2;
pub use wire::WireAdapterError;
pub use wire::adapt_wire_v2;
pub use wire::codex_operation_intent_wire_schema_v2;
pub use wire::decode_codex_operation_intent_wire_v2;
pub use wire::encode_codex_operation_intent_wire_v2;

const MAX_APP_SERVER_VERSION_BYTES: usize = 128;
pub const APP_SERVER_V2_PROTOCOL_ID: &str = "codex.app-server.v2";
pub const TURN_START_METHOD_ID: &str = "turn.start";
pub const TURN_START_RPC_METHOD: &str = "turn/start";
pub const THREAD_READ_RPC_METHOD: &str = "thread/read";
pub const THREAD_READ_LIVE_RPC_METHOD: &str = "thread/readLive";
pub const OVERLOADED_ERROR_CODE: i64 = -32_001;
pub const INVALID_REQUEST_ERROR_CODE: i64 = -32_600;
pub const METHOD_NOT_FOUND_ERROR_CODE: i64 = -32_601;
pub const INVALID_PARAMS_ERROR_CODE: i64 = -32_602;
pub const INTERNAL_ERROR_CODE: i64 = -32_603;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AppServerRequestBinding {
    pub source_admission_digest: Digest32,
    pub agent_generation: Generation,
    /// App Server session identity returned by thread/start and bound into the
    /// exact request receipt before turn/start can cross the effect boundary.
    pub session_id: StableId,
    /// Stable product-provided user-message identity used for crash recovery.
    pub client_user_message_id: StableId,
    /// Digest of the exact user input submitted with turn/start.
    pub user_input_digest: Digest32,
    pub protocol_id: StableId,
    pub app_server_version: String,
    pub codex_home_digest: Digest32,
    pub connection_id: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CodexOperationIntent {
    pub operation_id: StableId,
    pub thread_id: StableId,
    pub method_id: StableId,
    pub payload_digest: Digest32,
    pub lease_payload_digest: Digest32,
    pub deadline_ms: u64,
    pub app_server_binding: Option<AppServerRequestBinding>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TerminalOutcome {
    Completed,
    Failed,
    Interrupted,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptProviderTerminalObservationV1 {
    pub terminal_observed: bool,
    pub observed_provider_request_digest: Digest32,
    pub delivered: bool,
    pub rejected_reason: Option<PromptDeliveryRejectReasonV1>,
    pub observed_token_positions: Option<Vec<u32>>,
    pub truncation_observed: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AdapterStatus {
    Succeeded,
    Failed,
    Interrupted,
    Rejected,
    Overloaded,
    TimedOut,
    Cancelled,
    Indeterminate,
    Quarantined,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RetryPosture {
    Never,
    SafeBeforeAdmission,
    ReconcileSameOperation,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CodexAdapterReceipt {
    pub operation_id: StableId,
    pub request_digest: Digest32,
    pub turn_id: Option<StableId>,
    pub correlation_digest: Option<Digest32>,
    pub status: AdapterStatus,
    pub retry_posture: RetryPosture,
    pub response_digest: Option<Digest32>,
    pub model_authority: bool,
    pub provider_authority: bool,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PromptDeliveryBoundaryInputV1 {
    pub compilation_id: StableId,
    pub expected_payload_digest: Digest32,
    pub terminal_observed: bool,
    pub delivered: bool,
    pub rejected_reason: Option<PromptDeliveryRejectReasonV1>,
    pub observed_token_positions: Option<Vec<u32>>,
    pub truncation_observed: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    EmptyDigest(&'static str),
    PayloadBindingMismatch,
    DeadlineExpired,
    ProductBindingRequired,
    InvalidAppServerVersion,
    UnsupportedProtocol,
    InvalidObservationIdentity(&'static str),
    CorrelationMismatch(&'static str),
    NonTerminalObservation,
    ObservationEncodingFailed,
    MissingTerminalResponse,
    InvalidPromptDeliveryObservation,
    PromptDeliveryNotTerminal,
    InvalidPromptDeliveryDisposition,
    TokenPositionLimitExceeded,
    NonCanonicalTokenPositions,
    PromptDeliveryContract(PromptDeliveryErrorV1),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl StdError for Error {}

pub fn observe_prompt_delivery_v1(
    now_ms: u64,
    intent: &CodexOperationIntent,
    compilation_id: StableId,
    observation: PromptProviderTerminalObservationV1,
) -> Result<PromptDeliveryObservationV1, Error> {
    validate_intent_static(intent)?;
    if now_ms >= intent.deadline_ms {
        return Err(Error::DeadlineExpired);
    }
    if !observation.terminal_observed {
        return Err(Error::MissingTerminalResponse);
    }
    if observation.observed_provider_request_digest.is_zero()
        || observation.observed_provider_request_digest != intent.payload_digest
    {
        return Err(Error::PayloadBindingMismatch);
    }
    let result = PromptDeliveryObservationV1 {
        compilation_id,
        provider_request_digest: observation.observed_provider_request_digest,
        delivered: observation.delivered,
        rejected_reason: observation.rejected_reason,
        observed_token_positions: observation.observed_token_positions,
        truncation_observed: observation.truncation_observed,
    };
    result
        .validate()
        .map_err(|_| Error::InvalidPromptDeliveryObservation)?;
    Ok(result)
}

/// Adapt a versioned cell intent into the existing Codex App Server spine.
///
/// This is the only cell-facing Codex entry point. It preserves the existing
/// request/reconciliation logic while making the new contract the admission
/// boundary; cells never construct App Server client types directly.
pub fn adapt_codex_cell_intent(
    now_ms: u64,
    cell: CellExecutionIntentV1,
) -> Result<CodexAdapterReceipt, Error> {
    cell.validate()
        .map_err(|_| Error::InvalidObservationIdentity("cell execution contract"))?;
    if cell.kind != ExecutionIntentKindV1::CodexTurn {
        return Err(Error::CorrelationMismatch("intent kind"));
    }
    let binding = cell
        .codex_binding
        .as_ref()
        .ok_or(Error::ProductBindingRequired)?;
    let method_id = StableId::new(TURN_START_METHOD_ID)
        .map_err(|_| Error::InvalidObservationIdentity("turn method"))?;
    let intent = CodexOperationIntent {
        operation_id: cell.operation_id,
        thread_id: binding.thread_id.clone(),
        method_id,
        payload_digest: cell.final_payload.digest,
        lease_payload_digest: cell.final_payload.digest,
        deadline_ms: cell.deadline_ms,
        app_server_binding: Some(AppServerRequestBinding {
            source_admission_digest: binding.source_admission_digest,
            agent_generation: cell.generation,
            session_id: binding.session_id.clone(),
            client_user_message_id: binding.client_user_message_id.clone(),
            user_input_digest: binding.user_input_digest,
            protocol_id: binding.protocol_id.clone(),
            app_server_version: binding.app_server_version.clone(),
            codex_home_digest: binding.codex_home_digest,
            connection_id: binding.connection_id,
        }),
    };
    adapt_request(now_ms, intent)
}

pub fn adapt_request(
    now_ms: u64,
    intent: CodexOperationIntent,
) -> Result<CodexAdapterReceipt, Error> {
    validate_intent_static(&intent)?;
    if now_ms >= intent.deadline_ms {
        return Err(Error::DeadlineExpired);
    }
    let request_digest = request_digest(&intent);
    Ok(receipt(
        &intent,
        request_digest,
        /*turn_id*/ None,
        /*correlation_digest*/ None,
        AdapterStatus::Indeterminate,
        RetryPosture::ReconcileSameOperation,
        /*response_digest*/ None,
    ))
}

pub fn adapt_observed_event(
    intent: &CodexOperationIntent,
    expected_turn_id: &StableId,
    observed: &RemoteAppServerObservedEvent,
) -> Result<Option<CodexAdapterReceipt>, Error> {
    validate_product_transport_binding(
        intent,
        observed.connection_id(),
        observed.server_version(),
        observed.codex_home(),
    )?;
    let AppServerEvent::ServerNotification(notification) = observed.event() else {
        return Ok(None);
    };
    let ServerNotification::TurnCompleted(completed) = notification.as_ref() else {
        return Ok(None);
    };
    adapt_turn_completed(intent, expected_turn_id, completed).map(Some)
}

pub fn adapt_observed_server_rejection(
    intent: &CodexOperationIntent,
    observed: &RemoteAppServerObservedServerError,
) -> Result<CodexAdapterReceipt, Error> {
    validate_product_transport_binding(
        intent,
        observed.connection_id(),
        observed.server_version(),
        observed.codex_home(),
    )?;
    if intent.method_id.as_str() != TURN_START_METHOD_ID
        || observed.method() != TURN_START_RPC_METHOD
    {
        return Err(Error::CorrelationMismatch("method"));
    }
    let request_digest = request_digest(intent);
    let response_digest = server_error_digest(observed.error());
    let (status, retry_posture) = match observed.error().code {
        OVERLOADED_ERROR_CODE => (AdapterStatus::Overloaded, RetryPosture::SafeBeforeAdmission),
        INVALID_REQUEST_ERROR_CODE | METHOD_NOT_FOUND_ERROR_CODE | INVALID_PARAMS_ERROR_CODE => {
            (AdapterStatus::Rejected, RetryPosture::Never)
        }
        // App Server can synthesize an internal error after awaiting Core turn
        // submission. Without a stronger admission-phase witness, that response
        // is accepted-or-unknown and must be reconciled instead of released.
        _ => (
            AdapterStatus::Indeterminate,
            RetryPosture::ReconcileSameOperation,
        ),
    };
    Ok(receipt(
        intent,
        request_digest,
        /*turn_id*/ None,
        /*correlation_digest*/ None,
        status,
        retry_posture,
        Some(response_digest),
    ))
}

pub fn adapt_observed_thread_read_reconciliation(
    intent: &CodexOperationIntent,
    expected_client_user_message_id: &str,
    expected_input: &[UserInput],
    observed: &RemoteAppServerObservedResponse<ThreadReadResponse>,
) -> Result<Option<CodexAdapterReceipt>, Error> {
    adapt_observed_thread_reconciliation(
        intent,
        expected_client_user_message_id,
        expected_input,
        observed,
        &observed.response().thread,
        THREAD_READ_RPC_METHOD,
    )
}

/// Reconcile only a sealed readback from the original live ephemeral session.
/// This observes an existing terminal turn and never grants execution authority.
pub fn adapt_observed_thread_read_live_reconciliation(
    intent: &CodexOperationIntent,
    expected_client_user_message_id: &str,
    expected_input: &[UserInput],
    observed: &RemoteAppServerObservedResponse<ThreadReadLiveResponse>,
) -> Result<Option<CodexAdapterReceipt>, Error> {
    if !observed.response().thread.ephemeral {
        return Err(Error::CorrelationMismatch(
            "reconciliation ephemeral thread",
        ));
    }
    adapt_observed_thread_reconciliation(
        intent,
        expected_client_user_message_id,
        expected_input,
        observed,
        &observed.response().thread,
        THREAD_READ_LIVE_RPC_METHOD,
    )
}

fn adapt_observed_thread_reconciliation<T>(
    intent: &CodexOperationIntent,
    expected_client_user_message_id: &str,
    expected_input: &[UserInput],
    observed: &RemoteAppServerObservedResponse<T>,
    thread: &Thread,
    expected_method: &str,
) -> Result<Option<CodexAdapterReceipt>, Error> {
    validate_intent_static(intent)?;
    let binding = intent
        .app_server_binding
        .as_ref()
        .ok_or(Error::ProductBindingRequired)?;
    if observed.method() != expected_method {
        return Err(Error::CorrelationMismatch("reconciliation method"));
    }
    if observed.connection_id() == 0 {
        return Err(Error::InvalidObservationIdentity(
            "reconciliation connection",
        ));
    }
    if observed.server_version() != Some(binding.app_server_version.as_str()) {
        return Err(Error::CorrelationMismatch(
            "reconciliation app server version",
        ));
    }
    let observed_home = observed
        .codex_home()
        .ok_or(Error::CorrelationMismatch("reconciliation codex home"))?;
    if Digest32::of_bytes(observed_home.as_bytes()) != binding.codex_home_digest {
        return Err(Error::CorrelationMismatch("reconciliation codex home"));
    }

    let expected_client_id = StableId::new(expected_client_user_message_id.to_string())
        .map_err(|_| Error::InvalidObservationIdentity("reconciliation client user message id"))?;
    if expected_client_id != binding.client_user_message_id {
        return Err(Error::CorrelationMismatch(
            "reconciliation client user message id",
        ));
    }
    let encoded_input =
        serde_json::to_vec(expected_input).map_err(|_| Error::ObservationEncodingFailed)?;
    if Digest32::of_bytes(&encoded_input) != binding.user_input_digest {
        return Err(Error::CorrelationMismatch("reconciliation user input"));
    }

    if thread.id != intent.thread_id.as_str() {
        return Err(Error::CorrelationMismatch("reconciliation thread"));
    }
    if thread.session_id != binding.session_id.as_str() {
        return Err(Error::CorrelationMismatch("reconciliation session"));
    }

    let mut matched_turn = None;
    for turn in &thread.turns {
        let mut saw_exact = false;
        for item in &turn.items {
            let ThreadItem::UserMessage {
                client_id: Some(client_id),
                content,
                ..
            } = item
            else {
                continue;
            };
            if client_id != expected_client_id.as_str() {
                continue;
            }
            if content.as_slice() != expected_input {
                return Err(Error::CorrelationMismatch("reconciliation user input"));
            }
            if saw_exact {
                return Err(Error::CorrelationMismatch(
                    "reconciliation duplicate user message",
                ));
            }
            saw_exact = true;
        }
        if saw_exact {
            if matched_turn.is_some() {
                return Err(Error::CorrelationMismatch("reconciliation duplicate turn"));
            }
            matched_turn = Some(turn);
        }
    }
    let Some(turn) = matched_turn else {
        return Ok(None);
    };
    let outcome = match turn.status {
        TurnStatus::Completed => TerminalOutcome::Completed,
        TurnStatus::Failed => TerminalOutcome::Failed,
        TurnStatus::Interrupted => TerminalOutcome::Interrupted,
        TurnStatus::InProgress => return Ok(None),
    };
    let turn_id =
        StableId::new(turn.id.clone()).map_err(|_| Error::InvalidObservationIdentity("turn"))?;
    let response_digest = reconciled_turn_response_digest(observed, turn)?;
    let request_digest = request_digest(intent);
    let correlation_digest =
        terminal_correlation_digest(request_digest, &turn_id, outcome, response_digest);
    let status = match outcome {
        TerminalOutcome::Completed => AdapterStatus::Succeeded,
        TerminalOutcome::Failed => AdapterStatus::Failed,
        TerminalOutcome::Interrupted => AdapterStatus::Interrupted,
    };
    let retry_posture = match outcome {
        TerminalOutcome::Interrupted => RetryPosture::ReconcileSameOperation,
        TerminalOutcome::Completed | TerminalOutcome::Failed => RetryPosture::Never,
    };
    Ok(Some(receipt(
        intent,
        request_digest,
        Some(turn_id),
        Some(correlation_digest),
        status,
        retry_posture,
        Some(response_digest),
    )))
}

#[must_use]
pub fn request_digest(intent: &CodexOperationIntent) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.codex.adapter.request.v6");
    push_id(&mut bytes, &intent.operation_id);
    push_id(&mut bytes, &intent.thread_id);
    push_id(&mut bytes, &intent.method_id);
    bytes.extend_from_slice(intent.payload_digest.as_array());
    bytes.extend_from_slice(intent.lease_payload_digest.as_array());
    bytes.extend_from_slice(&intent.deadline_ms.to_be_bytes());
    match &intent.app_server_binding {
        None => bytes.push(0),
        Some(binding) => {
            bytes.push(1);
            bytes.extend_from_slice(binding.source_admission_digest.as_array());
            bytes.extend_from_slice(&binding.agent_generation.get().to_be_bytes());
            push_id(&mut bytes, &binding.session_id);
            push_id(&mut bytes, &binding.client_user_message_id);
            bytes.extend_from_slice(binding.user_input_digest.as_array());
            push_id(&mut bytes, &binding.protocol_id);
            push_text(&mut bytes, &binding.app_server_version);
            bytes.extend_from_slice(binding.codex_home_digest.as_array());
            bytes.extend_from_slice(&binding.connection_id.to_be_bytes());
        }
    }
    Digest32::of_bytes(&bytes)
}

fn adapt_turn_completed(
    intent: &CodexOperationIntent,
    expected_turn_id: &StableId,
    notification: &TurnCompletedNotification,
) -> Result<CodexAdapterReceipt, Error> {
    validate_intent_static(intent)?;
    let thread_id = StableId::new(notification.thread_id.clone())
        .map_err(|_| Error::InvalidObservationIdentity("thread"))?;
    let turn_id = StableId::new(notification.turn.id.clone())
        .map_err(|_| Error::InvalidObservationIdentity("turn"))?;
    if thread_id != intent.thread_id {
        return Err(Error::CorrelationMismatch("thread"));
    }
    if &turn_id != expected_turn_id {
        return Err(Error::CorrelationMismatch("turn"));
    }
    let outcome = match &notification.turn.status {
        TurnStatus::Completed => TerminalOutcome::Completed,
        TurnStatus::Failed => TerminalOutcome::Failed,
        TurnStatus::Interrupted => TerminalOutcome::Interrupted,
        TurnStatus::InProgress => return Err(Error::NonTerminalObservation),
    };
    let encoded = serde_json::to_vec(notification).map_err(|_| Error::ObservationEncodingFailed)?;
    let response_digest = Digest32::of_bytes(&encoded);
    if response_digest.is_zero() {
        return Err(Error::EmptyDigest("terminal response"));
    }
    let status = match outcome {
        TerminalOutcome::Completed => AdapterStatus::Succeeded,
        TerminalOutcome::Failed => AdapterStatus::Failed,
        TerminalOutcome::Interrupted => AdapterStatus::Interrupted,
    };
    let retry_posture = match outcome {
        TerminalOutcome::Interrupted => RetryPosture::ReconcileSameOperation,
        TerminalOutcome::Completed | TerminalOutcome::Failed => RetryPosture::Never,
    };
    let request_digest = request_digest(intent);
    let correlation_digest =
        terminal_correlation_digest(request_digest, &turn_id, outcome, response_digest);
    Ok(receipt(
        intent,
        request_digest,
        Some(turn_id),
        Some(correlation_digest),
        status,
        retry_posture,
        Some(response_digest),
    ))
}

fn validate_intent_static(intent: &CodexOperationIntent) -> Result<(), Error> {
    if intent.payload_digest.is_zero() || intent.lease_payload_digest.is_zero() {
        return Err(Error::EmptyDigest("payload"));
    }
    if intent.payload_digest != intent.lease_payload_digest {
        return Err(Error::PayloadBindingMismatch);
    }
    if intent.deadline_ms == 0 {
        return Err(Error::DeadlineExpired);
    }
    if let Some(binding) = &intent.app_server_binding {
        if binding.source_admission_digest.is_zero() {
            return Err(Error::EmptyDigest("source admission"));
        }
        if binding.codex_home_digest.is_zero() {
            return Err(Error::EmptyDigest("codex home"));
        }
        if binding.user_input_digest.is_zero() {
            return Err(Error::EmptyDigest("user input"));
        }
        if binding.connection_id == 0 {
            return Err(Error::InvalidObservationIdentity("connection"));
        }
        if binding.protocol_id.as_str() != APP_SERVER_V2_PROTOCOL_ID {
            return Err(Error::UnsupportedProtocol);
        }
        if binding.app_server_version.is_empty()
            || binding.app_server_version.len() > MAX_APP_SERVER_VERSION_BYTES
            || binding
                .app_server_version
                .bytes()
                .any(|b| b.is_ascii_control())
        {
            return Err(Error::InvalidAppServerVersion);
        }
    }
    Ok(())
}

fn validate_product_transport_binding(
    intent: &CodexOperationIntent,
    connection_id: u64,
    server_version: Option<&str>,
    codex_home: Option<&str>,
) -> Result<(), Error> {
    validate_intent_static(intent)?;
    let binding = intent
        .app_server_binding
        .as_ref()
        .ok_or(Error::ProductBindingRequired)?;
    if connection_id != binding.connection_id {
        return Err(Error::CorrelationMismatch("connection"));
    }
    if server_version != Some(binding.app_server_version.as_str()) {
        return Err(Error::CorrelationMismatch("app server version"));
    }
    let codex_home = codex_home.ok_or(Error::CorrelationMismatch("codex home"))?;
    if Digest32::of_bytes(codex_home.as_bytes()) != binding.codex_home_digest {
        return Err(Error::CorrelationMismatch("codex home"));
    }
    Ok(())
}

fn receipt(
    intent: &CodexOperationIntent,
    request_digest: Digest32,
    turn_id: Option<StableId>,
    correlation_digest: Option<Digest32>,
    status: AdapterStatus,
    retry_posture: RetryPosture,
    response_digest: Option<Digest32>,
) -> CodexAdapterReceipt {
    CodexAdapterReceipt {
        operation_id: intent.operation_id.clone(),
        request_digest,
        turn_id,
        correlation_digest,
        status,
        retry_posture,
        response_digest,
        model_authority: false,
        provider_authority: false,
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn terminal_correlation_digest(
    request_digest: Digest32,
    turn_id: &StableId,
    outcome: TerminalOutcome,
    response_digest: Digest32,
) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.codex.adapter.terminal-correlation.v2");
    bytes.extend_from_slice(request_digest.as_array());
    push_id(&mut bytes, turn_id);
    bytes.push(match outcome {
        TerminalOutcome::Completed => 1,
        TerminalOutcome::Failed => 2,
        TerminalOutcome::Interrupted => 3,
    });
    bytes.extend_from_slice(response_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn reconciled_turn_response_digest<T>(
    observed: &RemoteAppServerObservedResponse<T>,
    turn: &codex_app_server_protocol::Turn,
) -> Result<Digest32, Error> {
    let encoded_turn = serde_json::to_vec(turn).map_err(|_| Error::ObservationEncodingFailed)?;
    let encoded_request_id =
        serde_json::to_vec(observed.request_id()).map_err(|_| Error::ObservationEncodingFailed)?;
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.codex.adapter.reconciled-turn.v1");
    push_text(&mut bytes, observed.method());
    push_bytes(&mut bytes, &encoded_request_id);
    bytes.extend_from_slice(&observed.connection_id().to_be_bytes());
    push_text(
        &mut bytes,
        observed.server_version().ok_or(Error::CorrelationMismatch(
            "reconciliation app server version",
        ))?,
    );
    push_text(
        &mut bytes,
        observed
            .codex_home()
            .ok_or(Error::CorrelationMismatch("reconciliation codex home"))?,
    );
    push_bytes(&mut bytes, &encoded_turn);
    Ok(Digest32::of_bytes(&bytes))
}

fn server_error_digest(error: &JSONRPCErrorError) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.codex.adapter.server-error.v1");
    bytes.extend_from_slice(&error.code.to_be_bytes());
    push_text(&mut bytes, &error.message);
    if let Some(data) = &error.data
        && let Ok(encoded) = serde_json::to_vec(data)
    {
        push_bytes(&mut bytes, &encoded);
    }
    Digest32::of_bytes(&bytes)
}

/// Emits the runtime-owned prompt delivery observation only after the caller
/// supplies the exact bytes that crossed the Codex request boundary.
///
/// This adapter does not submit the request itself. It fails closed unless the
/// supplied bytes match the expected compilation attachment digest and the
/// caller reports a terminal delivered/rejected disposition.
pub fn observe_prompt_delivery_bytes_v1(
    input: PromptDeliveryBoundaryInputV1,
    submitted_payload: &[u8],
) -> Result<PromptDeliveryObservationV1, Error> {
    if input.expected_payload_digest.is_zero() {
        return Err(Error::EmptyDigest("expected prompt payload"));
    }
    let provider_request_digest = Digest32::of_bytes(submitted_payload);
    if provider_request_digest != input.expected_payload_digest {
        return Err(Error::PayloadBindingMismatch);
    }
    if !input.terminal_observed {
        return Err(Error::PromptDeliveryNotTerminal);
    }

    let observation = PromptDeliveryObservationV1 {
        compilation_id: input.compilation_id,
        provider_request_digest,
        delivered: input.delivered,
        rejected_reason: input.rejected_reason,
        observed_token_positions: input.observed_token_positions,
        truncation_observed: input.truncation_observed,
    };
    observation
        .validate()
        .map_err(map_prompt_delivery_contract_error)?;
    Ok(observation)
}

fn map_prompt_delivery_contract_error(error: PromptDeliveryErrorV1) -> Error {
    match error {
        PromptDeliveryErrorV1::InvalidDisposition => Error::InvalidPromptDeliveryDisposition,
        PromptDeliveryErrorV1::TokenPositionLimitExceeded => Error::TokenPositionLimitExceeded,
        PromptDeliveryErrorV1::NonCanonicalTokenPositions => Error::NonCanonicalTokenPositions,
        other => Error::PromptDeliveryContract(other),
    }
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    push_bytes(bytes, value.as_str().as_bytes());
}
fn push_text(bytes: &mut Vec<u8>, value: &str) {
    push_bytes(bytes, value.as_bytes());
}
fn push_bytes(bytes: &mut Vec<u8>, value: &[u8]) {
    let length = u32::try_from(value.len()).unwrap_or(u32::MAX);
    bytes.extend_from_slice(&length.to_be_bytes());
    bytes.extend_from_slice(value);
}

#[cfg(test)]
#[path = "deadline_digest_tests.rs"]
mod deadline_digest_tests;
#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;

mod execution_core;
pub use execution_core::canonical_codex_intent_v1;
