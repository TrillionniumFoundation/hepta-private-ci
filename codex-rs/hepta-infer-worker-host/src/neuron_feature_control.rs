//! Durable single-feature bridge for the existing legacy control/worker profile.
//!
//! The host supplies an already assigned control request, an independently
//! admitted lease, the loaded worker, and both clock domains. This bridge issues
//! no grants and is not a signed FinalUse authorizer or a model artifact loader.
//! Pending requests are never retried, including after a pre-effect refusal.

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as ControlError;
use codex_hepta_infer_core::durable_control::RequestState;
use codex_hepta_infer_core::durable_control::feature::NeuronFeatureBeginV1;
use codex_hepta_infer_core::durable_control::feature::NeuronFeatureRecordV1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use codex_hepta_infer_core::verify_neuron_feature_receipt_v1;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_types::StableId;

use super::Error as WorkerError;
use super::InferenceWorker;
use super::NeuronFeatureDriver;
use super::NeuronFeatureRequest;
use super::WorkerRequest;
use super::canonical_neuron_feature_payload_digest;
use super::parse_digest32;
use crate::AuthorityLease;

/// Trusted host context for one existing lease and Cell clock epoch. The host
/// must bind the Cell/enclosing Circuit deadline before invoking this adapter.
#[derive(Clone, Debug)]
pub struct NeuronFeatureControlContextV1 {
    pub principal_id: StableId,
    pub lease: AuthorityLease,
    /// Exact tuple admitted with the Cell definition, not inferred from a
    /// worker's model ID or its self-declared manifest digest alone.
    pub runtime_tuple: NeuronModelRuntimeTupleV1,
    pub cell_deadline_micros: u64,
}

/// Separate domains: owner/worker leases use Unix milliseconds; Cell deadlines
/// and queue measurements use the host's persistent monotonic microsecond epoch.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NeuronFeatureControlTimeV1 {
    pub unix_ms: u64,
    pub monotonic_micros: u64,
}

/// Execute through the existing durable owner and loaded worker, never an
/// externally supplied implementation of the neuron control port. Construction
/// does not submit, reserve, assign, load a model, or activate a daemon route.
pub struct NeuronFeatureControlPortV1<'a, D: NeuronFeatureDriver, C> {
    control: &'a mut DurableInferenceControl,
    worker: &'a mut InferenceWorker<D>,
    context: NeuronFeatureControlContextV1,
    clock: C,
}

impl<'a, D: NeuronFeatureDriver, C> NeuronFeatureControlPortV1<'a, D, C> {
    pub fn new(
        control: &'a mut DurableInferenceControl,
        worker: &'a mut InferenceWorker<D>,
        context: NeuronFeatureControlContextV1,
        clock: C,
    ) -> Self {
        Self { control, worker, context, clock }
    }

    fn authorized_request(
        &self,
        request: &NeuronFeatureRequestV1,
        now: NeuronFeatureControlTimeV1,
    ) -> Result<(NeuronFeatureRequest, NeuronModelRuntimeTupleV1), NeuronModelError> {
        let rejected = NeuronModelError::Rejected;
        let record = self.control.get(request.request_id.as_str()).ok_or(rejected)?;
        let reservation = record.reservation.as_ref().ok_or(rejected)?;
        let assignment = record.assignment.as_ref().ok_or(rejected)?;
        let lease = &self.context.lease;
        self.worker.validate_current_grant(now.unix_ms).map_err(worker_error)?;
        if record.state != RequestState::Assigned
            || record.request.principal_id != self.context.principal_id.as_str()
            || record.request.semantic_digest
                != neuron_feature_request_digest_v1(request).map_err(|_| rejected)?.to_string()
            || assignment.worker_id != self.worker.worker_id
            || assignment.worker_generation != self.worker.generation
            || request.generation.get() != self.worker.generation
            || reservation.authority_epoch != self.worker.grant.authority_epoch
            || lease.request_id != request.request_id
            || lease.model_digest.to_string() != record.request.model_digest
            || lease.revoked
            || now.unix_ms == 0
            || now.unix_ms >= record.request.deadline_ms
            || now.unix_ms >= reservation.valid_until_ms
            || now.unix_ms >= lease.expires_at_ms
            || now.monotonic_micros == 0
            || now.monotonic_micros >= self.context.cell_deadline_micros
        {
            return Err(rejected);
        }
        let manifest = &self.worker.models.get(request.model_id.as_str())
            .ok_or(NeuronModelError::Unavailable)?.manifest;
        if manifest.model_digest != record.request.model_digest
            || manifest.weights_digest != request.weights_digest.to_string()
        {
            return Err(rejected);
        }
        let worker_request = NeuronFeatureRequest {
            authorization: WorkerRequest {
                request_id: record.request.request_id.clone(),
                reservation_id: reservation.reservation_id.clone(),
                model_digest: record.request.model_digest.clone(),
                payload_digest: record.request.payload_digest.clone(),
                maximum_tokens: record.request.maximum_tokens,
                deadline_ms: record.request.deadline_ms,
                lease_payload_digest: lease.payload_digest.to_string(),
                reservation_model_digest: record.request.model_digest.clone(),
                reservation_maximum_tokens: reservation.maximum_tokens,
                cancelled: false,
            },
            encoder_digest: request.encoder_digest.to_string(),
            head_digest: request.head_digest.to_string(),
            weights_digest: request.weights_digest.to_string(),
            input_digest: request.input_digest.to_string(),
            feature_vector_q24: request.feature_vector_q24.clone(),
            expected_output_width: request.expected_output_width,
        };
        // Worker payload and typed request digests have distinct domains. Neither
        // can be substituted for the independently supplied lease payload.
        let payload = canonical_neuron_feature_payload_digest(&worker_request);
        if payload != record.request.payload_digest || payload != lease.payload_digest.to_string() {
            return Err(rejected);
        }
        let runtime = NeuronModelRuntimeTupleV1 {
            model_id: request.model_id.clone(),
            model_manifest_digest: parse_digest32(&manifest.model_digest).map_err(worker_error)?,
            weights_digest: parse_digest32(&manifest.weights_digest).map_err(worker_error)?,
            tokenizer_digest: parse_digest32(&manifest.tokenizer_digest).map_err(worker_error)?,
            preprocessor_digest: parse_digest32(&manifest.preprocessor_digest).map_err(worker_error)?,
            quantization_digest: parse_digest32(&manifest.quantization_digest).map_err(worker_error)?,
            runtime_digest: parse_digest32(&manifest.runtime_digest).map_err(worker_error)?,
            device_digest: parse_digest32(&manifest.device_digest).map_err(worker_error)?,
        };
        if runtime != self.context.runtime_tuple {
            return Err(rejected);
        }
        Ok((worker_request, runtime))
    }
}

