//! Hosted runs share the control owner's journal and exclusive writer lock.
//! A reservation is one local in-flight slot, not a token or payment grant.
//! Unknown execution retains that slot; unknown token usage remains `None`.

use crate::control_contracts::OutputStorageMode;
use crate::control_contracts::ProtectedOutput;
use crate::control_contracts::ReconciledTerminalStatus;
use crate::control_contracts::VerifiedExecutionPlan;
use crate::control_contracts::VerifiedReconciliationReceipt;
use crate::control_contracts::VerifiedRetirement;
use sha2::Digest;
use sha2::Sha256;
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::validate_digest;
use super::validate_identity;

#[path = "native_dispatch_admission.rs"]
mod dispatch_admission;

#[path = "native_event_admission.rs"]
mod event_admission;

#[path = "native_observation_admission.rs"]
mod observation_admission;

#[path = "native_reserve_admission.rs"]
mod reserve_admission;

#[path = "native_prepared_input_v2.rs"]
mod prepared_input_v2;
pub use prepared_input_v2::NativeIntelligenceInputBindingV2;
pub use prepared_input_v2::NativePreparedInputV2;
pub use prepared_input_v2::NativeRunSnapshotV2;

#[path = "native_prepared_input_v3.rs"]
mod prepared_input_v3;
pub use prepared_input_v3::NativePersistentHistoryPolicyV1;
pub use prepared_input_v3::NativePreparedInputV3;

#[path = "native_checkpoint.rs"]
mod checkpoint;
use checkpoint::record_headroom;

pub(super) const JOURNAL_PREFIX: &str = "native-v1|";
pub(super) const CHECKPOINT_PREFIX: &str = "native-checkpoint-v2|";
pub(super) const LEGACY_CHECKPOINT_PREFIX: &str = "native-checkpoint-v1|";
const MAX_NATIVE_OUTPUT_BYTES: usize = 1024 * 1024;
// Compact JSON expands each accepted UTF-8 byte by at most six bytes. The
// remaining output fields, both bounded reasons, keys and event framing fit
// within 64 KiB; dispatch/start/cancel keep their separate metadata allowance.
const MAX_NATIVE_OBSERVATION_LINE_BYTES: u64 = 6 * MAX_NATIVE_OUTPUT_BYTES as u64 + 64 * 1024;
const USAGE_HEADROOM_BYTES: u64 = 4 * 1024;
const TERMINAL_HEADROOM_BYTES: u64 = MAX_NATIVE_OBSERVATION_LINE_BYTES + 128 * 1024;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRequest {
    pub request_id: String,
    pub principal_id: String,
    pub worker_generation: u64,
    pub model: String,
    /// Binds the prompt, optional query, exact socket and execution timeout.
    pub payload_digest: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeRunStatus {
    Completed,
    Failed,
    Interrupted,
    Indeterminate,
}

#[derive(Clone, Copy, Debug, Default, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeBoundaryStatus {
    Succeeded,
    Failed,
    Interrupted,
    Cancelled,
    TimedOut,
    Quarantined,
    #[default]
    Indeterminate,
}

/// Provider terminality and the owner's authority observation are independent.
/// Missing historical fields never establish that authority was checked.
#[derive(Clone, Debug, Default, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
pub enum NativeOwnerAuthority {
    #[default]
    Unverified,
    /// The exact owner was ready at the last health check, not an atomic grant
    /// against revocation after that check.
    ObservedReady,
    Lost {
        reason: String,
    },
}

/// Fields observed by the native client, never a provider billing assertion.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRunOutput {
    pub thread_id: String,
    pub turn_id: String,
    pub model: String,
    pub model_provider: String,
    pub status: NativeRunStatus,
    #[serde(default)]
    pub boundary_status: NativeBoundaryStatus,
    pub output: String,
    pub observed_output_tokens: Option<u64>,
    pub terminal_observed: bool,
    pub stop_reason: Option<String>,
    #[serde(default)]
    pub owner_authority: NativeOwnerAuthority,
    /// Present for new runtime.codex-bound terminal observations. Historical
    /// records may omit it, but a dispatch carrying a codex request digest may
    /// not settle terminally without it.
    #[serde(default)]
    pub codex_terminal_correlation_digest: Option<String>,
}

