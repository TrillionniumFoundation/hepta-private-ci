//! Retained facts from the explicit retrieval continuation, never a retry grant.
use codex_hepta_agentd::AgentRunReceipt;
use codex_hepta_infer_core::durable_control::NativeRetrievalPreparedDispatchV1;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;

use super::super::NativeRetrievalObservationV1;
use super::super::NativeRunOutput;

pub(super) type Failure = Box<dyn std::error::Error + Send + Sync>;

/// A successful local continuation keeps the original retrieval observation
/// and the latest acknowledged native state. Provider terminality, authority,
/// token usage, and retrieval identity remain separate facts.
#[derive(Debug)]
pub struct NativeRetrievalExecutionV1 {
    pub(super) observation: NativeRetrievalObservationV1,
    pub(super) facts: ExecutionFacts,
    pub(super) output: NativeRunOutput,
}

impl NativeRetrievalExecutionV1 {
    pub fn observation(&self) -> &NativeRetrievalObservationV1 {
        &self.observation
    }
    pub fn output(&self) -> &NativeRunOutput {
        &self.output
    }
    pub fn native_acknowledged(&self) -> Option<&NativeRunRecord> {
        self.facts.native_acknowledged.as_ref()
    }
    pub fn prepared(&self) -> Option<&NativeRetrievalPreparedDispatchV1> {
        self.facts.prepared.as_ref()
    }
    pub fn agentd_dispatch_acknowledged(&self) -> Option<&AgentRunReceipt> {
        self.facts.agentd_dispatch.as_ref()
    }
    pub fn agentd_latest_acknowledged(&self) -> Option<&AgentRunReceipt> {
        self.facts.agentd_latest.as_ref()
    }
}

/// The original observation is intentionally retained by value with borrowed
/// access only. Neither this error nor a historical ACK can reissue a Context
/// lease or the once-consumed local send proof.
///
/// A previous acknowledged record does not acknowledge a later failed append.
/// A consumed send handoff does not prove that the server received the request.
#[derive(Debug)]
pub struct NativeRetrievalExecutionErrorV1 {
    pub(super) cause: Failure,
    pub(super) observation: NativeRetrievalObservationV1,
    pub(super) facts: ExecutionFacts,
}

impl NativeRetrievalExecutionErrorV1 {
    pub fn cause(&self) -> &(dyn std::error::Error + Send + Sync) {
        self.cause.as_ref()
    }
    pub fn observation(&self) -> &NativeRetrievalObservationV1 {
        &self.observation
    }
    pub fn native_acknowledged(&self) -> Option<&NativeRunRecord> {
        self.facts.native_acknowledged.as_ref()
    }
    pub fn prepared(&self) -> Option<&NativeRetrievalPreparedDispatchV1> {
        self.facts.prepared.as_ref()
    }
    pub fn agentd_dispatch_acknowledged(&self) -> Option<&AgentRunReceipt> {
        self.facts.agentd_dispatch.as_ref()
    }
    pub fn agentd_latest_acknowledged(&self) -> Option<&AgentRunReceipt> {
        self.facts.agentd_latest.as_ref()
    }
    pub fn observed_output(&self) -> Option<&NativeRunOutput> {
        self.facts.observed_output.as_ref()
    }
    pub fn created_thread_id(&self) -> Option<&str> {
        self.facts.created_thread_id.as_deref()
    }
    pub fn send_handoff_consumed(&self) -> bool {
        self.facts.send_handoff_consumed
    }
}

impl std::fmt::Display for NativeRetrievalExecutionErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "native retrieval continuation: {}", self.cause)
    }
}

impl std::error::Error for NativeRetrievalExecutionErrorV1 {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(self.cause.as_ref())
    }
}

#[derive(Debug, Default)]
pub(in super::super) struct ExecutionFacts {
    pub native_acknowledged: Option<NativeRunRecord>,
    pub prepared: Option<NativeRetrievalPreparedDispatchV1>,
    pub agentd_dispatch: Option<AgentRunReceipt>,
    pub agentd_latest: Option<AgentRunReceipt>,
    pub observed_output: Option<NativeRunOutput>,
    pub created_thread_id: Option<String>,
    pub send_handoff_consumed: bool,
}
