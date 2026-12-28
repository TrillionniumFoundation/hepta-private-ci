//! Explicit physical-measurement mode for the current durable local worker.
//!
//! This adapter requires both current authority and the original signed
//! device/model/KV/transient contract. It never replaces the current grant
//! encoding, shared nonce, device lease, load instance or durable owner.
//! The inner worker is private: every exposed effect/recovery path crosses
//! the measured driver and independent observer. This remains experimental.

use super::*;

#[path = "local_model_measurement_driver.rs"]
mod driver;
#[path = "local_model_measurement_grant.rs"]
pub mod grant;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverLoadMeasurement {
    pub handle_id: String,
    pub model_digest: String,
    pub weights_digest: String,
    pub runtime_digest: String,
    pub device_id: String,
    pub device_digest: String,
    pub observed_weight_bytes: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverRunMeasurement {
    pub operation_id: String,
    pub handle_id: String,
    pub terminal_observed: bool,
    pub status: Option<DriverTerminalStatus>,
    pub output_digest: Option<String>,
    pub consumed_tokens: Option<u32>,
    pub observed_model_bytes: u64,
    pub observed_kv_memory_bytes: u64,
    pub transient_memory_bytes: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DriverUnloadMeasurement {
    pub handle_id: String,
    pub terminal_observed: bool,
    pub released_memory_bytes: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HostResourceMeasurement {
    pub present: bool,
    pub handle_id: String,
    pub worker_generation: u64,
    pub device_id: String,
    pub device_digest: String,
    pub model_memory_bytes: u64,
    pub kv_memory_bytes: u64,
    pub transient_memory_bytes: u64,
}

/// Extra physical evidence from the same driver instance that performs the
/// current load/run/inspect/unload. These methods must observe those effects;
/// they must not initiate a second execution or synthesize terminality.
pub trait MeasurementDriver: LocalModelDriver {
    fn measure_load(
        &self,
        loaded: &DriverLoadedModel,
    ) -> Result<DriverLoadMeasurement, LocalModelError>;

    fn measure_run(
        &self,
        operation_id: &str,
        handle: &AttestedModelHandle,
        observed: &DriverExecutionObservation,
    ) -> Result<DriverRunMeasurement, LocalModelError>;

    fn measure_unload(
        &self,
        handle: &AttestedModelHandle,
        observed: &DriverUnloadObservation,
    ) -> Result<DriverUnloadMeasurement, LocalModelError>;
}

/// Independent host measurements from the same observer instance that binds
/// the current generation, device lease and resident-resource evidence.
pub trait MeasurementObserver: TrustedResourceObserver {
    fn measure_resources(
        &self,
        handle_id: &str,
        operation_id: Option<&str>,
    ) -> Result<HostResourceMeasurement, LocalModelError>;
}

#[derive(Clone)]
pub struct MeasurementAuthority {
    pub current: VerifiedResourceGrant,
    pub physical: grant::VerifiedResourceGrant,
    pub manifest: grant::VerifiedModelManifest,
}

struct MeasurementBinding {
    current: VerifiedResourceGrant,
    physical: grant::VerifiedResourceGrant,
    manifest: grant::VerifiedModelManifest,
    clock: Arc<dyn TrustedClock>,
    required_run_bytes: u64,
    contract_digest: String,
}

#[derive(Clone)]
struct MeasuredHandle {
    handle: AttestedModelHandle,
    release_verified: bool,
}

struct MeasurementAdapter<D, O> {
    driver: Arc<D>,
    observer: Arc<O>,
    binding: Arc<MeasurementBinding>,
    // One selected model, retained on every failed/unknown path. This is not
    // an execution log and cannot replace the current durable control journal.
    loaded: Mutex<Option<MeasuredHandle>>,
}

pub struct MeasuredLocalModelWorker<D, O> {
    inner: LocalModelWorker,
    adapter: Arc<MeasurementAdapter<D, O>>,
}

impl<D, O> MeasuredLocalModelWorker<D, O>
where
    D: MeasurementDriver + 'static,
    O: MeasurementObserver + 'static,
{
    pub fn new(
        current_verifier: &ResourceGrantVerifier,
        authority: MeasurementAuthority,
        driver: Arc<D>,
        observer: Arc<O>,
        clock: Arc<dyn TrustedClock>,
        control: DurableInferenceControl,
    ) -> Result<Self, LocalModelError> {
        let binding = Arc::new(MeasurementBinding::new(
            current_verifier,
            authority,
            Arc::clone(&clock),
        )?);
        let adapter = Arc::new(MeasurementAdapter {
            driver,
            observer,
            binding: Arc::clone(&binding),
            loaded: Mutex::new(None),
        });
        let claims = binding.current.claims();
        let inner = LocalModelWorker::new(
            claims.worker_id.clone(),
            claims.worker_generation,
            binding.current.clone(),
            adapter.clone(),
            adapter.clone(),
            clock,
            control,
        )?;
        Ok(Self { inner, adapter })
    }

    #[must_use]
    pub fn resources(&self) -> &ResourceManager {
        self.inner.resources()
    }

    pub async fn load_model(
        &self,
        manifest: ModelManifestV1,
    ) -> Result<AttestedModelHandle, LocalModelError> {
        self.adapter.binding.validate_now()?;
        self.adapter.binding.require_manifest(&manifest)?;
        if self
            .adapter
            .loaded
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?
            .is_some()
        {
            return Err(LocalModelError::ModelAlreadyLoaded);
        }
        let handle = self.inner.load_model(manifest).await?;
        let mut loaded = match self.adapter.loaded.lock() {
            Ok(value) => value,
            Err(_) => {
                self.inner.resources.fence_generation()?;
                return Err(LocalModelError::LockPoisoned);
            }
        };
        if loaded.is_some() {
            self.inner.resources.fence_generation()?;
            return Err(LocalModelError::ResourceState);
        }
        *loaded = Some(MeasuredHandle {
            handle: handle.clone(),
            release_verified: false,
        });
        Ok(handle)
    }

    pub async fn run(
        &self,
        model_id: &str,
        request: LocalRunRequest,
        input: VerifiedInput,
        cancellation: &CancellationToken,
    ) -> Result<LocalExecutionResult, LocalModelError> {
        self.adapter
            .binding
            .require_request(model_id, &request, &input)?;
        self.adapter.loaded_handle(model_id)?;
        self.inner.run(model_id, request, input, cancellation).await
    }

    pub async fn resolve_indeterminate(
        &self,
        model_id: &str,
        request: LocalRunRequest,
        input: VerifiedInput,
    ) -> Result<LocalExecutionResult, LocalModelError> {
        self.adapter
            .binding
            .require_request(model_id, &request, &input)?;
        self.adapter.loaded_handle(model_id)?;
        // Original assignment identity is checked before the adapter's inspect;
        // no new admission, deadline extension or driver run is possible here.
        self.inner
            .resolve_indeterminate(model_id, request, input)
            .await
    }

    pub async fn unload_model(&self, model_id: &str) -> Result<(), LocalModelError> {
        self.adapter.binding.validate_now()?;
        let original = self.adapter.loaded_handle(model_id)?;
        self.inner.unload_model(model_id).await?;
        let mut loaded = self
            .adapter
            .loaded
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        if loaded
            .as_ref()
            .is_some_and(|value| value.handle.load_instance == original.load_instance)
        {
            *loaded = None;
        }
        Ok(())
    }
}

impl MeasurementBinding {
    fn new(
        verifier: &ResourceGrantVerifier,
        authority: MeasurementAuthority,
        clock: Arc<dyn TrustedClock>,
    ) -> Result<Self, LocalModelError> {
        let current = authority.current.claims();
        let physical = &authority.physical.claims;
        if !Arc::ptr_eq(&verifier.state, &authority.current.authority_state)
            || verifier.verifying_key.to_bytes() != authority.physical.verifying_key
            || verifier.issuer_id != physical.issuer
            || current.issuer_id != physical.issuer
            || current.grant_id != physical.grant_id
            || current.nonce != physical.nonce
            || current.authority_epoch != physical.authority_epoch
            || current.revocation_revision < physical.revocation_revision
            || current.worker_id != physical.worker_id
            || current.worker_generation != physical.worker_generation
            || current.model_id != physical.model_id
            || current.model_digest != physical.model_digest
            || current.weights_digest != physical.weights_digest
            || current.tokenizer_digest != physical.tokenizer_digest
            || current.preprocessor_digest != physical.preprocessor_digest
            || current.quantization_digest != physical.quantization_digest
            || current.runtime_digest != physical.runtime_digest
            || current.device_id != physical.device_id
            || current.expires_at_ms > physical.expires_at_ms
            || current.maximum_aggregate_memory_bytes > physical.maximum_aggregate_memory_bytes
            || current.maximum_concurrent_requests > physical.maximum_concurrent_requests
            || current.maximum_tokens_per_request > physical.maximum_tokens
        {
            return Err(LocalModelError::InvalidGrant);
        }
        let manifest = authority
            .physical
            .verify_manifest(authority.manifest.evidence().clone())
            .map_err(grant_error)?;
        let selected = manifest.evidence();
        let required_run_bytes = selected
            .maximum_kv_memory_bytes
            .checked_add(selected.maximum_transient_memory_bytes)
            .ok_or(LocalModelError::ArithmeticOverflow)?;
        let physical_run_limit = physical
            .maximum_kv_memory_bytes
            .checked_add(physical.maximum_transient_memory_bytes)
            .ok_or(LocalModelError::ArithmeticOverflow)?;
        if required_run_bytes > current.maximum_transient_memory_bytes
            || current.maximum_transient_memory_bytes > physical_run_limit
        {
            return Err(LocalModelError::ResourceCapacity);
        }
        let mut bytes = b"hepta.local-model-physical-contract.v1".to_vec();
        push_string(&mut bytes, authority.current.witness_digest());
        push_string(&mut bytes, authority.physical.witness_digest());
        for value in [
            &selected.model_id,
            &selected.model_digest,
            &selected.weights_digest,
            &selected.tokenizer_digest,
            &selected.preprocessor_digest,
            &selected.quantization_digest,
            &selected.runtime_digest,
            &selected.device_id,
            &selected.device_digest,
        ] {
            push_string(&mut bytes, value);
        }
        for value in [
            selected.declared_weight_bytes,
            selected.maximum_kv_memory_bytes,
            selected.maximum_transient_memory_bytes,
            u64::from(selected.maximum_tokens),
        ] {
            bytes.extend_from_slice(&value.to_be_bytes());
        }
        let binding = Self {
            current: authority.current,
            physical: authority.physical,
            manifest,
            clock,
            required_run_bytes,
            contract_digest: digest(&bytes),
        };
        binding.validate_now()?;
        Ok(binding)
    }

    fn validate_now(&self) -> Result<(), LocalModelError> {
        let now_ms = self.clock.now_ms()?;
        self.current.validate_current(now_ms)?;
        let current = self.current.claims();
        self.physical
            .validate_live(now_ms, &current.worker_id, current.worker_generation)
            .map_err(grant_error)
    }

    fn require_manifest(&self, current: &ModelManifestV1) -> Result<(), LocalModelError> {
        let selected = self.manifest.evidence();
        if current.model_id != selected.model_id
            || current.model_digest != selected.model_digest
            || current.weights_digest != selected.weights_digest
            || current.tokenizer_digest != selected.tokenizer_digest
            || current.preprocessor_digest != selected.preprocessor_digest
            || current.quantization_digest != selected.quantization_digest
            || current.runtime_digest != selected.runtime_digest
            || current.device_id != selected.device_id
            || current.declared_weight_bytes != selected.declared_weight_bytes
            || current.maximum_tokens != selected.maximum_tokens
        {
            return Err(LocalModelError::ModelBindingMismatch);
        }
        Ok(())
    }

    fn require_request(
        &self,
        model_id: &str,
        request: &LocalRunRequest,
        input: &VerifiedInput,
    ) -> Result<(), LocalModelError> {
        self.validate_now()?;
        let selected = self.manifest.evidence();
        if model_id != selected.model_id
            || input.bytes().len() > 4 * 1024 * 1024
            || request.maximum_tokens > selected.maximum_tokens
            || request.maximum_transient_memory_bytes < self.required_run_bytes
            || request.deadline_ms > self.physical.expires_at_ms()
        {
            return Err(LocalModelError::ResourceCapacity);
        }
        // The current worker still verifies input bytes/digest, usage units,
        // grant limits, checked deadline and exact durable request identities.
        Ok(())
    }

    fn bind_evidence(&self, current_evidence: &str) -> Result<String, LocalModelError> {
        validate_digest(current_evidence, "current resource evidence")?;
        let mut bytes = b"hepta.local-model-measured-attestation.v1".to_vec();
        push_string(&mut bytes, current_evidence);
        push_string(&mut bytes, &self.contract_digest);
        Ok(digest(&bytes))
    }
}

fn grant_error(error: grant::Error) -> LocalModelError {
    match error {
        grant::Error::InvalidIdentity(field) => LocalModelError::InvalidIdentity(field),
        grant::Error::InvalidDigest(field) => LocalModelError::InvalidDigest(field),
        grant::Error::InvalidGrant(_) => LocalModelError::InvalidGrant,
        grant::Error::InvalidManifest(_) => LocalModelError::InvalidManifest,
        grant::Error::Signature => LocalModelError::InvalidSignature,
        grant::Error::LockPoisoned => LocalModelError::LockPoisoned,
    }
}
