//! Source-only bridge to fixed-main execution_contract.rs public types.
//!
//! Preparing this envelope performs no dispatch. A host must separately
//! authorize/register a worker and resolve its immutable artifact references.
//! A transport success is returned only as advisory metadata, never as proof
//! of numerical correctness, durable output semantics, or production fitness.

#[path = "research_contract.rs"]
pub mod research_contract;

use crate::research_contract::ArtifactRef;
use crate::research_contract::ContractError;
use crate::research_contract::ResearchRequest;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellExecutionIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::ExecutionContractError;
use codex_hepta_types::ExecutionIntentKindV1;
use codex_hepta_types::ExecutionStatusV1;
use codex_hepta_types::FinalPayloadDigestV1;
use codex_hepta_types::Generation;
use codex_hepta_types::RecoveryDispositionV1;
use codex_hepta_types::RuntimeReceiptV1;
use codex_hepta_types::RuntimeToolIntentV1;
use codex_hepta_types::StableId;
use std::error::Error;
use std::fmt;

/// These are caller-supplied identities, not new authority grants.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Invocation {
    pub operation_id: StableId,
    pub cell_id: StableId,
    pub organ_id: StableId,
    pub generation: Generation,
    pub tool_id: StableId,
    pub idempotency_key: StableId,
    pub host_scope: StableId,
    pub payload_kind: StableId,
    pub deadline_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PreparedRequest {
    intent: RuntimeToolIntentV1,
    /// This exact buffer must be stored/resolved by its digest, not rebuilt
    /// from an unchecked command or file path supplied to the worker.
    payload: Vec<u8>,
    request_digest: Digest32,
}

impl PreparedRequest {
    pub fn intent(&self) -> &RuntimeToolIntentV1 {
        &self.intent
    }

    pub fn payload(&self) -> &[u8] {
        &self.payload
    }

    pub fn request_digest(&self) -> Digest32 {
        self.request_digest
    }
}

pub fn prepare(
    request: &ResearchRequest,
    invocation: Invocation,
) -> Result<PreparedRequest, EnvelopeError> {
    let body = request.canonical_bytes().map_err(EnvelopeError::Contract)?;
    let request_digest = Digest32::of_bytes(&body);
    if invocation.deadline_ms == 0 {
        return Err(EnvelopeError::Receipt);
    }
    let mut payload = b"hepta.ndu.research-worker.invocation.v1\0".to_vec();
    // The native common cell digest does not itself include these outer tool
    // fields. Bind them explicitly into the final payload as well.
    for id in [
        &invocation.operation_id,
        &invocation.cell_id,
        &invocation.organ_id,
        &invocation.tool_id,
        &invocation.idempotency_key,
        &invocation.host_scope,
        &invocation.payload_kind,
    ] {
        let bytes = id.as_str().as_bytes();
        payload.extend_from_slice(&(bytes.len() as u16).to_be_bytes());
        payload.extend_from_slice(bytes);
    }
    payload.extend_from_slice(&invocation.generation.get().to_be_bytes());
    payload.extend_from_slice(&invocation.deadline_ms.to_be_bytes());
    payload.extend_from_slice(&(body.len() as u32).to_be_bytes());
    payload.extend_from_slice(&body);
    if payload.len() > 66_560 {
        return Err(EnvelopeError::Contract(ContractError::RequestSize));
    }
    let digest = Digest32::of_bytes(&payload);
    let intent = RuntimeToolIntentV1 {
        cell: CellExecutionIntentV1 {
            operation_id: invocation.operation_id,
            cell_id: invocation.cell_id,
            organ_id: invocation.organ_id.clone(),
            generation: invocation.generation,
            kind: ExecutionIntentKindV1::RuntimeTool,
            codex_binding: None,
            input_digest: request_digest,
            final_payload: FinalPayloadDigestV1 {
                scope_id: invocation.organ_id,
                generation: invocation.generation,
                payload_kind: invocation.payload_kind,
                digest,
            },
            deadline_ms: invocation.deadline_ms,
        },
        tool_id: invocation.tool_id,
        arguments_digest: digest,
        idempotency_key: invocation.idempotency_key,
        host_scope: invocation.host_scope,
    };
    intent.validate().map_err(EnvelopeError::Native)?;
    Ok(PreparedRequest { intent, payload, request_digest })
}

/// The scientific artifact consumer must independently read and validate all
/// these originals, including marker links and durable-vs-recorded frontiers.
/// This small transport bridge only joins their identities to one operation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResultReferences {
    pub operation_id: StableId,
    pub generation: Generation,
    pub request_digest: Digest32,
    pub source_after: ArtifactRef,
    pub scientific_result: ArtifactRef,
    pub return_index: ArtifactRef,
    pub group_close: ArtifactRef,
    pub readback_checkpoint: ArtifactRef,
    pub archive_receipt: ArtifactRef,
    pub normal_terminal: ArtifactRef,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AdvisoryReturn {
    pub references: ResultReferences,
    pub native_receipt: RuntimeReceiptV1,
    pub authority: AuthorityPosture,
}

/// Strict process/stream consistency only; no parser or writer is called.
///
/// Streams must be complete retained bytes. Passing a digest without reading
/// the stream is deliberately not an alternate API. A failed/unknown operation
/// must be reconciled under its original ID by the authorized host; this
/// function never converts failure to a fresh execution request.
pub fn join_terminal_return(
    prepared: &PreparedRequest,
    receipt: RuntimeReceiptV1,
    stdout: &[u8],
    stderr: &[u8],
    references: ResultReferences,
) -> Result<AdvisoryReturn, EnvelopeError> {
    receipt.validate_against(prepared.intent()).map_err(EnvelopeError::Native)?;
    if receipt.execution.status != ExecutionStatusV1::Completed
        || receipt.execution.recovery != RecoveryDispositionV1::None
        || receipt.execution.authority != AuthorityPosture::DENY_ALL
        || !receipt.tool_outcome.terminal_observed
        || receipt.tool_outcome.exit_code != Some(0)
        || receipt.tool_outcome.retryable
        || stdout.len() > 1024 * 1024
        || stderr.len() > 1024 * 1024
    {
        return Err(EnvelopeError::Receipt);
    }
    if receipt.tool_outcome.stdout_digest != Some(Digest32::of_bytes(stdout))
        || receipt.tool_outcome.stderr_digest != Some(Digest32::of_bytes(stderr))
    {
        return Err(EnvelopeError::Streams);
    }
    if references.operation_id != prepared.intent.cell.operation_id
        || references.generation != prepared.intent.cell.generation
        || references.request_digest != prepared.request_digest
    {
        return Err(EnvelopeError::ResultBinding);
    }
    for artifact in [
        references.source_after,
        references.scientific_result,
        references.return_index,
        references.group_close,
        references.readback_checkpoint,
        references.archive_receipt,
        references.normal_terminal,
    ] {
        artifact.validate(64 * 1024 * 1024).map_err(EnvelopeError::Contract)?;
    }
    Ok(AdvisoryReturn {
        references,
        native_receipt: receipt,
        authority: AuthorityPosture::DENY_ALL,
    })
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum EnvelopeError {
    Contract(ContractError),
    Native(ExecutionContractError),
    Receipt,
    Streams,
    ResultBinding,
}

impl fmt::Display for EnvelopeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl Error for EnvelopeError {}
