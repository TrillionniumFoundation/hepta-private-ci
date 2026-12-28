//! Opt-in native execution validation with complete operation-bound receipts.
//! Existing V1 values and validation behavior remain unchanged.

use std::fmt;
use std::future::Future;

use crate::CellExecutionIntentV1;
use crate::CodexTurnBindingV1;
use crate::Digest32;
use crate::ExecutionIntentKindV1;
use crate::ExecutionReceiptV1;
use crate::ExecutionStatusV1;
use crate::FinalPayloadDigestV1;
use crate::GenerationFenceWitnessV1;
use crate::RecoveryDispositionV1;
use crate::RuntimeToolIntentV1;
use crate::StableId;
use crate::ToolOutcomeV1;

// V2 is opt-in. Keep V1 constructors, error enums and validation behavior intact.
const MAX_APP_SERVER_VERSION_BYTES: usize = 128;
const CODEX_APP_SERVER_V2_PROTOCOL_ID: &str = "codex.app-server.v2";

impl FinalPayloadDigestV1 {
    pub fn validate_v2(&self) -> Result<(), ExecutionContractErrorV2> {
        if self.digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("final payload"));
        }
        Ok(())
    }
}

impl GenerationFenceWitnessV1 {
    pub fn validate_v2(&self) -> Result<(), ExecutionContractErrorV2> {
        if self.fence_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("generation fence"));
        }
        if self.migration_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("state migration"));
        }
        if self.old_writer_id == self.new_writer_id {
            return Err(ExecutionContractErrorV2::WriterIdentityCollision);
        }
        if self.predecessor_generation == Some(self.generation) {
            return Err(ExecutionContractErrorV2::GenerationSelfPredecessor);
        }
        // This witness describes a handoff between two distinct writers.
        // A missing predecessor is not evidence of a valid cutover, even
        // when the fence and migration digest fields are populated.
        let predecessor = self
            .predecessor_generation
            .ok_or(ExecutionContractErrorV2::NonSuccessorGeneration)?;
        if predecessor.get().checked_add(/*rhs*/ 1) != Some(self.generation.get()) {
            return Err(ExecutionContractErrorV2::NonSuccessorGeneration);
        }
        if !self.old_writer_fenced || !self.route_cutover_observed {
            return Err(ExecutionContractErrorV2::FenceNotComplete);
        }
        Ok(())
    }
}

impl CodexTurnBindingV1 {
    pub fn validate_v2(&self) -> Result<(), ExecutionContractErrorV2> {
        if self.protocol_id.as_str() != CODEX_APP_SERVER_V2_PROTOCOL_ID {
            return Err(ExecutionContractErrorV2::UnsupportedProtocol);
        }
        if self.app_server_version.is_empty() {
            return Err(ExecutionContractErrorV2::EmptyText("app server version"));
        }
        if self.app_server_version.len() > MAX_APP_SERVER_VERSION_BYTES
            || self
                .app_server_version
                .bytes()
                .any(|byte| byte.is_ascii_control())
        {
            return Err(ExecutionContractErrorV2::InvalidText("app server version"));
        }
        if self.source_admission_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("source admission"));
        }
        if self.user_input_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("user input"));
        }
        if self.codex_home_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("codex home"));
        }
        if self.connection_id == 0 {
            return Err(ExecutionContractErrorV2::ZeroConnection);
        }
        Ok(())
    }
}

impl CellExecutionIntentV1 {
    pub fn validate_v2(&self) -> Result<(), ExecutionContractErrorV2> {
        match (self.kind, self.codex_binding.as_ref()) {
            (ExecutionIntentKindV1::CodexTurn, Some(binding)) => binding.validate_v2()?,
            (ExecutionIntentKindV1::CodexTurn, None) => {
                return Err(ExecutionContractErrorV2::MissingCodexBinding);
            }
            (ExecutionIntentKindV1::RuntimeTool, Some(_)) => {
                return Err(ExecutionContractErrorV2::UnexpectedCodexBinding);
            }
            (ExecutionIntentKindV1::RuntimeTool, None) => {}
        }
        if self.input_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("cell input"));
        }
        if self.deadline_ms == 0 {
            return Err(ExecutionContractErrorV2::ExpiredDeadline);
        }
        if self.final_payload.scope_id != self.organ_id
            || self.final_payload.generation != self.generation
        {
            return Err(ExecutionContractErrorV2::PayloadScopeMismatch);
        }
        self.final_payload.validate_v2()
    }
}

