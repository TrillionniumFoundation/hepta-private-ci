//! Authority-checked inference worker boundary.
//!
//! The legacy boundary validates a pre-existing request, lease and reservation.
//! The native App Server profile invokes the owning Agent's configured provider
//! and observes its turn events. Neither profile issues grants, mutates fleet
//! state, infers success from queue acceptance, promotes or releases artifacts.

#![forbid(unsafe_code)]

/// Logical shared encoder and private head residency accounting.
/// Composition-aware shared encoder residency seam (qualification only).
pub mod composition;

pub mod generation_driver;
/// Model-manifest/grant state machine for native driver implementations.
pub mod model_worker;

/// Scope-fenced admission queue over the existing Worker and FinalUse owner.
pub mod batched_neuron;

// These owners retain the original Linux process supervisor and physical receipts.
#[cfg(target_os = "linux")]
pub mod smollm_cognitive_host;
#[cfg(target_os = "linux")]
pub mod smollm_cognitive_process;
#[cfg(target_os = "linux")]
pub mod smollm_neural_read;

mod actor_latency;
mod actor_mailbox;
mod actor_observation;
mod actor_policy;
mod actor_record_observation;
pub mod control_actor;
pub mod control_port;
pub mod final_use_authorizer;
#[cfg(feature = "experimental-local-model")]
pub mod local_model;
pub mod native_app_server;
mod native_capture_decision_command;
pub use native_capture_decision_command::NativeCaptureDecisionOperationV1;
pub use native_capture_decision_command::run_native_capture_decision_command_v1;
pub mod neuron_feature_intent;
pub mod neuron_microbatch;
pub mod neuron_worker_control;
pub mod profiles;
pub mod runtime_codex_attempt;
pub mod runtime_codex_quarantine;
pub mod runtime_codex_thread_lifecycle;
pub use actor_latency::NativeLatencySummary;
pub use control_actor::DispatchedNativeEffect;
pub use control_actor::NativeControlActorError;
pub use control_actor::NativeJournalWriterActor;
pub use control_actor::NativeJournalWriterHandle;
pub use control_actor::NativePublishedMetrics;
pub use control_actor::NativePublishedRecord;
pub use control_actor::NativePublishedRecordCacheMetrics;
pub use control_actor::NativeReconcilerActor;
pub use control_actor::NativeWriterLimits;
pub use control_actor::PreparedNativeEffect;
pub use control_port::NativeControlPort;
pub use control_port::NativeControlPortError;
pub mod output_protection;
pub mod unix_output_protector;
pub use output_protection::NativeOutputProtectionFuture;
pub use output_protection::NativeOutputProtector;
pub use unix_output_protector::UnixOutputProtector;
pub use unix_output_protector::UnixOutputProtectorConfig;
pub mod private_documents;

mod sequence_reader_artifact_v1;
pub use sequence_reader_artifact_v1::LoadedSequenceHeadV1;
pub use sequence_reader_artifact_v1::SequenceArtifactErrorV1;

mod sequence_reader_runtime_v1;
pub use sequence_reader_runtime_v1::SequenceReaderRuntimeV1;
pub use sequence_reader_runtime_v1::SequenceRuntimeErrorV1;

mod sequence_reader_provider_v1;
pub use sequence_reader_provider_v1::CellSequenceReaderV1;
pub use sequence_reader_provider_v1::CellSequenceReadoutV1;
pub use sequence_reader_provider_v1::SequenceProviderErrorV1;
pub use sequence_reader_provider_v1::SequenceReaderDispatchV1;
pub use sequence_reader_provider_v1::SequenceReaderHostConfigV1;
pub use sequence_reader_provider_v1::SequenceReaderPlanContextV1;
pub use sequence_reader_provider_v1::SequenceReaderProviderV1;

pub use neuron_microbatch::CellSequenceBridgeErrorV1;
pub use neuron_microbatch::CellSequenceDispatchV1;
pub use neuron_microbatch::NeuronFeatureAcquisitionFenceErrorV2;
pub use neuron_microbatch::SequenceReaderHostErrorV2;
pub use neuron_microbatch::SequenceReaderHostOutcomeV2;
pub use neuron_microbatch::SequenceReaderHostV2;

