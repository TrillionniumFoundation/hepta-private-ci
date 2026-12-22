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

const MAX_MODELS: usize = 8;
const MAX_ACTIVE_REQUESTS: usize = 256;
const MAX_TOKENS: u32 = 1_000_000;
const MAX_NEURON_FEATURES: usize = 512;
const Q24_STATE_LIMIT: i64 = 8 * (1_i64 << 24);

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ModelManifest {
    pub model_id: String,
    pub model_digest: String,
    pub weights_digest: String,
    pub tokenizer_digest: String,
    pub preprocessor_digest: String,
    pub quantization_digest: String,
    pub runtime_digest: String,
    pub device_digest: String,
    pub maximum_tokens: u32,
}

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

impl Error {
    fn has_unknown_driver_effect(&self) -> bool {
        matches!(self, Self::DriverFailure(_) | Self::IndeterminateLifecycle)
    }
}

pub trait ModelDriver {
    /// Load errors follow the same unknown-effect classification as [Self::run].
    fn load(&mut self, manifest: &ModelManifest) -> Result<DriverModelHandle, Error>;

    /// Budget-aware drivers can reject the load before changing backend state.
    /// Existing drivers remain compatible; the worker still checks their returned usage.
    fn load_with_budget(
        &mut self,
        manifest: &ModelManifest,
        _remaining_memory_bytes: u64,
    ) -> Result<DriverModelHandle, Error> {
        self.load(manifest)
    }

    /// DriverFailure and IndeterminateLifecycle do not establish physical
    /// terminality. Other errors may be returned only before physical dispatch
    /// or after the driver has positively observed termination.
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
    #[cfg(test)]
    normalizer_digest: Option<Digest32>,
    handle: DriverModelHandle,
    active_requests: usize,
}

