//! Explicit CPU observations for the existing begin/evaluate/finish boundary.
//! Request validation before begin, output construction after finish, and the
//! enclosing owner/worker are outside this allocation window. No grants here.

use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

use codex_hepta_infer_core::NeuronFeatureRequestViewV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::neuron_feature_request_view_digest_v1;
use codex_hepta_neuron::CellDefinitionV1;
use codex_hepta_neuron::CellReadoutHostObservationV1;
use codex_hepta_neuron::CellReadoutHostObserverV1;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::NeuronRuntimeConfigV1;
use codex_hepta_types::Digest32;

use super::cell_cpu_host::CpuRssSampleV1;
use super::cell_cpu_host::LinuxCpuReadoutHostV1;
use super::cell_cpu_host::read_rss;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CpuReadoutObservationErrorV1 {
    UnsupportedPlatform,
    ExecutableUnavailable,
    HostIdentityUnavailable,
    RssUnavailable,
    ClockUnavailable,
    CounterUnavailable,
    CounterIdentityMismatch,
    CounterDecreased,
    CounterOverflow,
    RuntimeMismatch,
    RequestMismatch,
    OverlappingWindow,
    NoActiveWindow,
    Poisoned,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CpuAllocationSnapshotV1 {
    pub process_id: u32,
    pub counter_epoch: Digest32,
    pub successful_requested_bytes: u64,
    pub overflowed: bool,
}

/// Application-owned, process-wide Rust GlobalAlloc instrumentation. Count only
/// successful alloc/alloc_zeroed sizes and successful realloc new_size, with a
/// monotone saturating total and an independent permanent overflow flag. Keep
/// the host process identity as epoch. Snapshot must not allocate or reset the
/// counter, and must conservatively report concurrent overflow. This trusted
/// host contract is not independent authentication of arbitrary implementations.
pub trait CpuAllocationCounterV1 {
    fn snapshot(&self) -> Result<CpuAllocationSnapshotV1, CpuReadoutObservationErrorV1>;
}

/// Bounded diagnostic readback, not a durable execution or authority ledger.
/// Failed sampling remains an error; absent finish fields mean no window ran.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CpuReadoutMeasurementV1 {
    pub host: LinuxCpuReadoutHostV1,
    pub definition_digest: Digest32,
    pub request_digest: Digest32,
    pub rss_before: Result<CpuRssSampleV1, CpuReadoutObservationErrorV1>,
    pub counter_before: Result<CpuAllocationSnapshotV1, CpuReadoutObservationErrorV1>,
    pub rss_after: Option<Result<CpuRssSampleV1, CpuReadoutObservationErrorV1>>,
    pub counter_after: Option<Result<CpuAllocationSnapshotV1, CpuReadoutObservationErrorV1>>,
    pub allocation_window_micros: Option<Result<u64, CpuReadoutObservationErrorV1>>,
    pub outcome: Result<CellReadoutHostObservationV1, CpuReadoutObservationErrorV1>,
}

#[derive(Clone)]
pub struct CpuReadoutReadbackV1(Arc<Mutex<Option<CpuReadoutMeasurementV1>>>);

impl CpuReadoutReadbackV1 {
    /// Empty while a window is in flight. Cloning this record is outside the
    /// measured window and confers no authorization or recovery authority.
    pub fn latest(&self) -> Result<Option<CpuReadoutMeasurementV1>, CpuReadoutObservationErrorV1> {
        self.0
            .lock()
            .map(|value| value.clone())
            .map_err(|_| CpuReadoutObservationErrorV1::Poisoned)
    }
}

struct Window {
    request: NeuronModelRequestV1,
    measurement: CpuReadoutMeasurementV1,
    began: Instant,
    failure: Option<CpuReadoutObservationErrorV1>,
}