impl RuntimeToolIntentV1 {
    pub fn validate_v2(&self) -> Result<(), ExecutionContractErrorV2> {
        if self.cell.kind != ExecutionIntentKindV1::RuntimeTool {
            return Err(ExecutionContractErrorV2::WrongIntentKind);
        }
        self.cell.validate_v2()?;
        if self.arguments_digest.is_zero() {
            return Err(ExecutionContractErrorV2::ZeroDigest("tool arguments"));
        }
        // The submitted arguments must be the exact final-use payload. A
        // separately bound digest is insufficient: the two cannot drift.
        if self.arguments_digest != self.cell.final_payload.digest {
            return Err(ExecutionContractErrorV2::ToolPayloadMismatch);
        }
        Ok(())
    }
}

impl ToolOutcomeV1 {
    pub fn validate_v2(&self) -> Result<(), ExecutionContractErrorV2> {
        if self.terminal_observed
            && self.exit_code.is_none()
            && self.stdout_digest.is_none()
            && self.stderr_digest.is_none()
        {
            return Err(ExecutionContractErrorV2::MissingTerminalOutcome);
        }
        if self.stdout_digest.is_some_and(Digest32::is_zero)
            || self.stderr_digest.is_some_and(Digest32::is_zero)
        {
            return Err(ExecutionContractErrorV2::ZeroDigest("tool output"));
        }
        // An exit code is only observable when the tool reached terminality.
        // Otherwise a forged "rejected before admission" receipt could
        // conceal a completed process and authorize a second execution.
        if !self.terminal_observed && self.exit_code.is_some() {
            return Err(ExecutionContractErrorV2::StatusOutcomeMismatch);
        }
        Ok(())
    }
}

impl RuntimeToolIntentV1 {
    #[must_use]
    pub fn intent_digest_v2(&self) -> Digest32 {
        let mut bytes = Vec::new();
        bytes.extend_from_slice(b"hepta.runtime.tool.intent.v2");
        bytes.extend_from_slice(self.cell.intent_digest().as_array());
        push_id_v2(&mut bytes, &self.tool_id);
        bytes.extend_from_slice(self.arguments_digest.as_array());
        push_id_v2(&mut bytes, &self.idempotency_key);
        push_id_v2(&mut bytes, &self.host_scope);
        Digest32::of_bytes(&bytes)
    }
}

impl ExecutionReceiptV1 {
    pub fn validate_against_v2(
        &self,
        intent: &CellExecutionIntentV1,
    ) -> Result<(), ExecutionContractErrorV2> {
        intent.validate_v2()?;
        if self.operation_id != intent.operation_id
            || self.intent_digest != intent.intent_digest()
            || self.generation != intent.generation
            || self.final_payload_digest != intent.final_payload
        {
            return Err(ExecutionContractErrorV2::ReceiptBindingMismatch);
        }
        if self.final_payload_digest.validate_v2().is_err() {
            return Err(ExecutionContractErrorV2::ReceiptBindingMismatch);
        }
        if self.outcome_digest.is_some_and(Digest32::is_zero) {
            return Err(ExecutionContractErrorV2::ZeroDigest("execution outcome"));
        }
        if matches!(
            self.status,
            ExecutionStatusV1::Completed | ExecutionStatusV1::Failed
        ) && self.outcome_digest.is_none()
        {
            return Err(ExecutionContractErrorV2::MissingTerminalOutcome);
        }
        // Completed or failed effects cannot be re-admitted. A terminally
        // failed operation may still need reconciliation under the same ID.
        // Unknown effects are reconcile-only, never pre-admission retries.
        // Rollback after a known failure is a separate governed operation.
        let recovery_allowed = matches!(
            (self.status, self.recovery),
            (ExecutionStatusV1::Completed, RecoveryDispositionV1::None)
                | (ExecutionStatusV1::Failed, RecoveryDispositionV1::None)
                | (
                    ExecutionStatusV1::Failed,
                    RecoveryDispositionV1::ReconcileSameOperation
                )
                | (ExecutionStatusV1::Failed, RecoveryDispositionV1::Quarantine)
                | (
                    ExecutionStatusV1::Failed,
                    RecoveryDispositionV1::RollbackToPredecessor
                )
                | (
                    ExecutionStatusV1::Indeterminate,
                    RecoveryDispositionV1::ReconcileSameOperation
                )
                | (
                    ExecutionStatusV1::Indeterminate,
                    RecoveryDispositionV1::Quarantine
                )
                | (ExecutionStatusV1::Rejected, RecoveryDispositionV1::None)
                | (
                    ExecutionStatusV1::Rejected,
                    RecoveryDispositionV1::RetryBeforeAdmission
                )
                | (
                    ExecutionStatusV1::Rejected,
                    RecoveryDispositionV1::Quarantine
                )
        );
        if !recovery_allowed {
            return Err(ExecutionContractErrorV2::StatusRecoveryMismatch);
        }
        Ok(())
    }
}