impl NativeRunOutput {
    /// The CLI and callers must not infer authorized success from provider
    /// completion alone, including when replaying a historical observation.
    pub fn succeeded(&self) -> bool {
        self.terminal_observed
            && self.status == NativeRunStatus::Completed
            && self.boundary_status == NativeBoundaryStatus::Succeeded
            && self.stop_reason.is_none()
            && self.owner_authority == NativeOwnerAuthority::ObservedReady
            && self.codex_terminal_correlation_digest.is_some()
    }
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeReservationState {
    Reserved,
    Dispatching,
    Running,
    Cancelling,
    Indeterminate,
    Released,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeDispatch {
    pub thread_id: String,
    pub model_provider: String,
    /// Exact serialized additional context passed to turn/start.
    pub context_digest: String,
    /// Digest of the owner-native CognitiveContextSnapshot nested inside the
    /// additional context. It joins retrieval assignment evidence to this
    /// durable dispatch without claiming provider acceptance by itself.
    #[serde(default)]
    pub owner_context_digest: Option<String>,
    /// Exact serialized turn/start payload digest. Optional only for replaying
    /// pre-runtime.codex journal records.
    #[serde(default)]
    pub codex_payload_digest: Option<String>,
    /// Adapter request digest binding durable admission + physical payload.
    #[serde(default)]
    pub codex_request_digest: Option<String>,
    /// Version reported by the App Server initialize handshake.
    #[serde(default)]
    pub app_server_version: Option<String>,
    /// Exact protocol family/version, for example codex.app-server.v2.
    #[serde(default)]
    pub protocol_id: Option<String>,
    #[serde(default)]
    pub codex_source_admission_digest: Option<String>,
    #[serde(default)]
    pub codex_home_digest: Option<String>,
    #[serde(default)]
    pub codex_connection_id: Option<u64>,
    /// Exact App Server session returned by thread/start.
    #[serde(default)]
    pub codex_session_id: Option<String>,
    /// Absolute wall-clock deadline used for final-use and turn/start.
    #[serde(default)]
    pub codex_deadline_ms: Option<u64>,
    /// Exact claim-time authority epoch used by the final-use token.
    #[serde(default)]
    pub codex_authority_epoch: Option<u64>,
    /// Exact claim-time revocation revision used by the final-use token.
    #[serde(default)]
    pub codex_revocation_revision: Option<u64>,
    /// Domain-separated digest of the complete claim-time revocation head,
    /// including its revoked-grant set.
    #[serde(default)]
    pub codex_revocation_head_sha256: Option<String>,
    /// Digest of the independently signed final-use grant + exact claim-time
    /// revocation head witness claimed for this dispatch before physical turn/start.
    #[serde(default)]
    pub codex_authority_witness_sha256: Option<String>,
}

/// In-memory proof that this live process has durably prepared one dispatch but
/// has not crossed the external App Server effect boundary.
///
/// The token is deliberately non-cloneable and non-serializable. It belongs to
/// the exact live journal instance that prepared the dispatch. Reopening a
/// journal cannot reuse an old token, so recovery remains reconcile-only.
pub struct NativePreEffectAbortToken {
    pub(super) request_id: String,
    pub(super) dispatch_revision: u64,
    pub(super) journal_instance: Arc<()>,
}

impl std::fmt::Debug for NativePreEffectAbortToken {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NativePreEffectAbortToken([LOCAL ONLY])")
    }
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeDispatchRejectionStatus {
    Rejected,
    Overloaded,
    /// Legacy journal spelling retained for replay.
    Unavailable,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeDispatchRejection {
    pub status: NativeDispatchRejectionStatus,
    pub reason: String,
    pub response_digest: String,
    /// Only overload/pre-processing refusal may carry this bit.
    pub retry_safe_before_admission: bool,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRunRecord {
    pub request: NativeRequest,
    /// Explicit original input saved in the reservation event. Digest-only
    /// historical records remain absent; no later caller can backfill them.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub prepared_input_v2: Option<NativePreparedInputV2>,
    /// Explicit persistent-history input. Its policy and original payload are
    /// bound together; old V2 and digest-only records are never upgraded.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub prepared_input_v3: Option<NativePreparedInputV3>,
    pub revision: u64,
    pub state: NativeReservationState,
    pub dispatch: Option<NativeDispatch>,
    pub turn_id: Option<String>,
    pub cancel_requested: bool,
    /// A locally proven pre-dispatch stop releases a slot without pretending
    /// to have observed a provider terminal event or zero token consumption.
    pub pre_dispatch_stop: Option<String>,
    #[serde(default)]
    pub dispatch_rejection: Option<NativeDispatchRejection>,
    pub observation: Option<NativeRunOutput>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub execution_binding: Option<NativeExecutionBinding>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub protected_output: Option<ProtectedOutput>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub reconciliation: Option<NativeReconciliationAudit>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub retirement: Option<NativeRetirementAudit>,
}

enum PreparedNativeInput {
    V2(NativePreparedInputV2),
    V3(NativePreparedInputV3),
}

impl PreparedNativeInput {
    fn matches_retained(&self, record: &NativeRunRecord) -> bool {
        match self {
            Self::V2(input) => {
                record.prepared_input_v3.is_none()
                    && record
                        .prepared_input_v2
                        .as_ref()
                        .is_none_or(|original| original == input)
            }
            Self::V3(input) => {
                record.prepared_input_v2.is_none()
                    && record
                        .prepared_input_v3
                        .as_ref()
                        .is_none_or(|original| original == input)
            }
        }
    }
}

#[derive(Clone, Debug, Default)]
pub(super) struct NativeJournal {
    pub(super) instance: Arc<()>,
    maximum_in_flight: Option<usize>,
    active_reservations: usize,
    checkpoint_generation: u64,
    archive_chain_digest: Option<String>,
    checkpoint_digest: Option<String>,
    pub(super) records: BTreeMap<String, NativeRunRecord>,
    // Rebuilt only from persisted Started events, never from Observe turn IDs.
    pub(super) started_revisions: BTreeMap<String, u64>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) enum Event {
    Reserve {
        request: NativeRequest,
        maximum_in_flight: usize,
    },
    ReservePreparedV2 {
        request: NativeRequest,
        maximum_in_flight: usize,
        input: Box<NativePreparedInputV2>,
    },
    ReservePreparedV3 {
        request: NativeRequest,
        maximum_in_flight: usize,
        input: Box<NativePreparedInputV3>,
    },
    Dispatch {
        request_id: String,
        dispatch: NativeDispatch,
    },
    Started {
        request_id: String,
        turn_id: String,
    },
    RejectBeforeStart {
        request_id: String,
        rejection: NativeDispatchRejection,
    },
    Cancel {
        request_id: String,
    },
    Stop {
        request_id: String,
        reason: String,
    },
    AbortBeforeEffect {
        request_id: String,
        reason: String,
    },
    Observe {
        request_id: String,
        output: NativeRunOutput,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        protected_output: Option<ProtectedOutput>,
    },
    // Immutable terminal bodies need not be journaled again for usage alone.
    RefineUsage {
        request_id: String,
        expected_revision: u64,
        observed_output_tokens: u64,
    },

    BindExecution {
        request_id: String,
        binding: NativeExecutionBinding,
    },
    Reconcile {
        request_id: String,
        output: NativeRunOutput,
        audit: NativeReconciliationAudit,
    },
    Retire {
        request_id: String,
        audit: NativeRetirementAudit,
    },
    CheckpointReference {
        generation: u64,
        checkpoint_path: String,
        checkpoint_digest: String,
        archive_segment_digest: String,
        archive_chain_digest: String,
    },
}

impl Event {
    pub(super) fn request_id(&self) -> Option<&str> {
        match self {
            Self::Reserve { request, .. }
            | Self::ReservePreparedV2 { request, .. }
            | Self::ReservePreparedV3 { request, .. } => Some(&request.request_id),
            Self::BindExecution { request_id, .. }
            | Self::Reconcile { request_id, .. }
            | Self::Retire { request_id, .. }
            | Self::Dispatch { request_id, .. }
            | Self::Started { request_id, .. }
            | Self::RejectBeforeStart { request_id, .. }
            | Self::Cancel { request_id }
            | Self::Stop { request_id, .. }
            | Self::AbortBeforeEffect { request_id, .. }
            | Self::Observe { request_id, .. }
            | Self::RefineUsage { request_id, .. } => Some(request_id),
            Self::CheckpointReference { .. } => None,
        }
    }
}

impl DurableInferenceControl {
    /// The first admission pins the local slot limit for this journal. A
    /// duplicate binds every request field and never reserves a second slot.
    pub fn reserve_native(
        &mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> Result<NativeRunRecord, Error> {
        self.reserve_native_with_input(request, maximum_in_flight, /*input*/ None)
    }

    /// Reserves using explicitly supplied original input whose format and
    /// payload digest match the request. This preserves the existing local
    /// admission checks; it does not establish current execution authority.
    /// An existing digest-only reservation is returned without input backfill.
    pub fn reserve_native_prepared_v2(
        &mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
        input: NativePreparedInputV2,
    ) -> Result<NativeRunRecord, Error> {
        input.validate_request(&request)?;
        self.reserve_native_with_input(
            request,
            maximum_in_flight,
            Some(PreparedNativeInput::V2(input)),
        )
    }

    /// Atomically retains explicit persistent-history policy and original input.
    /// The policy validates before the unchanged local reservation gates; this
    /// method does not authorize execution or backfill an existing reservation.
    pub fn reserve_native_prepared_v3(
        &mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
        input: NativePreparedInputV3,
    ) -> Result<NativeRunRecord, Error> {
        input.validate_request(&request)?;
        self.reserve_native_with_input(
            request,
            maximum_in_flight,
            Some(PreparedNativeInput::V3(input)),
        )
    }

    fn reserve_native_with_input(
        &mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
        input: Option<PreparedNativeInput>,
    ) -> Result<NativeRunRecord, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity("native journal must be owner-only"));
            }
        }
        if self
            .native
            .maximum_in_flight
            .is_some_and(|limit| limit != maximum_in_flight)
            || self.records.contains_key(&request.request_id)
            || self.neuron.records.contains_key(&request.request_id)
            || self.generation.records.contains_key(&request.request_id)
            || self
                .native_retrieval
                .records
                .contains_key(&request.request_id)
        {
            return Err(Error::Conflict);
        }
        if let Some(record) = self.native.records.get(&request.request_id) {
            return if record.request == request
                && input
                    .as_ref()
                    .is_none_or(|input| input.matches_retained(record))
            {
                Ok(record.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        if self.records.len()
            + self.native.records.len()
            + self.neuron.records.len()
            + self.generation.records.len()
            >= self.capacity
        {
            return Err(Error::CapacityExceeded);
        }
        // New work must fund its bounded terminal liability alongside every
        // retained family's existing reserve. commit_native also charges the
        // exact encoded reservation before any state or file change.
        let committed_and_reserved = self
            .journal_bytes
            .checked_add(self.all_reserved_bytes()?)
            .and_then(|bytes| bytes.checked_add(TERMINAL_HEADROOM_BYTES))
            .ok_or(Error::ArithmeticOverflow)?;
        if committed_and_reserved > super::MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let id = request.request_id.clone();
        let event = match input {
            Some(PreparedNativeInput::V2(input)) => Event::ReservePreparedV2 {
                request,
                maximum_in_flight,
                input: Box::new(input),
            },
            Some(PreparedNativeInput::V3(input)) => Event::ReservePreparedV3 {
                request,
                maximum_in_flight,
                input: Box::new(input),
            },
            None => Event::Reserve {
                request,
                maximum_in_flight,
            },
        };
        self.commit_native(&id, event)
    }

    /// Must commit before `turn/start`, including before awaiting its response.
    pub fn dispatch_native(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
    ) -> Result<NativeRunRecord, Error> {
        // A fully funded existing reservation already owns this transition's
        // metadata. Its append still checks every family's remaining liability.
        // Unfunded historical records keep the original dispatch gate.
        let owns_dispatch_reserve = self
            .native
            .records
            .get(request_id)
            .is_some_and(|record| record.state == NativeReservationState::Reserved)
            && self
                .journal_bytes
                .checked_add(self.all_reserved_bytes()?)
                .ok_or(Error::ArithmeticOverflow)?
                <= super::MAX_JOURNAL_BYTES;
        if !owns_dispatch_reserve {
            self.ensure_native_dispatch_space()?;
        }
        self.commit_native(
            request_id,
            Event::Dispatch {
                request_id: request_id.to_string(),
                dispatch,
            },
        )
    }

    /// Commit the write-ahead dispatch while issuing a one-shot local proof
    /// that this exact process can still prove the external effect was not sent.
    pub fn dispatch_native_with_pre_effect_abort(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
    ) -> Result<(NativeRunRecord, NativePreEffectAbortToken), Error> {
        if let Some(binding) = self
            .native
            .records
            .get(request_id)
            .and_then(|record| record.execution_binding.as_ref())
        {
            let now_unix_ms: u64 = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(|_| Error::InvalidTime)?
                .as_millis()
                .try_into()
                .map_err(|_| Error::ArithmeticOverflow)?;
            let request = &self
                .native
                .records
                .get(request_id)
                .ok_or(Error::RequestNotFound)?
                .request;
            if binding.valid_until_unix_ms <= now_unix_ms
                || binding.provider_id != dispatch.model_provider
                || binding.worker_generation != request.worker_generation
                || binding.model_id != request.model
            {
                return Err(Error::AssignmentMismatch);
            }
        }
        let record = self.dispatch_native(request_id, dispatch)?;
        Ok((
            record.clone(),
            NativePreEffectAbortToken {
                request_id: request_id.to_string(),
                dispatch_revision: record.revision,
                journal_instance: Arc::clone(&self.native.instance),
            },
        ))
    }

    /// Release a prepared dispatch only while the same live journal instance
    /// owns the exact one-shot pre-effect proof. A different owner or reopened
    /// journal must reconcile instead of declaring the effect unsent.
    pub fn abort_native_before_effect(
        &mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> Result<NativeRunRecord, Error> {
        if !Arc::ptr_eq(&self.native.instance, &token.journal_instance) {
            return Err(Error::InvalidTransition);
        }
        let record = self
            .native
            .records
            .get(&token.request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.state != NativeReservationState::Dispatching
            || record.revision != token.dispatch_revision
            || record.turn_id.is_some()
            || record.observation.is_some()
            || record.dispatch_rejection.is_some()
            || record.cancel_requested
        {
            return Err(Error::InvalidTransition);
        }
        self.commit_native(
            &token.request_id,
            Event::AbortBeforeEffect {
                request_id: token.request_id.clone(),
                reason,
            },
        )
    }

    pub fn native_started(
        &mut self,
        request_id: &str,
        turn_id: String,
    ) -> Result<NativeRunRecord, Error> {
        self.commit_native(
            request_id,
            Event::Started {
                request_id: request_id.to_string(),
                turn_id,
            },
        )
    }

    /// A typed JSON-RPC error is evidence that the App Server returned a
    /// rejection rather than a lost acknowledgement. This transition is legal
    /// only after Dispatch and before any turn identity was observed.
    pub fn reject_native_before_start(
        &mut self,
        request_id: &str,
        rejection: NativeDispatchRejection,
    ) -> Result<NativeRunRecord, Error> {
        self.commit_native(
            request_id,
            Event::RejectBeforeStart {
                request_id: request_id.to_string(),
                rejection,
            },
        )
    }

    /// This records intent only: an interrupt acknowledgement never frees a slot.
    pub fn cancel_native(&mut self, request_id: &str) -> Result<NativeRunRecord, Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.cancel_requested {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::Cancel {
                request_id: request_id.to_string(),
            },
        )
    }

    pub fn stop_native_before_dispatch(
        &mut self,
        request_id: &str,
        reason: String,
    ) -> Result<NativeRunRecord, Error> {
        self.commit_native(
            request_id,
            Event::Stop {
                request_id: request_id.to_string(),
                reason,
            },
        )
    }

    /// Compatibility spelling for the canonical one-shot pre-effect abort.
    /// The caller must retain the opaque proof returned by durable dispatch;
    /// a request ID or a recovered journal record can never replace it.
    pub fn stop_native_before_turn_start(
        &mut self,
        token: NativePreEffectAbortToken,
        reason: String,
    ) -> Result<NativeRunRecord, Error> {
        self.abort_native_before_effect(token, reason)
    }

    /// Trusted host port: validates exact assignment and monotonic observations.
    /// Only matching terminal observations release local execution capacity.
    /// Missing usage never becomes zero and unknown execution may later settle.
    pub fn settle_native(
        &mut self,
        request_id: &str,
        mut output: NativeRunOutput,
    ) -> Result<NativeRunRecord, Error> {
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.observation.as_ref() == Some(&output) {
            return Ok(record.clone());
        }
        // Every bound terminal or content-bearing refinement uses the authorized
        // entrypoint. The qualified compact usage event must not bypass the
        // incoming output policy or durable economic limits.
        if record.execution_binding.is_some()
            && (!output.output.is_empty() || output.terminal_observed)
        {
            if record.dispatch_rejection.is_some() {
                return Err(Error::InvalidTransition);
            }
            return Err(Error::InvalidIdentity("native protected output"));
        }
        if let Some(previous) = &record.observation
            && previous.terminal_observed
            && let Some(tokens) = output.observed_output_tokens
        {
            // Compare every non-usage field without cloning the output body.
            output.observed_output_tokens = previous.observed_output_tokens;
            let usage_only = previous == &output;
            output.observed_output_tokens = Some(tokens);
            if usage_only {
                // Keep the original full-output admission before persisting a
                // compact usage-only event. Native framing failures must still
                // occur before any journal or owner mutation.
                observation_admission::normalize(record, output)?;
                return self.commit_native(
                    request_id,
                    Event::RefineUsage {
                        request_id: request_id.to_string(),
                        expected_revision: record.revision,
                        observed_output_tokens: tokens,
                    },
                );
            }
        }
        self.commit_native(
            request_id,
            Event::Observe {
                request_id: request_id.to_string(),
                output,
                protected_output: None,
            },
        )
    }

    pub fn native_record(&self, request_id: &str) -> Option<&NativeRunRecord> {
        self.native.records.get(request_id)
    }

    pub(super) fn ensure_native_dispatch_space(&self) -> Result<(), Error> {
        // Missing, non-Reserved and unfunded historical records keep the
        // original capacity-before-lookup/validation gate. A funded Reserved
        // record consumes its own bounded allowance through commit_native.
        let committed_and_reserved = self
            .journal_bytes
            .checked_add(self.all_reserved_bytes()?)
            .ok_or(Error::ArithmeticOverflow)?;
        if committed_and_reserved > super::MAX_JOURNAL_BYTES - COMPACTION_HEADROOM_BYTES {
            return Err(Error::CapacityExceeded);
        }
        Ok(())
    }

    fn commit_native(&mut self, request_id: &str, event: Event) -> Result<NativeRunRecord, Error> {
        if event.request_id() != Some(request_id) {
            return Err(Error::AssignmentMismatch);
        }
        // Dedicated retrieval successors retain their original obligation.
        // Legacy native events cannot dispatch, cancel or release it.
        if self.native_retrieval.records.contains_key(request_id) {
            return Err(Error::InvalidTransition);
        }
        // Stage only the affected record. The admission count still covers
        // every record owned by this journal, including uncertain executions.
        let mut next = NativeJournal {
            instance: Arc::clone(&self.native.instance),
            maximum_in_flight: self.native.maximum_in_flight,
            active_reservations: self.native.active_reservations,
            checkpoint_generation: self.native.checkpoint_generation,
            archive_chain_digest: self.native.archive_chain_digest.clone(),
            checkpoint_digest: self.native.checkpoint_digest.clone(),
            records: BTreeMap::new(),
            started_revisions: BTreeMap::new(),
        };
        if let Some(previous) = self.native.records.get(request_id) {
            next.records
                .insert(request_id.to_string(), previous.clone());
        }
        if let Some(revision) = self.native.started_revisions.get(request_id) {
            next.started_revisions
                .insert(request_id.to_string(), *revision);
        }
        next.apply(event.clone())?;
        let updated = next
            .records
            .remove(request_id)
            .ok_or(Error::RequestNotFound)?;
        // Retries may repeat the provider's raw boundary status even after
        // the owner has normalized it. Do not grow the journal for that no-op.
        if matches!(&event, Event::Observe { .. })
            && let Some(previous) = self.native.records.get(request_id)
            && previous.state == updated.state
            && previous.turn_id == updated.turn_id
            && previous.observation == updated.observation
            && previous.protected_output == updated.protected_output
        {
            return Ok(previous.clone());
        }
        // Lookup, pure validation, checked revision advancement and normalized
        // retries retain their original priority. The append still refuses a
        // poisoned writer before touching the file or publishing staged state.
        let json =
            serde_json::to_string(&event).map_err(|_| Error::CorruptJournal("native encode"))?;
        let previous_headroom = self
            .native
            .records
            .get(request_id)
            .map_or(/*default*/ 0, record_headroom);
        let headroom_after = super::maintenance::replace_headroom(
            self.reserved_headroom_bytes,
            previous_headroom,
            record_headroom(&updated),
        )?;
        self.append_preserving_headroom(&format!("{JOURNAL_PREFIX}{json}\n"), headroom_after)?;
        self.reserved_headroom_bytes = headroom_after;
        self.native.maximum_in_flight = next.maximum_in_flight;
        self.native.active_reservations = next.active_reservations;
        self.native
            .records
            .insert(request_id.to_string(), updated.clone());
        if let Some(revision) = next.started_revisions.get(request_id) {
            self.native
                .started_revisions
                .insert(request_id.to_string(), *revision);
        }
        Ok(updated)
    }
}

impl NativeJournal {
    pub(super) fn reserve_for_retrieval(
        &mut self,
        request: NativeRequest,
        maximum_in_flight: usize,
    ) -> Result<(), Error> {
        self.apply(Event::Reserve {
            request,
            maximum_in_flight,
        })
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        retrieval: &BTreeMap<String, super::retrieval::NativeRetrievalIntentV1>,
    ) -> Result<Option<String>, Error> {
        let event: Event =
            serde_json::from_str(json).map_err(|_| Error::CorruptJournal("native decode"))?;
        // Checkpoint references have no request ID. Their full installed cut
        // is checked by the common replay router after the reference applies.
        if event
            .request_id()
            .is_some_and(|id| retrieval.contains_key(id))
        {
            return Err(Error::CorruptJournal("retrieval native reservation"));
        }
        let request_id = event.request_id().map(str::to_string);
        self.apply(event)?;
        Ok(request_id)
    }

    pub(super) fn apply_retrieval_transition(&mut self, event: Event) -> Result<(), Error> {
        self.apply(event)
    }

    fn apply(&mut self, event: Event) -> Result<(), Error> {
        if let Event::CheckpointReference {
            generation,
            checkpoint_path,
            checkpoint_digest,
            archive_segment_digest,
            archive_chain_digest,
        } = event
        {
            return self.apply_checkpoint_reference(
                generation,
                &checkpoint_path,
                &checkpoint_digest,
                &archive_segment_digest,
                &archive_chain_digest,
            );
        }
        if let Event::ReservePreparedV2 {
            request,
            maximum_in_flight,
            input,
        } = event
        {
            input.validate_request(&request)?;
            let request_id = request.request_id.clone();
            self.apply(Event::Reserve {
                request,
                maximum_in_flight,
            })?;
            self.records
                .get_mut(&request_id)
                .ok_or(Error::RequestNotFound)?
                .prepared_input_v2 = Some(*input);
            return Ok(());
        }
        if let Event::ReservePreparedV3 {
            request,
            maximum_in_flight,
            input,
        } = event
        {
            input.validate_request(&request)?;
            let request_id = request.request_id.clone();
            self.apply(Event::Reserve {
                request,
                maximum_in_flight,
            })?;
            self.records
                .get_mut(&request_id)
                .ok_or(Error::RequestNotFound)?
                .prepared_input_v3 = Some(*input);
            return Ok(());
        }
        if let Event::Reserve {
            request,
            maximum_in_flight,
        } = event
        {
            reserve_admission::validate(&request, maximum_in_flight)?;
            if self
                .maximum_in_flight
                .is_some_and(|limit| limit != maximum_in_flight)
                || self.records.contains_key(&request.request_id)
            {
                return Err(Error::Conflict);
            }
            if self.active_reservations >= maximum_in_flight {
                return Err(Error::CapacityExceeded);
            }
            let active_reservations = self
                .active_reservations
                .checked_add(/*rhs*/ 1)
                .ok_or(Error::ArithmeticOverflow)?;
            self.maximum_in_flight = Some(maximum_in_flight);
            self.records.insert(
                request.request_id.clone(),
                NativeRunRecord {
                    request,
                    prepared_input_v2: None,
                    prepared_input_v3: None,
                    revision: 1,
                    state: NativeReservationState::Reserved,
                    dispatch: None,
                    turn_id: None,
                    cancel_requested: false,
                    pre_dispatch_stop: None,
                    dispatch_rejection: None,
                    observation: None,
                    execution_binding: None,
                    protected_output: None,
                    reconciliation: None,
                    retirement: None,
                },
            );
            self.active_reservations = active_reservations;
            return Ok(());
        }
        let started_event = matches!(&event, Event::Started { .. });
        let id = match &event {
            Event::Reserve { .. }
            | Event::ReservePreparedV2 { .. }
            | Event::ReservePreparedV3 { .. }
            | Event::CheckpointReference { .. } => {
                return Err(Error::InvalidTransition);
            }
            Event::BindExecution { request_id, .. }
            | Event::Reconcile { request_id, .. }
            | Event::Retire { request_id, .. }
            | Event::Dispatch { request_id, .. }
            | Event::Started { request_id, .. }
            | Event::RejectBeforeStart { request_id, .. }
            | Event::Cancel { request_id }
            | Event::Stop { request_id, .. }
            | Event::AbortBeforeEffect { request_id, .. }
            | Event::Observe { request_id, .. }
            | Event::RefineUsage { request_id, .. } => request_id,
        };
        let record = self.records.get_mut(id).ok_or(Error::RequestNotFound)?;
        let was_active = record.state != NativeReservationState::Released;
        match event {
            Event::Reserve { .. }
            | Event::ReservePreparedV2 { .. }
            | Event::ReservePreparedV3 { .. }
            | Event::CheckpointReference { .. } => {
                return Err(Error::InvalidTransition);
            }
            Event::BindExecution { binding, .. } => {
                if record.state != NativeReservationState::Reserved
                    || record.execution_binding.is_some()
                {
                    return Err(Error::InvalidTransition);
                }
                validate_execution_binding(record, &binding)?;
                record.execution_binding = Some(binding);
            }
            Event::Dispatch { dispatch, .. } => {
                if record.state != NativeReservationState::Reserved {
                    return Err(Error::InvalidTransition);
                }
                dispatch_admission::validate(&dispatch)?;
                if let Some(binding) = &record.execution_binding
                    && dispatch.model_provider != binding.provider_id
                {
                    return Err(Error::AssignmentMismatch);
                }
                record.dispatch = Some(dispatch);
                record.state = NativeReservationState::Dispatching;
            }
            Event::Started { turn_id, .. } => {
                event_admission::started(record, &turn_id)?;
                record.turn_id = Some(turn_id);
                record.state = NativeReservationState::Running;
            }
            Event::RejectBeforeStart { rejection, .. } => {
                event_admission::reject_before_start(record, &rejection)?;
                let safe_before_admission = rejection.retry_safe_before_admission;
                record.dispatch_rejection = Some(rejection);
                record.state = if safe_before_admission {
                    NativeReservationState::Released
                } else {
                    NativeReservationState::Indeterminate
                };
            }
            Event::Cancel { .. } => {
                event_admission::cancel(record)?;
                record.cancel_requested = true;
                record.state = NativeReservationState::Cancelling;
            }
            Event::Stop { reason, .. } => {
                event_admission::stop(record, &reason)?;
                record.pre_dispatch_stop = Some(reason);
                record.state = NativeReservationState::Released;
            }
            Event::AbortBeforeEffect { reason, .. } => {
                event_admission::abort_before_effect(record, &reason)?;
                record.pre_dispatch_stop = Some(reason);
                record.state = NativeReservationState::Released;
            }
            Event::RefineUsage {
                expected_revision,
                observed_output_tokens,
                ..
            } => {
                if record.state != NativeReservationState::Released
                    || record.revision != expected_revision
                {
                    return Err(Error::Conflict);
                }
                let observation = record
                    .observation
                    .as_mut()
                    .ok_or(Error::TerminalObservationMissing)?;
                if !observation.terminal_observed
                    || observation
                        .observed_output_tokens
                        .is_some_and(|previous| observed_output_tokens <= previous)
                {
                    return Err(Error::Conflict);
                }
                observation.observed_output_tokens = Some(observed_output_tokens);
            }
            Event::Observe {
                output,
                protected_output,
                ..
            } => {
                // A proven pre-admission refusal cannot later acquire a turn.
                // Uncertain dispatch retains its rejection evidence while the
                // ordinary observation checks reconcile what actually happened.
                if record
                    .dispatch_rejection
                    .as_ref()
                    .is_some_and(|rejection| rejection.retry_safe_before_admission)
                {
                    return Err(Error::InvalidTransition);
                }
                // Bound content must retain the policy-derived metadata.
                // Keep the qualified reconciliation of uncertain dispatch refusals.
                if record.execution_binding.is_some()
                    && protected_output.is_none()
                    && !output.output.is_empty()
                {
                    return Err(Error::InvalidIdentity("native protected output"));
                }
                if let Some(protected) = &protected_output {
                    validate_protected_output_metadata(protected)?;
                    if record.execution_binding.is_none()
                        || protected
                            .journal_marker()
                            .map_err(|_| Error::InvalidIdentity("native protected output"))?
                            != output.output
                    {
                        return Err(Error::InvalidIdentity("native protected output"));
                    }
                }
                apply_observation(record, output)?;
                record.protected_output = protected_output;
            }
            Event::Reconcile { output, audit, .. } => {
                if !matches!(
                    record.state,
                    NativeReservationState::Dispatching
                        | NativeReservationState::Running
                        | NativeReservationState::Cancelling
                        | NativeReservationState::Indeterminate
                ) || record.execution_binding.is_none()
                    || record.dispatch_rejection.is_some()
                {
                    return Err(Error::InvalidTransition);
                }
                validate_digest(&audit.receipt_digest, "native reconciliation receipt")?;
                validate_identity(&audit.authenticated_key_id, "native reconciliation key")?;
                if audit.terminal_sequence == 0 {
                    return Err(Error::InvalidIdentity(
                        "native reconciliation terminal sequence",
                    ));
                }
                if let Some(digest) = &audit.output_digest {
                    validate_digest(digest, "native reconciliation output")?;
                }
                apply_observation(record, output)?;
                record.reconciliation = Some(audit);
            }
            Event::Retire { audit, .. } => {
                if record.execution_binding.is_none()
                    || record.state != NativeReservationState::Indeterminate
                    || record.retirement.is_some()
                    || audit.reason.is_empty()
                    || audit.reason.len() > 4096
                {
                    return Err(Error::InvalidTransition);
                }
                validate_digest(&audit.retirement_digest, "native retirement")?;
                validate_identity(&audit.operator_ids[0], "native retirement operator")?;
                validate_identity(&audit.operator_ids[1], "native retirement operator")?;
                validate_identity(&audit.key_ids[0], "native retirement key")?;
                validate_identity(&audit.key_ids[1], "native retirement key")?;
                if audit.operator_ids[0] == audit.operator_ids[1]
                    || audit.key_ids[0] == audit.key_ids[1]
                {
                    return Err(Error::InvalidTransition);
                }
                record.retirement = Some(audit);
                record.state = NativeReservationState::Released;
            }
        }
        record.revision = record
            .revision
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        if started_event {
            self.started_revisions
                .insert(record.request.request_id.clone(), record.revision);
        }
        let is_active = record.state != NativeReservationState::Released;
        self.active_reservations = match (was_active, is_active) {
            (true, false) => self
                .active_reservations
                .checked_sub(/*rhs*/ 1)
                .ok_or(Error::ArithmeticOverflow)?,
            // A later observation can restore uncertainty after a local stop.
            // Retain that truth even when it exceeds the admission limit.
            (false, true) => self
                .active_reservations
                .checked_add(/*rhs*/ 1)
                .ok_or(Error::ArithmeticOverflow)?,
            _ => self.active_reservations,
        };
        Ok(())
    }
}

fn apply_observation(record: &mut NativeRunRecord, output: NativeRunOutput) -> Result<(), Error> {
    let output = observation_admission::normalize(record, output)?;
    if !output.turn_id.is_empty() {
        record.turn_id = Some(output.turn_id.clone());
    }
    record.state = if output.terminal_observed {
        NativeReservationState::Released
    } else {
        NativeReservationState::Indeterminate
    };
    record.observation = Some(output);
    Ok(())
}

include!("native_control_v2_types.rs");
include!("native_control_v2_control_a.rs");
include!("native_control_v2_control_b.rs");
include!("native_control_v2_control_c.rs");
include!("native_control_v2_host.rs");
include!("native_control_v2_recovery.rs");
include!("native_control_v2_journal.rs");
include!("native_control_v2_helpers.rs");

#[cfg(test)]
#[path = "native_control_v2_tests.rs"]
mod v2_tests;

#[cfg(test)]
#[path = "native_control_v2_economic_tests.rs"]
mod economic_tests;

#[cfg(test)]
#[path = "native_control_tests.rs"]
mod tests;