// Source16d profiles retain their original nominal DTOs and input domains.
// They do not change the default Current model/host APIs or feature activation.
/// Explicit qualification bridge, available only with the optional legacy fixture.
#[cfg(feature = "composition-model-driver-qualification")]
pub mod composition_model_adapter;
/// Registered generation backend using the explicit qualification-only legacy driver.
#[cfg(feature = "legacy-local-model-boundary")]
pub mod generation_driver_source16d;
pub mod governed_app_server;
/// Experimental signed-grant local-model boundary. It is absent from default
/// builds and cannot be treated as production execution evidence.
#[cfg(feature = "local-model-experimental")]
pub mod local_model_source16d;
/// Identity data shared by composition and the optional legacy model driver.
pub mod model_manifest;
/// Legacy in-memory model-driver fixture. Validation-only and never provider
/// execution evidence.
#[cfg(feature = "legacy-local-model-boundary")]
pub mod model_worker_source16d;
#[path = "source16d_host/native_app_server.rs"]
pub mod native_app_server_source16d;
/// Shared-feature reference neuron microbatch planning and execution.
pub mod neuron_microbatch_source16d;
/// Durable evidence adapter for signed terminal/usage reconciliation.
pub mod verified_reconciliation;
pub use neuron_microbatch_source16d::NeuronMicrobatchExecutionV1;
pub use neuron_microbatch_source16d::NeuronMicrobatchWorkerError;
pub use neuron_microbatch_source16d::NeuronMicrobatchWorkerV1;

#[cfg(feature = "legacy-local-model-boundary")]
mod memory_cell_driver;
#[cfg(feature = "legacy-local-model-boundary")]
pub use memory_cell_driver::MemoryCellBindingV1;
#[cfg(feature = "legacy-local-model-boundary")]
pub use memory_cell_driver::MemoryCellDriver;

// Source16d classification is separate from the Current profiles registry.
/// Closed-world public capability split for `inference.worker`.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InferenceWorkerProfile {
    HostedAppServerWorker,
    LocalModelWorker,
    LegacyReceiptBoundary,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProfileMaturity {
    ProductionCandidateNotActivated,
    ExperimentalNonProduction,
    ValidationOnly,
}

#[must_use]
pub const fn profile_maturity(profile: InferenceWorkerProfile) -> ProfileMaturity {
    match profile {
        InferenceWorkerProfile::HostedAppServerWorker => {
            ProfileMaturity::ProductionCandidateNotActivated
        }
        InferenceWorkerProfile::LocalModelWorker => ProfileMaturity::ExperimentalNonProduction,
        InferenceWorkerProfile::LegacyReceiptBoundary => ProfileMaturity::ValidationOnly,
    }
}

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