/// V2 native receipt whose operation binding is supplied by the backend.
/// The gate checks this observed binding; it never fills it from the request.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RuntimeReceiptV2 {
    pub execution: ExecutionReceiptV1,
    /// Exact binding to tool identity, arguments, idempotency key and host.
    pub runtime_intent_digest: Digest32,
    pub tool_outcome: ToolOutcomeV1,
}

impl RuntimeReceiptV2 {
    pub fn validate_against_v2(
        &self,
        intent: &RuntimeToolIntentV1,
    ) -> Result<(), ExecutionContractErrorV2> {
        intent.validate_v2()?;
        self.tool_outcome.validate_v2()?;
        self.execution.validate_against_v2(&intent.cell)?;
        if self.runtime_intent_digest != intent.intent_digest_v2() {
            return Err(ExecutionContractErrorV2::ReceiptBindingMismatch);
        }
        if self.execution.outcome_digest != Some(self.tool_outcome.outcome_digest()) {
            return Err(ExecutionContractErrorV2::OutcomeDigestMismatch);
        }
        if matches!(
            self.execution.status,
            ExecutionStatusV1::Completed | ExecutionStatusV1::Failed
        ) && !self.tool_outcome.terminal_observed
        {
            return Err(ExecutionContractErrorV2::StatusOutcomeMismatch);
        }
        // A nonzero native process exit is never a completed success. A
        // terminal success cannot separately request a retry of that effect.
        if self.execution.status == ExecutionStatusV1::Completed
            && (self.tool_outcome.exit_code.is_some_and(|code| code != 0)
                || self.tool_outcome.retryable)
        {
            return Err(ExecutionContractErrorV2::StatusOutcomeMismatch);
        }
        // Rejection is strictly pre-admission: neither a terminal result nor
        // partial stdout/stderr may have been observed from a native tool.
        // Otherwise a side-effecting, interrupted operation could be mislabeled
        // retry-safe even with a correctly recomputed outcome digest.
        if self.execution.status == ExecutionStatusV1::Rejected
            && (self.tool_outcome.terminal_observed
                || self.tool_outcome.stdout_digest.is_some()
                || self.tool_outcome.stderr_digest.is_some())
        {
            return Err(ExecutionContractErrorV2::StatusOutcomeMismatch);
        }
        // A native retry hint and a recovery directive must agree. A tool that
        // may have been admitted cannot authorize a fresh attempt through a
        // lower-level retryable bit, even when the observed outcome digest is
        // valid. Only a pre-admission rejection with no native evidence may
        // claim RetryBeforeAdmission; all other states are non-retryable here.
        let safe_to_retry = self.execution.status == ExecutionStatusV1::Rejected
            && self.execution.recovery == RecoveryDispositionV1::RetryBeforeAdmission;
        if self.tool_outcome.retryable != safe_to_retry {
            return Err(ExecutionContractErrorV2::StatusOutcomeMismatch);
        }
        Ok(())
    }
}

/// Errors of the opt-in V2 native boundary, separate from the V1 public enum.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RuntimeExecutionErrorV2 {
    InvalidIntent(ExecutionContractErrorV2),
    InvalidReceipt(ExecutionContractErrorV2),
    Rejected,
    Indeterminate,
    Transport(String),
}

impl fmt::Display for RuntimeExecutionErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for RuntimeExecutionErrorV2 {}

/// Backend that supplies a fully bound V2 receipt for a native operation.
/// Implementations validate the V2 intent before dispatch and bind their actual
/// operation observation to `runtime_intent_digest`; the gate never supplies it.
pub trait NativeExecutionAdapterV2: Send + Sync {
    fn execute(
        &self,
        intent: RuntimeToolIntentV1,
    ) -> impl Future<Output = Result<RuntimeReceiptV2, RuntimeExecutionErrorV2>> + Send;
}

/// Opt-in V2 validation failures; the V1 error shape is unchanged.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ExecutionContractErrorV2 {
    EmptyText(&'static str),
    InvalidText(&'static str),
    UnsupportedProtocol,
    ExpiredDeadline,
    ZeroDigest(&'static str),
    ZeroConnection,
    PayloadScopeMismatch,
    ToolPayloadMismatch,
    WrongIntentKind,
    MissingTerminalOutcome,
    MissingCodexBinding,
    UnexpectedCodexBinding,
    ReceiptBindingMismatch,
    OutcomeDigestMismatch,
    StatusOutcomeMismatch,
    StatusRecoveryMismatch,
    WriterIdentityCollision,
    GenerationSelfPredecessor,
    NonSuccessorGeneration,
    FenceNotComplete,
}

impl fmt::Display for ExecutionContractErrorV2 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for ExecutionContractErrorV2 {}

fn push_id_v2(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&(raw.len() as u32).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "execution_contract_tests.rs"]
mod native_v2_tests;