/// Only the existing synchronous pure-Rust diagonal Q24 path is qualified by
/// this profile. RSS is max(two samples), not peak or per-model memory; the
/// allocation sum excludes stack, borrowed/preallocated storage, FFI/mmap and
/// allocator overhead, and includes concurrent Rust allocation by other threads.
/// Sampling or established-window failure poisons this observer. An invalid
/// request before sampling, or finish without begin, simply refuses that call.
pub struct LinuxCpuReadoutObserverV1<C: CpuAllocationCounterV1> {
    host: LinuxCpuReadoutHostV1,
    runtime: NeuronRuntimeConfigV1,
    definition_digest: Digest32,
    counter: C,
    last_counter: Option<u64>,
    active: Option<Window>,
    poisoned: bool,
    readback: CpuReadoutReadbackV1,
}

impl<C: CpuAllocationCounterV1> LinuxCpuReadoutObserverV1<C> {
    /// Bind an explicit measurement profile. The original model port separately
    /// validates canonical artifact bytes, dimensions and reconstruction manifest.
    pub fn new(
        host: LinuxCpuReadoutHostV1,
        definition: &CellDefinitionV1,
        counter: C,
    ) -> Result<(Self, CpuReadoutReadbackV1), CpuReadoutObservationErrorV1> {
        let definition_digest = definition
            .semantic_digest()
            .map_err(|_| CpuReadoutObservationErrorV1::RuntimeMismatch)?;
        let runtime = &definition.runtime;
        if runtime.runtime_digest != host.runtime_digest()
            || runtime.device_digest != host.device_digest()
            || runtime.quantization_digest != LinuxCpuReadoutHostV1::quantization_digest()
            || std::process::id() != host.process_id
        {
            return Err(CpuReadoutObservationErrorV1::RuntimeMismatch);
        }
        let readback = CpuReadoutReadbackV1(Arc::new(Mutex::new(None)));
        Ok((
            Self {
                host,
                runtime: runtime.clone(),
                definition_digest,
                counter,
                last_counter: None,
                active: None,
                poisoned: false,
                readback: readback.clone(),
            },
            readback,
        ))
    }

    fn validate_counter(
        &self,
        snapshot: CpuAllocationSnapshotV1,
    ) -> Result<(), CpuReadoutObservationErrorV1> {
        if std::process::id() != self.host.process_id
            || snapshot.process_id != self.host.process_id
            || snapshot.counter_epoch != self.host.process_identity
        {
            return Err(CpuReadoutObservationErrorV1::CounterIdentityMismatch);
        }
        if snapshot.overflowed {
            return Err(CpuReadoutObservationErrorV1::CounterOverflow);
        }
        if self
            .last_counter
            .is_some_and(|last| snapshot.successful_requested_bytes < last)
        {
            return Err(CpuReadoutObservationErrorV1::CounterDecreased);
        }
        Ok(())
    }

    fn publish(
        &mut self,
        measurement: CpuReadoutMeasurementV1,
    ) -> Result<CellReadoutHostObservationV1, NeuronModelError> {
        let outcome = measurement.outcome.clone();
        self.poisoned |= outcome.is_err();
        let mut slot = self
            .readback
            .0
            .lock()
            .map_err(|_| NeuronModelError::Unavailable)?;
        *slot = Some(measurement);
        outcome.map_err(|_| NeuronModelError::Rejected)
    }
}