impl<D: NeuronFeatureDriver, C: FnMut() -> NeuronFeatureControlTimeV1>
    NeuronInferenceControlPort for NeuronFeatureControlPortV1<'_, D, C>
{
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        if let Some(record) = read_record(self.control, &self.context.principal_id, request)? {
            if record.runtime_tuple != self.context.runtime_tuple {
                return Err(NeuronModelError::Rejected);
            }
            return record.receipt.clone().ok_or(NeuronModelError::Indeterminate);
        }
        let admitted = (self.clock)();
        let (worker_request, runtime) = self.authorized_request(request, admitted)?;
        let permit = match self.control.begin_neuron_feature(
            admitted.unix_ms, request.clone(), runtime.clone(),
        ).map_err(control_error)? {
            NeuronFeatureBeginV1::Fresh(permit) => permit,
            NeuronFeatureBeginV1::Existing(_) => {
                let record = read_record(self.control, &self.context.principal_id, request)?
                    .ok_or(NeuronModelError::Indeterminate)?;
                if record.runtime_tuple != self.context.runtime_tuple {
                    return Err(NeuronModelError::Rejected);
                }
                return record.receipt.clone().ok_or(NeuronModelError::Indeterminate);
            }
        };
        // Persistence may block. Re-sample both domains after it, reject clock
        // rollback, and recheck all live lease/worker/owner bindings before effect.
        let dispatched = (self.clock)();
        let queue_age = dispatched.monotonic_micros.checked_sub(admitted.monotonic_micros)
            .filter(|_| dispatched.unix_ms >= admitted.unix_ms)
            .ok_or(NeuronModelError::Rejected)?;
        let current = self.authorized_request(request, dispatched)?;
        if current != (worker_request.clone(), runtime.clone()) {
            return Err(NeuronModelError::Rejected);
        }
        let observed = self.worker.run_neuron_features_receipt(
            dispatched.unix_ms, request.model_id.as_str(), worker_request,
        ).map_err(|error| {
            if self.worker.poisoned { NeuronModelError::Indeterminate } else { worker_error(error) }
        })?;
        verify_neuron_feature_receipt_v1(request, &observed)
            .map_err(|_| NeuronModelError::Indeterminate)?;
        if observed.runtime_tuple != runtime {
            return Err(NeuronModelError::Indeterminate);
        }
        // Preserve physical usage and add only the measured control admission
        // wait. Cell adds its separate original host wait; recovery adds neither.
        let receipt = build_neuron_feature_receipt_v1(request, runtime, NeuronFeatureObservationV1 {
            encoder_digest: observed.encoder_digest,
            head_digest: observed.head_digest,
            drive_q24: observed.drive_q24,
            prediction_q24: observed.prediction_q24,
            observed_memory_bytes: observed.observed_memory_bytes,
            transient_allocation_bytes: observed.transient_allocation_bytes,
            queue_age_micros: observed.queue_age_micros.checked_add(queue_age)
                .ok_or(NeuronModelError::Indeterminate)?,
            latency_micros: observed.latency_micros,
            status: observed.status,
        }).map_err(|_| NeuronModelError::Indeterminate)?;
        let record = self.control.record_neuron_feature(permit, receipt)
            .map_err(|_| NeuronModelError::Indeterminate)?;
        if record.cancelled {
            return Err(NeuronModelError::Rejected);
        }
        record.receipt.ok_or(NeuronModelError::Indeterminate)
    }
}

