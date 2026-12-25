#![forbid(unsafe_code)]

use std::collections::BTreeMap;
use std::error::Error as StdError;
use std::fmt;
use std::str::FromStr;

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::NeuronFeatureTerminalStatusV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub use crate::model_manifest::ModelManifest;

#[path = "model_memory_accounting.rs"]
mod memory_accounting;
pub use memory_accounting::ModelMemoryAccounting;

const MAX_MODELS: usize = 8;
const MAX_ACTIVE_REQUESTS: usize = 256;
const MAX_TOKENS: u32 = 1_000_000;
const MAX_NEURON_FEATURES: usize = 512;
const Q24_STATE_LIMIT: i64 = 8 * (1_i64 << 24);

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResourceGrant {
    pub grant_id: String,
    pub authority_epoch: u64,
    pub generation: u64,
    pub expires_at_ms: u64,
    pub revoked: bool,
    pub maximum_models: usize,
    pub maximum_active_requests: usize,
    pub maximum_memory_bytes: u64,
    pub semantic_digest: String,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WorkerRequest {
    pub request_id: String,
    pub reservation_id: String,
    pub model_digest: String,
    pub payload_digest: String,
    pub maximum_tokens: u32,
    pub deadline_ms: u64,
    pub lease_payload_digest: String,
    pub reservation_model_digest: String,
    pub reservation_maximum_tokens: u32,
    pub cancelled: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverModelHandle {
    pub opaque_id: String,
    pub observed_memory_bytes: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverRunObservation {
    pub terminal_observed: bool,
    pub succeeded: bool,
    pub output_digest: Option<String>,
    pub consumed_tokens: u32,
    pub observed_memory_bytes: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ModelLoadObservation {
    pub model_id: String,
    pub worker_generation: u64,
    pub handle_id: String,
    pub observed_memory_bytes: u64,
    pub terminal_observed: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ExecutionStatus {
    Succeeded,
    Failed,
    Cancelled,
    Indeterminate,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct InferenceExecutionObservation {
    pub request_id: String,
    pub reservation_id: String,
    pub worker_generation: u64,
    pub model_digest: String,
    pub payload_digest: String,
    pub status: ExecutionStatus,
    pub output_digest: Option<String>,
    pub consumed_tokens: u32,
    pub observed_memory_bytes: u64,
    pub terminal_observed: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ModelUnloadObservation {
    pub model_id: String,
    pub worker_generation: u64,
    pub terminal_observed: bool,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum Error {
    InvalidIdentity(&'static str),
    InvalidDigest(&'static str),
    InvalidManifest,
    InvalidGrant,
    GrantExpired,
    GrantRevoked,
    ModelCapacity,
    RequestCapacity,
    ModelAlreadyLoaded,
    ModelNotLoaded,
    IndeterminateLifecycle,
    ModelMismatch,
    PayloadMismatch,
    TokenLimit,
    DeadlineExpired,
    ActiveRequests,
    DriverFailure(String),
    MissingTerminalOutput,
    ArithmeticOverflow,
    FeatureLimit,
    FeatureOutputMismatch,
    FeatureContract,
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for Error {}

pub trait ModelDriver {
    /// Declare the scope of load-time memory observations. The worker freezes
    /// this choice at construction; existing drivers retain per-model charging.
    fn memory_accounting(&self) -> ModelMemoryAccounting {
        ModelMemoryAccounting::PerModel
    }

    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error>;
    fn run(
        &mut self,
        handle: &DriverModelHandle,
        request: &WorkerRequest,
    ) -> Result<DriverRunObservation, Error>;
    fn unload(&mut self, handle: DriverModelHandle) -> Result<(), Error>;
}

#[derive(Debug)]
struct LoadedModel {
    manifest: ModelManifest,
    handle: DriverModelHandle,
    active_requests: usize,
}

#[derive(Debug)]
pub struct InferenceWorker<D: ModelDriver> {
    worker_id: String,
    generation: u64,
    grant: ResourceGrant,
    memory_accounting: ModelMemoryAccounting,
    driver: D,
    poisoned: bool,
    models: BTreeMap<String, LoadedModel>,
    active_requests: BTreeMap<String, String>,
}

impl<D: ModelDriver> InferenceWorker<D> {
    pub fn new(
        now_ms: u64,
        worker_id: String,
        generation: u64,
        grant: ResourceGrant,
        driver: D,
    ) -> Result<Self, Error> {
        validate_identity(&worker_id, "worker")?;
        validate_grant(now_ms, &grant)?;
        if generation == 0 || generation != grant.generation {
            return Err(Error::InvalidGrant);
        }
        let memory_accounting = driver.memory_accounting();
        Ok(Self {
            worker_id,
            generation,
            grant,
            memory_accounting,
            driver,
            poisoned: false,
            models: BTreeMap::new(),
            active_requests: BTreeMap::new(),
        })
    }

    pub fn worker_id(&self) -> &str {
        &self.worker_id
    }

    pub fn load_model(
        &mut self,
        now_ms: u64,
        manifest: ModelManifest,
    ) -> Result<ModelLoadObservation, Error> {
        self.validate_current_grant(now_ms)?;
        validate_manifest(&manifest)?;
        if self.models.contains_key(&manifest.model_id) {
            return Err(Error::ModelAlreadyLoaded);
        }
        let model_limit = self.grant.maximum_models.min(MAX_MODELS);
        if self.models.len() >= model_limit {
            return Err(Error::ModelCapacity);
        }
        // A failed load can leave physical device state without a validated
        // handle. Only a reconciled or new generation may try again.
        let handle = self
            .driver
            .load(&manifest)
            .inspect_err(|_| self.poisoned = true)?;
        if let Err(error) = validate_identity(&handle.opaque_id, "model handle") {
            if self.driver.unload(handle).is_err() {
                self.poisoned = true;
                return Err(Error::IndeterminateLifecycle);
            }
            return Err(error);
        }
        // Per-model drivers retain checked aggregation across every handle.
        // A shared driver reports the entire current worker total in its new
        // handle; adding prior snapshots would charge the same encoder twice.
        let total_after_load = match self.memory_accounting {
            ModelMemoryAccounting::PerModel => self
                .models
                .values()
                .try_fold(0_u64, |total, loaded| {
                    total.checked_add(loaded.handle.observed_memory_bytes)
                })
                .and_then(|total| total.checked_add(handle.observed_memory_bytes)),
            ModelMemoryAccounting::WorkerWide => Some(handle.observed_memory_bytes),
        };
        if !matches!(total_after_load, Some(total) if total <= self.grant.maximum_memory_bytes) {
            if self.driver.unload(handle).is_err() {
                self.poisoned = true;
                return Err(Error::IndeterminateLifecycle);
            }
            return Err(Error::ModelCapacity);
        }
        let observation = ModelLoadObservation {
            model_id: manifest.model_id.clone(),
            worker_generation: self.generation,
            handle_id: handle.opaque_id.clone(),
            observed_memory_bytes: handle.observed_memory_bytes,
            terminal_observed: true,
        };
        self.models.insert(
            manifest.model_id.clone(),
            LoadedModel {
                manifest,
                handle,
                active_requests: 0,
            },
        );
        Ok(observation)
    }

    pub fn run(
        &mut self,
        now_ms: u64,
        model_id: &str,
        request: WorkerRequest,
    ) -> Result<InferenceExecutionObservation, Error> {
        self.validate_current_grant(now_ms)?;
        validate_identity(model_id, "model")?;
        validate_request(now_ms, &request)?;
        if self.active_requests.contains_key(&request.request_id) {
            return Err(Error::RequestCapacity);
        }
        let request_limit = self.grant.maximum_active_requests.min(MAX_ACTIVE_REQUESTS);
        if self.active_requests.len() >= request_limit {
            return Err(Error::RequestCapacity);
        }
        let loaded = self.models.get_mut(model_id).ok_or(Error::ModelNotLoaded)?;
        if request.model_digest != loaded.manifest.model_digest
            || request.reservation_model_digest != loaded.manifest.model_digest
        {
            return Err(Error::ModelMismatch);
        }
        if request.maximum_tokens > loaded.manifest.maximum_tokens
            || request.maximum_tokens > request.reservation_maximum_tokens
        {
            return Err(Error::TokenLimit);
        }
        if request.payload_digest != request.lease_payload_digest {
            return Err(Error::PayloadMismatch);
        }
        if request.cancelled {
            return Ok(InferenceExecutionObservation {
                request_id: request.request_id,
                reservation_id: request.reservation_id,
                worker_generation: self.generation,
                model_digest: request.model_digest,
                payload_digest: request.payload_digest,
                status: ExecutionStatus::Cancelled,
                output_digest: None,
                consumed_tokens: 0,
                observed_memory_bytes: loaded.handle.observed_memory_bytes,
                terminal_observed: true,
            });
        }

        loaded.active_requests = loaded
            .active_requests
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        self.active_requests
            .insert(request.request_id.clone(), model_id.to_string());
        let observed = self.driver.run(&loaded.handle, &request);
        self.active_requests.remove(&request.request_id);
        loaded.active_requests = loaded.active_requests.saturating_sub(1);
        // Releasing the request slot does not prove that physical dispatch did
        // not occur. Fence the generation when its outcome cannot be trusted.
        let observed = observed.inspect_err(|_| self.poisoned = true)?;
        if observed.consumed_tokens > request.maximum_tokens
            || observed.consumed_tokens > request.reservation_maximum_tokens
        {
            self.poisoned = true;
            return Err(Error::TokenLimit);
        }
        if observed.observed_memory_bytes > self.grant.maximum_memory_bytes {
            self.poisoned = true;
            return Err(Error::ModelCapacity);
        }
        let (status, output_digest, terminal_observed) = if !observed.terminal_observed {
            self.poisoned = true;
            (ExecutionStatus::Indeterminate, None, false)
        } else if observed.succeeded {
            let output = observed
                .output_digest
                .as_ref()
                .ok_or(Error::MissingTerminalOutput)
                .inspect_err(|_| self.poisoned = true)?;
            validate_digest(output, "output").inspect_err(|_| self.poisoned = true)?;
            (ExecutionStatus::Succeeded, observed.output_digest, true)
        } else {
            if let Some(output) = &observed.output_digest {
                validate_digest(output, "output").inspect_err(|_| self.poisoned = true)?;
            }
            (ExecutionStatus::Failed, observed.output_digest, true)
        };
        Ok(InferenceExecutionObservation {
            request_id: request.request_id,
            reservation_id: request.reservation_id,
            worker_generation: self.generation,
            model_digest: request.model_digest,
            payload_digest: request.payload_digest,
            status,
            output_digest,
            consumed_tokens: observed.consumed_tokens,
            observed_memory_bytes: observed.observed_memory_bytes,
            terminal_observed,
        })
    }

    pub fn unload_model(
        &mut self,
        now_ms: u64,
        model_id: &str,
    ) -> Result<ModelUnloadObservation, Error> {
        self.validate_current_grant(now_ms)?;
        validate_identity(model_id, "model")?;
        let loaded = self.models.get(model_id).ok_or(Error::ModelNotLoaded)?;
        if loaded.active_requests != 0 {
            return Err(Error::ActiveRequests);
        }
        let loaded = self.models.remove(model_id).ok_or(Error::ModelNotLoaded)?;
        if self.driver.unload(loaded.handle).is_err() {
            // Physical unload may have occurred despite the error. Forbid any
            // further use of this worker until its owner reconciles/restarts.
            self.poisoned = true;
            return Err(Error::IndeterminateLifecycle);
        }
        Ok(ModelUnloadObservation {
            model_id: model_id.to_string(),
            worker_generation: self.generation,
            terminal_observed: true,
        })
    }

    fn validate_current_grant(&self, now_ms: u64) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::IndeterminateLifecycle);
        }
        validate_grant(now_ms, &self.grant)
    }
}

fn validate_manifest(value: &ModelManifest) -> Result<(), Error> {
    validate_identity(&value.model_id, "model")?;
    for (digest, field) in [
        (&value.model_digest, "model"),
        (&value.weights_digest, "weights"),
        (&value.tokenizer_digest, "tokenizer"),
        (&value.preprocessor_digest, "preprocessor"),
        (&value.normalizer_digest, "normalizer"),
        (&value.quantization_digest, "quantization"),
        (&value.runtime_digest, "runtime"),
        (&value.device_digest, "device"),
    ] {
        validate_digest(digest, field)?;
    }
    if value.maximum_tokens == 0 || value.maximum_tokens > MAX_TOKENS {
        return Err(Error::InvalidManifest);
    }
    Ok(())
}

fn validate_grant(now_ms: u64, value: &ResourceGrant) -> Result<(), Error> {
    validate_identity(&value.grant_id, "grant")?;
    validate_digest(&value.semantic_digest, "grant semantic")?;
    if value.revoked {
        return Err(Error::GrantRevoked);
    }
    if value.authority_epoch == 0
        || value.generation == 0
        || value.maximum_models == 0
        || value.maximum_active_requests == 0
        || value.maximum_memory_bytes == 0
    {
        return Err(Error::InvalidGrant);
    }
    if now_ms >= value.expires_at_ms {
        return Err(Error::GrantExpired);
    }
    Ok(())
}

fn validate_request(now_ms: u64, value: &WorkerRequest) -> Result<(), Error> {
    validate_identity(&value.request_id, "request")?;
    validate_identity(&value.reservation_id, "reservation")?;
    validate_digest(&value.model_digest, "model")?;
    validate_digest(&value.payload_digest, "payload")?;
    validate_digest(&value.lease_payload_digest, "lease payload")?;
    validate_digest(&value.reservation_model_digest, "reservation model")?;
    if value.maximum_tokens == 0
        || value.maximum_tokens > MAX_TOKENS
        || value.reservation_maximum_tokens == 0
        || value.reservation_maximum_tokens > MAX_TOKENS
    {
        return Err(Error::TokenLimit);
    }
    if now_ms >= value.deadline_ms {
        return Err(Error::DeadlineExpired);
    }
    Ok(())
}

fn validate_identity(value: &str, field: &'static str) -> Result<(), Error> {
    if value.is_empty()
        || value.len() > 128
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
    {
        return Err(Error::InvalidIdentity(field));
    }
    Ok(())
}

fn validate_digest(value: &str, field: &'static str) -> Result<(), Error> {
    if value.len() != 64
        || value.bytes().all(|byte| byte == b'0')
        || !value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    {
        return Err(Error::InvalidDigest(field));
    }
    Ok(())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureRequest {
    pub authorization: WorkerRequest,
    pub encoder_digest: String,
    pub head_digest: String,
    pub weights_digest: String,
    pub input_digest: String,
    pub feature_vector_q24: Vec<i64>,
    pub expected_output_width: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverNeuronFeatureObservation {
    pub terminal_observed: bool,
    pub succeeded: bool,
    pub encoder_digest: String,
    pub head_digest: String,
    pub drive_q24: Vec<i64>,
    pub prediction_q24: Vec<i64>,
    pub observed_memory_bytes: u64,
    /// For a native Cell batch this report must cover at least the logical
    /// Q24 input and both output buffers of this row. Shared physical inputs
    /// are charged only once by the cohort admission floor. Extra scratch
    /// is conservatively additive across rows; this is not measured peak RSS.
    pub transient_allocation_bytes: u64,
    pub queue_age_micros: u64,
    pub latency_micros: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureExecutionObservation {
    pub request_id: String,
    pub reservation_id: String,
    pub worker_generation: u64,
    pub manifest: ModelManifest,
    pub encoder_digest: String,
    pub head_digest: String,
    pub input_digest: String,
    pub status: ExecutionStatus,
    pub drive_q24: Vec<i64>,
    pub prediction_q24: Vec<i64>,
    pub observed_memory_bytes: u64,
    pub transient_allocation_bytes: u64,
    pub queue_age_micros: u64,
    pub latency_micros: u64,
    pub terminal_observed: bool,
}

/// Executes the frozen encoder/head feature path for an already loaded model.
/// The driver must report the actual encoder/head identities and resource
/// measurements observed for this invocation.
pub trait NeuronFeatureDriver: ModelDriver {
    fn run_neuron_features(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error>;
}

/// Fail closed when a backend reports disjoint resident and transient Q24
/// allocations above its resource grant. The backend's reported numbers are
/// not an independently measured peak RSS or a production qualification.
fn neuron_feature_memory_within_grant(
    observed: &DriverNeuronFeatureObservation,
    maximum_memory_bytes: u64,
) -> bool {
    observed
        .observed_memory_bytes
        .checked_add(observed.transient_allocation_bytes)
        .is_some_and(|total| total <= maximum_memory_bytes)
}

/// Conservative reported *cohort* envelope, not actual peak RSS.
///
/// The admission floor already counts every physical input allocation (one
/// shared Arc for V2) and all simultaneously retained output vectors. Each
/// row's transient report MUST include those logical input/output bytes,
/// so subtract the row's input+output floor before charging its additional
/// scratch to the cohort. This avoids multiplying a shared Arc by Cell count.
/// Charge a higher reported selected-model resident peak above the loaded
/// model's baseline; keep other loaded models in the pre-dispatch floor.
/// Backend telemetry is not independently attested production metering.
#[cfg(test)]
fn neuron_batch_reported_memory_within_grant<'a>(
    observations: impl IntoIterator<Item = &'a DriverNeuronFeatureObservation>,
    pre_dispatch_floor_bytes: u64,
    selected_loaded_memory_bytes: u64,
    input_width: usize,
    output_width: usize,
    maximum_memory_bytes: u64,
) -> bool {
    let Some(row_floor_bytes) = output_width
        .checked_mul(2)
        .and_then(|outputs| input_width.checked_add(outputs))
        .and_then(|elements| elements.checked_mul(std::mem::size_of::<i64>()))
        .and_then(|bytes| u64::try_from(bytes).ok())
    else {
        return false;
    };
    let mut peak_reported_resident_bytes = selected_loaded_memory_bytes;
    let mut additional_transient_bytes = 0_u64;
    let mut observed_any = false;
    for item in observations {
        observed_any = true;
        peak_reported_resident_bytes = peak_reported_resident_bytes.max(item.observed_memory_bytes);
        // A driver reporting scratch-only bytes or an impossible Q24 floor
        // cannot silently understate the physical cohort. Such telemetry
        // must be corrected or rejected before returning a success.
        let Some(extra) = item.transient_allocation_bytes.checked_sub(row_floor_bytes) else {
            return false;
        };
        let Some(total) = additional_transient_bytes.checked_add(extra) else {
            return false;
        };
        additional_transient_bytes = total;
    }
    observed_any
        && pre_dispatch_floor_bytes
            .checked_add(peak_reported_resident_bytes - selected_loaded_memory_bytes)
            .and_then(|bytes| bytes.checked_add(additional_transient_bytes))
            .is_some_and(|bytes| bytes <= maximum_memory_bytes)
}

impl<D: ModelDriver + NeuronFeatureDriver> InferenceWorker<D> {
    pub fn run_neuron_features(
        &mut self,
        now_ms: u64,
        model_id: &str,
        request: NeuronFeatureRequest,
    ) -> Result<NeuronFeatureExecutionObservation, Error> {
        self.run_neuron_features_borrowed(now_ms, model_id, &request)
    }

    fn run_neuron_features_borrowed(
        &mut self,
        now_ms: u64,
        model_id: &str,
        request: &NeuronFeatureRequest,
    ) -> Result<NeuronFeatureExecutionObservation, Error> {
        self.validate_current_grant(now_ms)?;
        validate_identity(model_id, "model")?;
        validate_request(now_ms, &request.authorization)?;
        validate_neuron_feature_request(request)?;
        if self
            .active_requests
            .contains_key(&request.authorization.request_id)
        {
            return Err(Error::RequestCapacity);
        }
        let request_limit = self.grant.maximum_active_requests.min(MAX_ACTIVE_REQUESTS);
        if self.active_requests.len() >= request_limit {
            return Err(Error::RequestCapacity);
        }
        let loaded = self.models.get_mut(model_id).ok_or(Error::ModelNotLoaded)?;
        if request.authorization.model_digest != loaded.manifest.model_digest
            || request.authorization.reservation_model_digest != loaded.manifest.model_digest
            || request.weights_digest != loaded.manifest.weights_digest
        {
            return Err(Error::ModelMismatch);
        }
        if request.authorization.maximum_tokens > loaded.manifest.maximum_tokens
            || request.authorization.maximum_tokens
                > request.authorization.reservation_maximum_tokens
        {
            return Err(Error::TokenLimit);
        }
        let payload_digest = canonical_neuron_feature_payload_digest(request);
        if request.authorization.payload_digest != payload_digest
            || request.authorization.lease_payload_digest != payload_digest
        {
            return Err(Error::PayloadMismatch);
        }
        if request.authorization.cancelled {
            return Ok(NeuronFeatureExecutionObservation {
                request_id: request.authorization.request_id.clone(),
                reservation_id: request.authorization.reservation_id.clone(),
                worker_generation: self.generation,
                manifest: loaded.manifest.clone(),
                encoder_digest: request.encoder_digest.clone(),
                head_digest: request.head_digest.clone(),
                input_digest: request.input_digest.clone(),
                status: ExecutionStatus::Cancelled,
                drive_q24: Vec::new(),
                prediction_q24: Vec::new(),
                observed_memory_bytes: loaded.handle.observed_memory_bytes,
                transient_allocation_bytes: 0,
                queue_age_micros: 0,
                latency_micros: 0,
                terminal_observed: true,
            });
        }

        loaded.active_requests = loaded
            .active_requests
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        self.active_requests.insert(
            request.authorization.request_id.clone(),
            model_id.to_string(),
        );
        let observed = self.driver.run_neuron_features(&loaded.handle, request);
        self.active_requests
            .remove(&request.authorization.request_id);
        loaded.active_requests = loaded.active_requests.saturating_sub(1);
        // A post-dispatch error cannot prove that the backend never ran.
        // Fence this generation until the owning control lane reconciles it.
        let observed = match observed {
            Ok(observed) => observed,
            Err(error) => {
                self.poisoned = true;
                return Err(error);
            }
        };
        if !neuron_feature_memory_within_grant(&observed, self.grant.maximum_memory_bytes) {
            self.poisoned = true;
            return Err(Error::ModelCapacity);
        }
        if observed.encoder_digest != request.encoder_digest
            || observed.head_digest != request.head_digest
        {
            self.poisoned = true;
            return Err(Error::FeatureOutputMismatch);
        }
        let status = if !observed.terminal_observed {
            self.poisoned = true;
            ExecutionStatus::Indeterminate
        } else if observed.succeeded {
            if let Err(error) = validate_neuron_feature_output(request, &observed) {
                self.poisoned = true;
                return Err(error);
            }
            ExecutionStatus::Succeeded
        } else {
            ExecutionStatus::Failed
        };
        if status != ExecutionStatus::Succeeded
            && (!observed.drive_q24.is_empty() || !observed.prediction_q24.is_empty())
        {
            self.poisoned = true;
            return Err(Error::FeatureOutputMismatch);
        }
        Ok(NeuronFeatureExecutionObservation {
            request_id: request.authorization.request_id.clone(),
            reservation_id: request.authorization.reservation_id.clone(),
            worker_generation: self.generation,
            manifest: loaded.manifest.clone(),
            encoder_digest: observed.encoder_digest,
            head_digest: observed.head_digest,
            input_digest: request.input_digest.clone(),
            status,
            drive_q24: observed.drive_q24,
            prediction_q24: observed.prediction_q24,
            observed_memory_bytes: observed.observed_memory_bytes,
            transient_allocation_bytes: observed.transient_allocation_bytes,
            queue_age_micros: observed.queue_age_micros,
            latency_micros: observed.latency_micros,
            terminal_observed: observed.terminal_observed,
        })
    }
}

impl<D: ModelDriver + NeuronFeatureDriver> InferenceWorker<D> {
    /// Execute the worker path and project the observed result into the
    /// inference-control-owned typed receipt.
    pub fn run_neuron_features_receipt(
        &mut self,
        now_ms: u64,
        model_id: &str,
        request: NeuronFeatureRequest,
    ) -> Result<NeuronFeatureReceiptV1, Error> {
        let observed = self.run_neuron_features_borrowed(now_ms, model_id, &request)?;
        let receipt = project_neuron_feature_receipt_v1(request, observed);
        if receipt.is_err() {
            // A syntactically invalid receipt after execution cannot be
            // dismissed as if no physical dispatch took place.
            self.poisoned = true;
        }
        receipt
    }
}

/// Shared, authority-free V1 observation projection, used by both single
/// requests and admitted native batches. This does not create a signed
/// independent evaluator or final-use authorization.
pub(crate) fn project_neuron_feature_receipt_v1(
    request_copy: NeuronFeatureRequest,
    observed: NeuronFeatureExecutionObservation,
) -> Result<NeuronFeatureReceiptV1, Error> {
    let generation =
        Generation::new(observed.worker_generation).map_err(|_| Error::FeatureContract)?;
    let control_request = NeuronFeatureRequestV1 {
        request_id: StableId::new(request_copy.authorization.request_id)
            .map_err(|_| Error::FeatureContract)?,
        generation,
        model_id: StableId::new(observed.manifest.model_id.clone())
            .map_err(|_| Error::FeatureContract)?,
        encoder_digest: parse_digest32(&request_copy.encoder_digest)?,
        head_digest: parse_digest32(&request_copy.head_digest)?,
        weights_digest: parse_digest32(&request_copy.weights_digest)?,
        input_digest: parse_digest32(&request_copy.input_digest)?,
        feature_vector_q24: request_copy.feature_vector_q24,
        expected_output_width: request_copy.expected_output_width,
    };
    let runtime_tuple = NeuronModelRuntimeTupleV1 {
        model_id: control_request.model_id.clone(),
        model_manifest_digest: parse_digest32(&observed.manifest.model_digest)?,
        weights_digest: parse_digest32(&observed.manifest.weights_digest)?,
        tokenizer_digest: parse_digest32(&observed.manifest.tokenizer_digest)?,
        preprocessor_digest: parse_digest32(&observed.manifest.preprocessor_digest)?,
        quantization_digest: parse_digest32(&observed.manifest.quantization_digest)?,
        runtime_digest: parse_digest32(&observed.manifest.runtime_digest)?,
        device_digest: parse_digest32(&observed.manifest.device_digest)?,
    };
    let status = match observed.status {
        ExecutionStatus::Succeeded => NeuronFeatureTerminalStatusV1::Succeeded,
        ExecutionStatus::Failed => NeuronFeatureTerminalStatusV1::Failed,
        ExecutionStatus::Cancelled => NeuronFeatureTerminalStatusV1::Cancelled,
        ExecutionStatus::Indeterminate => NeuronFeatureTerminalStatusV1::Indeterminate,
    };
    build_neuron_feature_receipt_v1(
        &control_request,
        runtime_tuple,
        NeuronFeatureObservationV1 {
            encoder_digest: parse_digest32(&observed.encoder_digest)?,
            head_digest: parse_digest32(&observed.head_digest)?,
            drive_q24: observed.drive_q24,
            prediction_q24: observed.prediction_q24,
            observed_memory_bytes: observed.observed_memory_bytes,
            transient_allocation_bytes: observed.transient_allocation_bytes,
            queue_age_micros: observed.queue_age_micros,
            latency_micros: observed.latency_micros,
            status,
        },
    )
    .map_err(|_| Error::FeatureContract)
}

fn parse_digest32(value: &str) -> Result<Digest32, Error> {
    Digest32::from_str(value).map_err(|_| Error::FeatureContract)
}

pub fn canonical_neuron_feature_payload_digest(request: &NeuronFeatureRequest) -> String {
    let mut bytes = b"hepta.infer-worker.neuron-feature-request.v1".to_vec();
    bytes.extend_from_slice(request.authorization.model_digest.as_bytes());
    bytes.extend_from_slice(request.encoder_digest.as_bytes());
    bytes.extend_from_slice(request.head_digest.as_bytes());
    bytes.extend_from_slice(request.weights_digest.as_bytes());
    bytes.extend_from_slice(request.input_digest.as_bytes());
    bytes.extend_from_slice(&(request.feature_vector_q24.len() as u64).to_be_bytes());
    for value in &request.feature_vector_q24 {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&(request.expected_output_width as u64).to_be_bytes());
    Digest32::of_bytes(&bytes).to_string()
}

fn validate_neuron_feature_request(value: &NeuronFeatureRequest) -> Result<(), Error> {
    validate_digest(&value.encoder_digest, "encoder")?;
    validate_digest(&value.head_digest, "head")?;
    validate_digest(&value.weights_digest, "weights")?;
    validate_digest(&value.input_digest, "neuron input")?;
    if value.feature_vector_q24.is_empty()
        || value.feature_vector_q24.len() > MAX_NEURON_FEATURES
        || value.expected_output_width == 0
        || value.expected_output_width > MAX_NEURON_FEATURES
        || value
            .feature_vector_q24
            .iter()
            .any(|item| !(-Q24_STATE_LIMIT..=Q24_STATE_LIMIT).contains(item))
    {
        return Err(Error::FeatureLimit);
    }
    Ok(())
}

fn validate_neuron_feature_output(
    request: &NeuronFeatureRequest,
    value: &DriverNeuronFeatureObservation,
) -> Result<(), Error> {
    if value.encoder_digest != request.encoder_digest
        || value.head_digest != request.head_digest
        || value.drive_q24.len() != request.expected_output_width
        || value.prediction_q24.len() != request.expected_output_width
        || value
            .drive_q24
            .iter()
            .chain(&value.prediction_q24)
            .any(|item| !(-Q24_STATE_LIMIT..=Q24_STATE_LIMIT).contains(item))
    {
        return Err(Error::FeatureOutputMismatch);
    }
    validate_digest(&value.encoder_digest, "encoder")?;
    validate_digest(&value.head_digest, "head")?;
    Ok(())
}

// Keep experimental physical batch dispatch private until signed Final-use
// authorization and an independently owned model artifact loader are wired.
#[cfg(test)]
#[path = "source16d/model_worker_batch.rs"]
mod batch;
#[cfg(test)]
pub(crate) use batch::NeuronFeatureBatchDriver;
#[cfg(test)]
pub(crate) use batch::NeuronFeatureBatchItemObservationV2;

#[cfg(test)]
#[path = "source16d/model_worker_gated.rs"]
mod gated_cpu;

#[path = "source16d/model_worker_shared_v2.rs"]
mod shared_v2;
#[cfg(test)]
pub(crate) use shared_v2::NeuronSharedFeatureBatchDriverV2;
pub use shared_v2::SharedNeuronFeatureRequestV2;
pub use shared_v2::SharedNeuronFeatureResultV2;
pub use shared_v2::SharedNeuronFeatureResultV3;
#[expect(
    deprecated,
    reason = "Retain the deprecated V2 compatibility export; callers keep its original deprecation."
)]
pub use shared_v2::canonical_shared_neuron_payload_digest_v2;
pub use shared_v2::canonical_shared_neuron_payload_digest_v3;

#[cfg(test)]
#[path = "source16d/model_worker_public_q24_tests.rs"]
mod public_q24_tests;

#[cfg(test)]
#[path = "source16d/model_worker_tests.rs"]
mod tests;