impl<C: CpuAllocationCounterV1> CellReadoutHostObserverV1 for LinuxCpuReadoutObserverV1<C> {
    fn begin(&mut self, request: &NeuronModelRequestV1) -> Result<(), NeuronModelError> {
        if let Some(window) = &mut self.active {
            window.failure = Some(CpuReadoutObservationErrorV1::OverlappingWindow);
            return Err(NeuronModelError::Rejected);
        }
        if self.poisoned {
            return Err(NeuronModelError::Rejected);
        }
        *self
            .readback
            .0
            .lock()
            .map_err(|_| NeuronModelError::Unavailable)? = None;
        let r = &self.runtime;
        if request.config_id != r.config_id
            || request.model_id != r.model_id
            || request.generation != r.generation
            || request.encoder_digest != r.encoder_digest
            || request.head_digest != r.head_digest
            || request.weights_digest != r.weights_digest
            || request.feature_vector_q24.len() != r.input_feature_dimension
            || request.expected_output_width != r.state_width
        {
            return Err(NeuronModelError::Rejected);
        }
        let feature_digest = neuron_feature_request_view_digest_v1(&NeuronFeatureRequestViewV1 {
            request_id: &request.request_id,
            generation: request.generation,
            model_id: &request.model_id,
            encoder_digest: request.encoder_digest,
            head_digest: request.head_digest,
            weights_digest: request.weights_digest,
            input_digest: request.input_digest,
            feature_vector_q24: &request.feature_vector_q24,
            expected_output_width: request.expected_output_width,
        })
        .map_err(|_| NeuronModelError::Rejected)?;
        let request_digest = Digest32::of_parts(&[
            b"hepta.cell.cpu.measurement.request.v1\0",
            self.definition_digest.as_array(),
            feature_digest.as_array(),
        ]);
        let owned_request = request.clone();
        let rss_before = read_rss();
        let began = Instant::now();
        let counter_before = self.counter.snapshot();
        let ready = rss_before
            .as_ref()
            .map(|_| ())
            .map_err(|e| *e)
            .and(counter_before.and_then(|value| self.validate_counter(value)));
        let measurement = CpuReadoutMeasurementV1 {
            host: self.host.clone(),
            definition_digest: self.definition_digest,
            request_digest,
            rss_before,
            counter_before,
            rss_after: None,
            counter_after: None,
            allocation_window_micros: None,
            outcome: Err(CpuReadoutObservationErrorV1::NoActiveWindow),
        };
        if let Err(error) = ready {
            self.publish(CpuReadoutMeasurementV1 {
                outcome: Err(error),
                ..measurement
            })?;
            return Err(NeuronModelError::Rejected);
        }
        self.active = Some(Window {
            request: owned_request,
            measurement,
            began,
            failure: None,
        });
        Ok(())
    }

    fn finish(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<CellReadoutHostObservationV1, NeuronModelError> {
        let mut window = self.active.take().ok_or(NeuronModelError::Rejected)?;
        let counter_after = self.counter.snapshot();
        let elapsed = u64::try_from(window.began.elapsed().as_micros())
            .map_err(|_| CpuReadoutObservationErrorV1::ClockUnavailable);
        let rss_after = read_rss();
        let result = (|| {
            if let Some(error) = window.failure {
                return Err(error);
            }
            if window.request != *request {
                return Err(CpuReadoutObservationErrorV1::RequestMismatch);
            }
            elapsed?;
            let before = window.measurement.counter_before?;
            let after = counter_after?;
            self.validate_counter(after)?;
            let allocated = after
                .successful_requested_bytes
                .checked_sub(before.successful_requested_bytes)
                .ok_or(CpuReadoutObservationErrorV1::CounterDecreased)?;
            let resident = window
                .measurement
                .rss_before
                .as_ref()
                .map_err(|e| *e)?
                .bytes
                .max(rss_after.as_ref().map_err(|e| *e)?.bytes);
            let r = &self.runtime;
            Ok(CellReadoutHostObservationV1 {
                runtime_tuple: NeuronModelRuntimeTupleV1 {
                    model_id: r.model_id.clone(),
                    model_manifest_digest: r.model_manifest_digest,
                    weights_digest: r.weights_digest,
                    tokenizer_digest: r.tokenizer_digest,
                    preprocessor_digest: r.preprocessor_digest,
                    quantization_digest: r.quantization_digest,
                    runtime_digest: self.host.runtime_digest(),
                    device_digest: self.host.device_digest(),
                },
                resident_bytes: resident,
                transient_allocation_bytes: allocated,
                queue_age_micros: 0,
            })
        })();
        window.measurement.counter_after = Some(counter_after);
        window.measurement.rss_after = Some(rss_after);
        window.measurement.allocation_window_micros = Some(elapsed);
        if result.is_ok() {
            self.last_counter = counter_after
                .ok()
                .map(|value| value.successful_requested_bytes);
        }
        window.measurement.outcome = result;
        self.publish(window.measurement)
    }
}