#[derive(Debug)]
pub struct InferenceWorker<D: ModelDriver> {
    worker_id: String,
    generation: u64,
    grant: ResourceGrant,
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
        Ok(Self {
            worker_id,
            generation,
            grant,
            driver,
            poisoned: false,
            models: BTreeMap::new(),
            active_requests: BTreeMap::new(),
        })
    }

    pub fn worker_id(&self) -> &str {
        &self.worker_id
    }

    pub fn worker_generation(&self) -> u64 {
        self.generation
    }

    pub fn authority_epoch(&self) -> u64 {
        self.grant.authority_epoch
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
        let resident_memory_bytes = self.models.values().try_fold(0_u64, |total, loaded| {
            total
                .checked_add(loaded.handle.observed_memory_bytes)
                .ok_or(Error::ArithmeticOverflow)
        })?;
        let remaining_memory_bytes = self
            .grant
            .maximum_memory_bytes
            .checked_sub(resident_memory_bytes)
            .filter(|remaining| *remaining > 0)
            .ok_or(Error::ModelCapacity)?;
        let handle = self
            .driver
            .load_with_budget(&manifest, remaining_memory_bytes)
            .inspect_err(|error| {
                if error.has_unknown_driver_effect() {
                    self.poisoned = true;
                }
            })?;
        if let Err(error) = validate_identity(&handle.opaque_id, "model handle") {
            if self.driver.unload(handle).is_err() {
                self.poisoned = true;
                return Err(Error::IndeterminateLifecycle);
            }
            return Err(error);
        }
        // A duplicate live opaque handle has an unknown ownership outcome.
        // Do not unload it: that could invalidate the original loaded model.
        if self
            .models
            .values()
            .any(|loaded| loaded.handle.opaque_id == handle.opaque_id)
        {
            self.poisoned = true;
            return Err(Error::IndeterminateLifecycle);
        }
        // Do not rely on the driver to honor the budget it was given.
        if handle.observed_memory_bytes > remaining_memory_bytes {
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
                #[cfg(test)]
                normalizer_digest: None,
                handle,
                active_requests: 0,
            },
        );
        Ok(observation)
    }

    #[cfg(test)]
    fn load_model_for_batch(
        &mut self,
        now_ms: u64,
        manifest: ModelManifest,
        normalizer_digest: Digest32,
    ) -> Result<ModelLoadObservation, Error> {
        if normalizer_digest.is_zero() {
            return Err(Error::InvalidDigest("normalizer"));
        }
        let observation = self.load_model(now_ms, manifest)?;
        let loaded = self
            .models
            .get_mut(&observation.model_id)
            .ok_or(Error::ModelNotLoaded)?;
        loaded.normalizer_digest = Some(normalizer_digest);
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
        // The grant covers every resident model, not just the selected one.
        let other_model_resident_bytes = self
            .models
            .iter()
            .filter(|(id, _)| id.as_str() != model_id)
            .try_fold(0_u64, |total, (_, model)| {
                total
                    .checked_add(model.handle.observed_memory_bytes)
                    .ok_or(Error::ArithmeticOverflow)
            })?;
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
        // Opaque driver errors cannot prove that the model is idle. Keep the
        // original error, but fence future physical work until owner recovery.
        if observed
            .as_ref()
            .is_err_and(Error::has_unknown_driver_effect)
        {
            self.poisoned = true;
        }
        let observed = observed?;
        // Clear request bookkeeping above without treating it as proof that
        // an unobserved backend execution ended.
        if !observed.terminal_observed {
            self.poisoned = true;
        }
        if observed.consumed_tokens > request.maximum_tokens
            || observed.consumed_tokens > request.reservation_maximum_tokens
        {
            self.poisoned = true;
            return Err(Error::TokenLimit);
        }
        let selected_resident_bytes = observed
            .observed_memory_bytes
            .max(loaded.handle.observed_memory_bytes);
        let claimed_peak = selected_resident_bytes.checked_add(other_model_resident_bytes);
        if claimed_peak.is_none_or(|bytes| bytes > self.grant.maximum_memory_bytes) {
            self.poisoned = true;
            return Err(Error::ModelCapacity);
        }
        let (status, output_digest, terminal_observed) = if !observed.terminal_observed {
            (ExecutionStatus::Indeterminate, None, false)
        } else if observed.succeeded {
            observed
                .output_digest
                .as_deref()
                .ok_or(Error::MissingTerminalOutput)
                .and_then(|output| validate_digest(output, "output"))
                .inspect_err(|_| self.poisoned = true)?;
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
            // A later driver report cannot understate a still-loaded handle.
            observed_memory_bytes: observed
                .observed_memory_bytes
                .max(loaded.handle.observed_memory_bytes),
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

    fn validate_run_request(
        &self,
        now_ms: u64,
        model_id: &str,
        request: &WorkerRequest,
    ) -> Result<(), Error> {
        self.validate_current_grant(now_ms)?;
        validate_identity(model_id, "model")?;
        validate_request(now_ms, request)?;
        if self.active_requests.contains_key(&request.request_id) {
            return Err(Error::RequestCapacity);
        }
        let request_limit = self.grant.maximum_active_requests.min(MAX_ACTIVE_REQUESTS);
        if self.active_requests.len() >= request_limit {
            return Err(Error::RequestCapacity);
        }
        // The grant covers every resident model, not just the selected one.
        self
            .models
            .iter()
            .filter(|(id, _)| id.as_str() != model_id)
            .try_fold(0_u64, |total, (_, model)| {
                total
                    .checked_add(model.handle.observed_memory_bytes)
                    .ok_or(Error::ArithmeticOverflow)
            })?;
        let loaded = self.models.get(model_id).ok_or(Error::ModelNotLoaded)?;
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
        Ok(())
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
    /// Disjoint from resident memory. Batch rows include logical Q24 input and
    /// outputs; shared inputs are charged once at the cohort level.
    pub transient_allocation_bytes: u64,
    pub queue_age_micros: u64,
    pub latency_micros: u64,
    pub terminal_observed: bool,
}

/// Executes the frozen encoder/head feature path for an already loaded model.
/// The driver must report the actual encoder/head identities and resource
/// measurements observed for this invocation.
pub trait NeuronFeatureDriver: ModelDriver {
    /// The error-terminality contract of [ModelDriver::run] also applies here.
    fn run_neuron_features(
        &mut self,
        handle: &DriverModelHandle,
        request: &NeuronFeatureRequest,
    ) -> Result<DriverNeuronFeatureObservation, Error>;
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
        self.run_neuron_features_observed(now_ms, model_id, request, |driver, handle, feature| {
            driver
                .run_neuron_features(handle, feature)
                .map(|observed| (observed, None))
        })
        .map(|(observed, _)| observed)
    }

    fn run_neuron_features_observed<F>(
        &mut self,
        now_ms: u64,
        model_id: &str,
        request: &NeuronFeatureRequest,
        execute: F,
    ) -> Result<(NeuronFeatureExecutionObservation, Option<u32>), Error>
    where
        F: FnOnce(
            &mut D,
            &DriverModelHandle,
            &NeuronFeatureRequest,
        ) -> Result<(DriverNeuronFeatureObservation, Option<u32>), Error>,
    {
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
        let other_residents_bytes = self
            .models
            .iter()
            .filter(|(id, _)| id.as_str() != model_id)
            .try_fold(0_u64, |total, (_, model)| {
                total.checked_add(model.handle.observed_memory_bytes)
            })
            .ok_or(Error::ArithmeticOverflow)?;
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
            return Ok((
                NeuronFeatureExecutionObservation {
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
                },
                None,
            ));
        }

        // Keep the caller-owned input allocation and every other loaded
        // model in the envelope. Only the selected model and its transient
        // allocations can use the remaining bytes.
        let input_bytes = neuron_q24_bytes(request.feature_vector_q24.capacity())
            .ok_or(Error::ArithmeticOverflow)?;
        let output_floor = neuron_q24_bytes(request.expected_output_width)
            .and_then(|bytes| bytes.checked_mul(2))
            .ok_or(Error::ArithmeticOverflow)?;
        let available_bytes = self
            .grant
            .maximum_memory_bytes
            .checked_sub(other_residents_bytes)
            .and_then(|bytes| bytes.checked_sub(input_bytes))
            .ok_or(Error::ModelCapacity)?;
        if loaded
            .handle
            .observed_memory_bytes
            .checked_add(output_floor)
            .is_none_or(|bytes| bytes > available_bytes)
        {
            return Err(Error::ModelCapacity);
        }

        loaded.active_requests = loaded
            .active_requests
            .checked_add(1)
            .ok_or(Error::ArithmeticOverflow)?;
        self.active_requests.insert(
            request.authorization.request_id.clone(),
            model_id.to_string(),
        );
        let observed = execute(&mut self.driver, &loaded.handle, request);
        self.active_requests
            .remove(&request.authorization.request_id);
        loaded.active_requests = loaded.active_requests.saturating_sub(1);
        // Opaque driver errors cannot prove that the model is idle. Keep the
        // original error, but fence future physical work until owner recovery.
        if observed
            .as_ref()
            .is_err_and(Error::has_unknown_driver_effect)
        {
            self.poisoned = true;
        }
        let (observed, consumed_tokens) = observed?;
        // Clear request bookkeeping above without treating it as proof that
        // an unobserved backend execution ended.
        if !observed.terminal_observed {
            self.poisoned = true;
        }
        // Only an explicit metered driver supplies a count. The original
        // unmetered route remains unavailable for usage, never zero usage.
        if consumed_tokens.is_some_and(|tokens| {
            tokens > request.authorization.maximum_tokens
                || tokens > request.authorization.reservation_maximum_tokens
        }) {
            self.poisoned = true;
            return Err(Error::TokenLimit);
        }
        let actual_output_bytes = observed
            .drive_q24
            .capacity()
            .checked_add(observed.prediction_q24.capacity())
            .and_then(neuron_q24_bytes);
        let selected_resident_bytes = loaded
            .handle
            .observed_memory_bytes
            .max(observed.observed_memory_bytes);
        let selected_total_bytes = actual_output_bytes.and_then(|output| {
            selected_resident_bytes.checked_add(output.max(observed.transient_allocation_bytes))
        });
        if selected_total_bytes.is_none_or(|total| total > available_bytes) {
            self.poisoned = true;
            return Err(Error::ModelCapacity);
        }
        // Every observation must identify the invoked encoder and head, including failures.
        if observed.encoder_digest != request.encoder_digest
            || observed.head_digest != request.head_digest
        {
            self.poisoned = true;
            return Err(Error::FeatureOutputMismatch);
        }
        let status = if !observed.terminal_observed {
            ExecutionStatus::Indeterminate
        } else if observed.succeeded {
            validate_neuron_feature_output(request, &observed)
                .inspect_err(|_| self.poisoned = true)?;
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
        Ok((
            NeuronFeatureExecutionObservation {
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
                // Publish the same resident floor used by the budget check above.
                observed_memory_bytes: selected_resident_bytes,
                transient_allocation_bytes: observed.transient_allocation_bytes,
                queue_age_micros: observed.queue_age_micros,
                latency_micros: observed.latency_micros,
                terminal_observed: observed.terminal_observed,
            },
            consumed_tokens,
        ))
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
        let dispatched = observed.status != ExecutionStatus::Cancelled;
        project_neuron_feature_receipt_v1(request, observed).inspect_err(|_| {
            if dispatched {
                self.poisoned = true;
            }
        })
    }
}

/// Shared, authority-free V1 observation projection, used by both single
/// requests and admitted native batches. This does not create a signed
/// independent evaluator or final-use authorization.
pub(crate) fn project_neuron_feature_receipt_v1(
    request: NeuronFeatureRequest,
    observed: NeuronFeatureExecutionObservation,
) -> Result<NeuronFeatureReceiptV1, Error> {
    let generation =
        Generation::new(observed.worker_generation).map_err(|_| Error::FeatureContract)?;
    let control_request = NeuronFeatureRequestV1 {
        request_id: StableId::new(request.authorization.request_id)
            .map_err(|_| Error::FeatureContract)?,
        generation,
        model_id: StableId::new(observed.manifest.model_id.clone())
            .map_err(|_| Error::FeatureContract)?,
        encoder_digest: parse_digest32(&request.encoder_digest)?,
        head_digest: parse_digest32(&request.head_digest)?,
        weights_digest: parse_digest32(&request.weights_digest)?,
        input_digest: parse_digest32(&request.input_digest)?,
        feature_vector_q24: request.feature_vector_q24,
        expected_output_width: request.expected_output_width,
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

fn neuron_q24_bytes(elements: usize) -> Option<u64> {
    u64::try_from(elements.checked_mul(std::mem::size_of::<i64>())?).ok()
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

/// The pre-dispatch floor already counts physical inputs and retained outputs.
/// Row reports include outputs and distinct scratch buffers, so subtract only
/// the output floor before adding scratch across the cohort. These reports are
/// not measured process RSS.
#[cfg(test)]
fn neuron_batch_memory_fits_grant<'a>(
    observations: impl IntoIterator<Item = &'a DriverNeuronFeatureObservation>,
    admission_floor: u64,
    loaded_selected_bytes: u64,
    output_width: usize,
    maximum_bytes: u64,
) -> bool {
    let Some(row_output_bytes) = output_width
        .checked_mul(2)
        .and_then(|elements| elements.checked_mul(std::mem::size_of::<i64>()))
        .and_then(|bytes| u64::try_from(bytes).ok())
    else {
        return false;
    };
    let mut selected_peak = loaded_selected_bytes;
    let mut extra_scratch = 0_u64;
    for observation in observations {
        selected_peak = selected_peak.max(observation.observed_memory_bytes);
        let Some(extra) = observation
            .transient_allocation_bytes
            .checked_sub(row_output_bytes)
        else {
            return false;
        };
        let Some(total) = extra_scratch.checked_add(extra) else {
            return false;
        };
        extra_scratch = total;
    }
    admission_floor
        .checked_add(selected_peak - loaded_selected_bytes)
        .and_then(|bytes| bytes.checked_add(extra_scratch))
        .is_some_and(|total| total <= maximum_bytes)
}

// Keep experimental physical batch dispatch private until signed Final-use
// authorization and an independently owned model artifact loader are wired.
#[cfg(test)]
#[path = "model_worker_batch.rs"]
mod batch;
#[cfg(test)]
pub(crate) use batch::NeuronFeatureBatchDriver;
#[cfg(test)]
pub(crate) use batch::NeuronFeatureBatchItemObservationV2;

// Private research-only adapter; cannot bypass the canonical production owner.
#[path = "model_worker_stem_shadow.rs"]
mod stem_shadow;

#[path = "model_worker_dynamic_gate.rs"]
mod dynamic_gate;
pub use dynamic_gate::DynamicGateArtifactV3;
pub use dynamic_gate::DynamicGateCandidateV3;

#[cfg(test)]
#[path = "model_worker_gated.rs"]
mod gated_cpu;

#[path = "model_worker_shared_v2.rs"]
mod shared_v2;
#[cfg(test)]
pub(crate) use shared_v2::NeuronSharedFeatureBatchDriverV2;
pub use shared_v2::SharedNeuronFeatureRequestV2;
pub use shared_v2::SharedNeuronFeatureResultV2;
pub use shared_v2::SharedNeuronFeatureResultV3;
pub use shared_v2::canonical_shared_neuron_payload_digest_v3;

/// Compatibility wrapper for the draft V2 request shape. New admissions use
/// the V3 digest to bind the normalizer and all Cell identity fields.
#[deprecated(note = "use canonical_shared_neuron_payload_digest_v3")]
pub fn canonical_shared_neuron_payload_digest_v2(
    request: &SharedNeuronFeatureRequestV2,
) -> Result<String, Error> {
    canonical_shared_neuron_payload_digest_v3(request)
}

#[cfg(test)]
#[path = "model_worker_public_q24_tests.rs"]
mod public_q24_tests;

#[path = "model_worker_sequence_v3.rs"]
mod sequence_cpu_v3;
pub use sequence_cpu_v3::SequenceAttentionPolicyV3;
pub use sequence_cpu_v3::SequenceBatchObservationV3;
pub use sequence_cpu_v3::SequenceCellHeadV3;
pub use sequence_cpu_v3::SequenceCellObservationV3;
pub use sequence_cpu_v3::SequenceHeadBindingV3;
pub use sequence_cpu_v3::SequenceHeadParametersV3;
pub use sequence_cpu_v3::SequenceReadErrorV3;
pub use sequence_cpu_v3::SequenceReadFenceV3;
pub use sequence_cpu_v3::evaluate_sequence_heads_v3;

#[path = "model_worker_stem_v4.rs"]
mod frozen_stem_v4;
pub use frozen_stem_v4::FrozenProjectionProfileV4;
pub use frozen_stem_v4::FrozenQ24ProjectionStemV4;
pub use frozen_stem_v4::StemPhysicalBatchReceiptV4;
pub use frozen_stem_v4::StemPhysicalErrorV4;
pub use frozen_stem_v4::StemSourceSequenceV4;
pub use frozen_stem_v4::canonical_stem_source_digest_v4;

#[path = "model_worker_metered.rs"]
mod metered;
pub use metered::DriverMeteredNeuronFeatureObservation;
pub use metered::MeteredNeuronFeatureDriver;
pub use metered::NeuronFeatureMeteredReceiptV1;
pub use metered::NeuronObservedTokenDiagnosticV1;

#[path = "model_worker_neuron_assignment.rs"]
mod neuron_assignment;

#[path = "model_worker_granite_v5.rs"]
mod granite_v5;
pub use granite_v5::GraniteFeatureExpectationV5;
pub use granite_v5::GraniteFeatureImportErrorV5;
pub use granite_v5::ImportedGraniteFeaturesV5;
pub use granite_v5::granite97_complete_input_digest_v5;
pub use granite_v5::granite97_encoder_identity_v5;
pub use granite_v5::import_granite97_token_v5;

#[path = "model_worker_granite_v6.rs"]
mod reviewed_granite_v6;
pub use reviewed_granite_v6::GraniteReviewAdmissionV6;
pub use reviewed_granite_v6::ReviewedGraniteBatchV6;
pub use reviewed_granite_v6::ReviewedGraniteErrorV6;
pub use reviewed_granite_v6::read_independently_reviewed_granite_v6;

#[path = "model_worker_granite_v7.rs"]
mod granite_shadow_v7;
pub use granite_shadow_v7::GraniteShadowSummaryV7;
pub use granite_shadow_v7::ShadowAdmissionErrorV7;
pub use granite_shadow_v7::ShadowCellSummaryV7;
pub use granite_shadow_v7::read_shadow_granite_v3_v7;

#[path = "model_worker_generation.rs"]
mod generation;
pub use generation::GenerationOutputValidatorV1;
pub use generation::GenerationWorkerErrorV1;
pub use generation::GenerationWorkerEvidenceV1;
pub use generation::GenerationWorkerInterpretationV1;
pub use generation::GenerationWorkerSessionV1;
pub use generation::GenerationWorkerStepReceiptV1;
pub use generation::LocalCandidateCompletionErrorV1;

#[cfg(test)]
#[path = "model_worker_tests.rs"]
mod tests;