/// Cold readback needs only the original control owner, not a worker, current
/// lease, or clock. A late success remains available for Cell's costed abstention.
pub struct NeuronFeatureControlReadbackV1<'a> {
    control: &'a DurableInferenceControl,
    principal_id: &'a StableId,
}

impl<'a> NeuronFeatureControlReadbackV1<'a> {
    pub fn new(control: &'a DurableInferenceControl, principal_id: &'a StableId) -> Self {
        Self { control, principal_id }
    }
}

impl CellInferenceReadbackPortV1 for NeuronFeatureControlReadbackV1<'_> {
    fn read_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        Ok(read_record(self.control, self.principal_id, request)?
            .and_then(|record| record.receipt.clone()))
    }
}

fn read_record<'a>(
    control: &'a DurableInferenceControl,
    principal_id: &StableId,
    request: &NeuronFeatureRequestV1,
) -> Result<Option<&'a NeuronFeatureRecordV1>, NeuronModelError> {
    neuron_feature_request_digest_v1(request).map_err(|_| NeuronModelError::Rejected)?;
    let record = control.neuron_feature_record(request.request_id.as_str()).map_err(control_error)?;
    if let Some(base) = control.get(request.request_id.as_str()) {
        if base.request.principal_id != principal_id.as_str() {
            return Err(NeuronModelError::Rejected);
        }
        // A later legacy owner outcome cannot be overwritten by an earlier
        // physical success. Keep its stored usage available for reconciliation.
        match base.state {
            RequestState::Pending | RequestState::Reserved | RequestState::Assigned
            | RequestState::Completed => {}
            RequestState::Cancelling | RequestState::Cancelled | RequestState::Failed =>
                return Err(NeuronModelError::Rejected),
            RequestState::Indeterminate => return Err(NeuronModelError::Indeterminate),
        }
    }
    if let Some(record) = record {
        if record.request != *request || record.cancelled {
            return Err(NeuronModelError::Rejected);
        }
        if let Some(receipt) = &record.receipt {
            verify_neuron_feature_receipt_v1(request, receipt).map_err(|_| NeuronModelError::Rejected)?;
            if receipt.runtime_tuple != record.runtime_tuple {
                return Err(NeuronModelError::Rejected);
            }
        }
    }
    Ok(record)
}

fn control_error(error: ControlError) -> NeuronModelError {
    match error {
        ControlError::Io(_) | ControlError::WriterUnavailable | ControlError::CorruptJournal(_) =>
            NeuronModelError::Indeterminate,
        ControlError::InvalidIdentity(_) | ControlError::InvalidDigest(_) | ControlError::InvalidTime
        | ControlError::InvalidTokens | ControlError::CapacityExceeded | ControlError::RequestNotFound
        | ControlError::Conflict | ControlError::InvalidTransition | ControlError::StaleRevision
        | ControlError::ReservationMismatch | ControlError::AssignmentMismatch | ControlError::UsageExceeded
        | ControlError::TerminalObservationMissing | ControlError::ArithmeticOverflow => NeuronModelError::Rejected,
    }
}

fn worker_error(error: WorkerError) -> NeuronModelError {
    match error {
        WorkerError::DriverFailure(_) | WorkerError::IndeterminateLifecycle => NeuronModelError::Indeterminate,
        WorkerError::ModelNotLoaded => NeuronModelError::Unavailable,
        WorkerError::InvalidIdentity(_) | WorkerError::InvalidDigest(_) | WorkerError::InvalidManifest
        | WorkerError::InvalidGrant | WorkerError::GrantExpired | WorkerError::GrantRevoked
        | WorkerError::ModelCapacity | WorkerError::RequestCapacity | WorkerError::ModelAlreadyLoaded
        | WorkerError::ModelMismatch | WorkerError::PayloadMismatch | WorkerError::TokenLimit
        | WorkerError::DeadlineExpired | WorkerError::ActiveRequests | WorkerError::MissingTerminalOutput
        | WorkerError::ArithmeticOverflow | WorkerError::FeatureLimit | WorkerError::FeatureOutputMismatch
        | WorkerError::FeatureContract => NeuronModelError::Rejected,
    }
}

#[cfg(test)]
#[path = "neuron_feature_control_tests.rs"]
mod tests;