const MAX_TOKENS: u32 = 1_000_000;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InferenceRequest {
    pub request_id: StableId,
    pub reservation_id: StableId,
    pub model_digest: Digest32,
    pub prompt_digest: Digest32,
    pub maximum_tokens: u32,
    pub deadline_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuthorityLease {
    pub lease_id: StableId,
    pub request_id: StableId,
    pub model_digest: Digest32,
    pub payload_digest: Digest32,
    pub expires_at_ms: u64,
    pub revoked: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Reservation {
    pub reservation_id: StableId,
    pub request_id: StableId,
    pub model_digest: Digest32,
    pub maximum_tokens: u32,
    pub valid_until_ms: u64,
    pub cancelled: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExecutionObservation {
    pub output_digest: Digest32,
    pub consumed_tokens: u32,
    pub terminal_observed: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TerminalStatus {
    Succeeded,
    Indeterminate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InferenceReceipt {
    pub request_id: StableId,
    pub lease_id: StableId,
    pub reservation_id: StableId,
    pub status: TerminalStatus,
    pub output_digest: Option<Digest32>,
    pub consumed_tokens: u32,
    pub request_digest: Digest32,
    pub receipt_digest: Digest32,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    EmptyDigest(&'static str),
    InvalidMaximumTokens,
    RequestExpired,
    LeaseRevoked,
    LeaseExpired,
    ReservationCancelled,
    ReservationExpired,
    IdentityMismatch(&'static str),
    ModelMismatch(&'static str),
    PayloadMismatch,
    ReservationTooSmall,
    TokenLimitExceeded,
    MissingTerminalOutput,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

#[must_use]
pub fn request_digest(request: &InferenceRequest) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.inference.request.v1");
    push_id(&mut bytes, &request.request_id);
    push_id(&mut bytes, &request.reservation_id);
    bytes.extend_from_slice(request.model_digest.as_array());
    bytes.extend_from_slice(request.prompt_digest.as_array());
    bytes.extend_from_slice(&request.maximum_tokens.to_be_bytes());
    bytes.extend_from_slice(&request.deadline_ms.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

pub fn execute(
    now_ms: u64,
    request: InferenceRequest,
    lease: AuthorityLease,
    reservation: Reservation,
    observation: Option<ExecutionObservation>,
) -> Result<InferenceReceipt, Error> {
    validate(now_ms, &request, &lease, &reservation)?;
    let canonical_request_digest = request_digest(&request);
    if lease.payload_digest != canonical_request_digest {
        return Err(Error::PayloadMismatch);
    }

    let (status, output_digest, consumed_tokens) = match observation {
        None => (TerminalStatus::Indeterminate, None, 0),
        Some(value) => {
            if value.consumed_tokens > request.maximum_tokens
                || value.consumed_tokens > reservation.maximum_tokens
            {
                return Err(Error::TokenLimitExceeded);
            }
            if !value.terminal_observed {
                (TerminalStatus::Indeterminate, None, value.consumed_tokens)
            } else {
                if value.output_digest.is_zero() {
                    return Err(Error::MissingTerminalOutput);
                }
                (
                    TerminalStatus::Succeeded,
                    Some(value.output_digest),
                    value.consumed_tokens,
                )
            }
        }
    };

    let receipt_digest = digest_receipt(
        &request,
        &lease,
        &reservation,
        status,
        output_digest,
        consumed_tokens,
        canonical_request_digest,
    );
    Ok(InferenceReceipt {
        request_id: request.request_id,
        lease_id: lease.lease_id,
        reservation_id: reservation.reservation_id,
        status,
        output_digest,
        consumed_tokens,
        request_digest: canonical_request_digest,
        receipt_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn validate(
    now_ms: u64,
    request: &InferenceRequest,
    lease: &AuthorityLease,
    reservation: &Reservation,
) -> Result<(), Error> {
    if request.model_digest.is_zero() {
        return Err(Error::EmptyDigest("model"));
    }
    if request.prompt_digest.is_zero() {
        return Err(Error::EmptyDigest("prompt"));
    }
    if request.maximum_tokens == 0 || request.maximum_tokens > MAX_TOKENS {
        return Err(Error::InvalidMaximumTokens);
    }
    if now_ms >= request.deadline_ms {
        return Err(Error::RequestExpired);
    }
    if lease.revoked {
        return Err(Error::LeaseRevoked);
    }
    if now_ms >= lease.expires_at_ms {
        return Err(Error::LeaseExpired);
    }
    if reservation.cancelled {
        return Err(Error::ReservationCancelled);
    }
    if now_ms >= reservation.valid_until_ms {
        return Err(Error::ReservationExpired);
    }
    if lease.request_id != request.request_id {
        return Err(Error::IdentityMismatch("lease request"));
    }
    if reservation.request_id != request.request_id {
        return Err(Error::IdentityMismatch("reservation request"));
    }
    if reservation.reservation_id != request.reservation_id {
        return Err(Error::IdentityMismatch("reservation"));
    }
    if lease.model_digest != request.model_digest {
        return Err(Error::ModelMismatch("lease"));
    }
    if reservation.model_digest != request.model_digest {
        return Err(Error::ModelMismatch("reservation"));
    }
    if reservation.maximum_tokens < request.maximum_tokens {
        return Err(Error::ReservationTooSmall);
    }
    if lease.payload_digest.is_zero() {
        return Err(Error::EmptyDigest("lease payload"));
    }
    Ok(())
}

fn digest_receipt(
    request: &InferenceRequest,
    lease: &AuthorityLease,
    reservation: &Reservation,
    status: TerminalStatus,
    output_digest: Option<Digest32>,
    consumed_tokens: u32,
    canonical_request_digest: Digest32,
) -> Digest32 {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.inference.receipt.v1");
    push_id(&mut bytes, &request.request_id);
    push_id(&mut bytes, &lease.lease_id);
    push_id(&mut bytes, &reservation.reservation_id);
    bytes.extend_from_slice(canonical_request_digest.as_array());
    bytes.push(match status {
        TerminalStatus::Succeeded => 0,
        TerminalStatus::Indeterminate => 1,
    });
    match output_digest {
        Some(digest) => {
            bytes.push(1);
            bytes.extend_from_slice(digest.as_array());
        }
        None => bytes.push(0),
    }
    bytes.extend_from_slice(&consumed_tokens.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
mod control_actor_signed_fixture;

#[cfg(test)]
#[path = "lib_tests.rs"]
mod tests;

mod mem_direct_arithmetic_v1;
mod mem_direct_loss_v1;
pub use mem_direct_loss_v1::MemDirectLossErrorV1;
pub use mem_direct_loss_v1::MemDirectLossInputV1;
pub use mem_direct_loss_v1::MemDirectLossReceiptV1;
mod mem_direct_parameter_v1;
pub use mem_direct_parameter_v1::MemDirectCandidateEncoderV1;
pub use mem_direct_parameter_v1::MemDirectParameterErrorV1;
pub use mem_direct_parameter_v1::MemDirectParameterV1;
mod agentd_sequence_cell_v1;
pub use agentd_sequence_cell_v1::AgentdSequenceCellOwnersV1;
pub use agentd_sequence_cell_v1::AgentdSequenceCellStageV1;
pub use sequence_reader_provider_v1::AgentdSequenceParameterStageOwnersV1;
pub use sequence_reader_provider_v1::PreparedSequenceParameterCellV1;
pub use sequence_reader_provider_v1::SequenceParameterErrorV1;
