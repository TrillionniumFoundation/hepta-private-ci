use super::super::measurement;
use super::super::measurement::grant;
use super::*;

const INITIAL_TIME_MS: u64 = 1_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum MeasurementFault {
    None,
    DriverDevice,
    HostDevice,
    Weights,
    Runtime,
    LoadKv,
    KvDisagreement,
    KvLimit,
    TransientLimit,
    ModelDisagreement,
    MissingTokens,
    TotalDisagreement,
    WrongOperation,
    ShortUnload,
    PresentAfterUnload,
}

struct MeasurementClock(AtomicU64);

impl TrustedClock for MeasurementClock {
    fn now_ms(&self) -> Result<u64, LocalModelError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

struct MeasuredDriver {
    inner: Arc<FakeDriver>,
    zero_usage: AtomicBool,
    fault: Arc<Mutex<MeasurementFault>>,
}

impl LocalModelDriver for MeasuredDriver {
    fn load<'a>(
        &'a self,
        manifest: &'a VerifiedModelManifest,
        grant: &'a VerifiedResourceGrant,
    ) -> DriverFuture<'a, DriverLoadedModel> {
        self.inner.load(manifest, grant)
    }

    fn run<'a>(
        &'a self,
        operation_id: &'a str,
        handle: &'a AttestedModelHandle,
        input: &'a VerifiedInput,
        maximum_tokens: u32,
        cancellation: &'a CancellationToken,
        deadline: Instant,
    ) -> DriverFuture<'a, DriverExecutionObservation> {
        Box::pin(async move {
            let mut observed = self
                .inner
                .run(
                    operation_id,
                    handle,
                    input,
                    maximum_tokens,
                    cancellation,
                    deadline,
                )
                .await?;
            if self.zero_usage.load(Ordering::SeqCst) {
                observed.consumed_tokens = Some(0);
                observed.usage_units = Some(0);
                self.inner
                    .terminal
                    .lock()
                    .map_err(|_| LocalModelError::LockPoisoned)?
                    .insert(operation_id.to_string(), observed.clone());
            }
            Ok(observed)
        })
    }

    fn inspect<'a>(&'a self, operation_id: &'a str) -> DriverFuture<'a, DriverReconciliation> {
        self.inner.inspect(operation_id)
    }

    fn unload<'a>(
        &'a self,
        handle: &'a AttestedModelHandle,
    ) -> DriverFuture<'a, DriverUnloadObservation> {
        self.inner.unload(handle)
    }
}

impl measurement::MeasurementDriver for MeasuredDriver {
    fn measure_load(
        &self,
        loaded: &DriverLoadedModel,
    ) -> Result<measurement::DriverLoadMeasurement, LocalModelError> {
        let fault = *self
            .fault
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        Ok(measurement::DriverLoadMeasurement {
            handle_id: loaded.handle_id.clone(),
            model_digest: loaded.model_digest.clone(),
            weights_digest: if fault == MeasurementFault::Weights {
                "8"
            } else {
                "2"
            }
            .repeat(64),
            runtime_digest: if fault == MeasurementFault::Runtime {
                "8"
            } else {
                "6"
            }
            .repeat(64),
            device_id: loaded.device_id.clone(),
            device_digest: if fault == MeasurementFault::DriverDevice {
                "8"
            } else {
                "7"
            }
            .repeat(64),
            observed_weight_bytes: loaded.observed_loaded_bytes,
        })
    }

    fn measure_run(
        &self,
        operation_id: &str,
        handle: &AttestedModelHandle,
        observed: &DriverExecutionObservation,
    ) -> Result<measurement::DriverRunMeasurement, LocalModelError> {
        let fault = *self
            .fault
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        let (kv, transient) = match fault {
            MeasurementFault::KvLimit => (65, 63),
            MeasurementFault::TransientLimit => (63, 65),
            MeasurementFault::KvDisagreement => (65, 64),
            MeasurementFault::TotalDisagreement => (63, 64),
            _ => (64, 64),
        };
        Ok(measurement::DriverRunMeasurement {
            operation_id: if fault == MeasurementFault::WrongOperation {
                format!("{operation_id}.other")
            } else {
                operation_id.to_string()
            },
            handle_id: handle.handle_id().to_string(),
            terminal_observed: observed.terminal_observed,
            status: observed.terminal_status,
            output_digest: observed.output_digest.clone(),
            consumed_tokens: if fault == MeasurementFault::MissingTokens {
                None
            } else {
                observed.consumed_tokens
            },
            observed_model_bytes: handle.resident_bytes()
                + u64::from(fault == MeasurementFault::ModelDisagreement),
            observed_kv_memory_bytes: kv,
            transient_memory_bytes: transient,
        })
    }

    fn measure_unload(
        &self,
        handle: &AttestedModelHandle,
        observed: &DriverUnloadObservation,
    ) -> Result<measurement::DriverUnloadMeasurement, LocalModelError> {
        let fault = *self
            .fault
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        Ok(measurement::DriverUnloadMeasurement {
            handle_id: handle.handle_id().to_string(),
            terminal_observed: observed.terminal_observed,
            released_memory_bytes: handle.resident_bytes()
                - u64::from(fault == MeasurementFault::ShortUnload),
        })
    }
}

struct MeasuredObserver {
    inner: Arc<FakeObserver>,
    fault: Arc<Mutex<MeasurementFault>>,
}

impl TrustedResourceObserver for MeasuredObserver {
    fn attest_loaded(
        &self,
        manifest: &VerifiedModelManifest,
        loaded: &DriverLoadedModel,
        worker_generation: u64,
    ) -> Result<TrustedResourceObservation, LocalModelError> {
        self.inner
            .attest_loaded(manifest, loaded, worker_generation)
    }

    fn observe_handle(
        &self,
        handle: &AttestedModelHandle,
    ) -> Result<TrustedResourceObservation, LocalModelError> {
        self.inner.observe_handle(handle)
    }
}

impl measurement::MeasurementObserver for MeasuredObserver {
    fn measure_resources(
        &self,
        handle_id: &str,
        operation_id: Option<&str>,
    ) -> Result<measurement::HostResourceMeasurement, LocalModelError> {
        let fault = *self
            .fault
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        let resident = self.inner.resident_bytes.load(Ordering::SeqCst);
        let (kv, transient) = if operation_id.is_some() {
            match fault {
                MeasurementFault::KvLimit => (65, 63),
                MeasurementFault::TransientLimit => (63, 65),
                MeasurementFault::TotalDisagreement => (63, 64),
                _ => (64, 64),
            }
        } else {
            (u64::from(fault == MeasurementFault::LoadKv), 0)
        };
        Ok(measurement::HostResourceMeasurement {
            present: resident != 0 || fault == MeasurementFault::PresentAfterUnload,
            handle_id: handle_id.to_string(),
            worker_generation: 3,
            device_id: "gpu.0".to_string(),
            device_digest: if fault == MeasurementFault::HostDevice {
                "8"
            } else {
                "7"
            }
            .repeat(64),
            model_memory_bytes: resident
                + u64::from(operation_id.is_some() && fault == MeasurementFault::ModelDisagreement),
            kv_memory_bytes: kv,
            transient_memory_bytes: transient,
        })
    }
}

struct MeasurementFixture {
    current_verifier: ResourceGrantVerifier,
    physical_verifier: grant::ResourceGrantVerifier,
    physical_signed: grant::SignedResourceGrant,
    authority: measurement::MeasurementAuthority,
    driver: Arc<MeasuredDriver>,
    observer: Arc<MeasuredObserver>,
    clock: Arc<MeasurementClock>,
    fault: Arc<Mutex<MeasurementFault>>,
}

impl MeasurementFixture {
    fn new() -> Result<Self, Box<dyn StdError>> {
        let (current_verifier, current) =
            signed_grant(/*maximum_aggregate_memory_bytes*/ 8_192);
        let c = current.claims();
        let signer = SigningKey::from_bytes(&[7; 32]);
        let physical_verifier = grant::ResourceGrantVerifier::new(
            c.issuer_id.clone(),
            signer.verifying_key().to_bytes(),
            c.authority_epoch,
            c.revocation_revision,
            BTreeSet::new(),
        )?;
        let mut claims = grant::ResourceGrantClaims {
            issuer: c.issuer_id.clone(),
            authority_epoch: c.authority_epoch,
            revocation_revision: c.revocation_revision,
            grant_id: c.grant_id.clone(),
            nonce: c.nonce.clone(),
            worker_id: c.worker_id.clone(),
            worker_generation: c.worker_generation,
            model_id: c.model_id.clone(),
            model_digest: c.model_digest.clone(),
            weights_digest: c.weights_digest.clone(),
            tokenizer_digest: c.tokenizer_digest.clone(),
            preprocessor_digest: c.preprocessor_digest.clone(),
            quantization_digest: c.quantization_digest.clone(),
            runtime_digest: c.runtime_digest.clone(),
            device_id: c.device_id.clone(),
            device_digest: "7".repeat(64),
            maximum_model_memory_bytes: 1_024,
            maximum_aggregate_memory_bytes: 8_192,
            maximum_kv_memory_bytes: 512,
            maximum_transient_memory_bytes: 512,
            maximum_concurrent_requests: 2,
            maximum_tokens: 128,
            expires_at_ms: c.expires_at_ms,
            semantic_digest: String::new(),
        };
        claims.semantic_digest = grant::resource_grant_semantic_digest(&claims)?;
        let physical_signed = grant::SignedResourceGrant {
            signature: signer
                .sign(&grant::resource_grant_signing_bytes(&claims)?)
                .to_bytes()
                .to_vec(),
            claims,
        };
        let physical = physical_verifier.verify(
            &physical_signed,
            INITIAL_TIME_MS,
            &c.worker_id,
            c.worker_generation,
        )?;
        let selected = physical.verify_manifest(grant::ModelManifestEvidence {
            model_id: c.model_id.clone(),
            model_digest: c.model_digest.clone(),
            weights_digest: c.weights_digest.clone(),
            tokenizer_digest: c.tokenizer_digest.clone(),
            preprocessor_digest: c.preprocessor_digest.clone(),
            quantization_digest: c.quantization_digest.clone(),
            runtime_digest: c.runtime_digest.clone(),
            device_id: c.device_id.clone(),
            device_digest: "7".repeat(64),
            declared_weight_bytes: 1_024,
            maximum_kv_memory_bytes: 64,
            maximum_transient_memory_bytes: 64,
            maximum_tokens: 128,
        })?;
        let resident = Arc::new(AtomicU64::new(u64::MIN));
        let fault = Arc::new(Mutex::new(MeasurementFault::None));
        let driver = Arc::new(MeasuredDriver {
            inner: Arc::new(FakeDriver::new(Arc::clone(&resident))),
            zero_usage: AtomicBool::new(false),
            fault: Arc::clone(&fault),
        });
        let observer = Arc::new(MeasuredObserver {
            inner: Arc::new(FakeObserver::new(resident)),
            fault: Arc::clone(&fault),
        });
        Ok(Self {
            current_verifier,
            physical_verifier,
            physical_signed,
            authority: measurement::MeasurementAuthority {
                current,
                physical,
                manifest: selected,
            },
            driver,
            observer,
            fault,
            clock: Arc::new(MeasurementClock(AtomicU64::new(INITIAL_TIME_MS))),
        })
    }

    fn open(
        &self,
        path: &Path,
    ) -> Result<
        measurement::MeasuredLocalModelWorker<MeasuredDriver, MeasuredObserver>,
        LocalModelError,
    > {
        self.open_with(path, self.authority.clone())
    }

    fn open_with(
        &self,
        path: &Path,
        authority: measurement::MeasurementAuthority,
    ) -> Result<
        measurement::MeasuredLocalModelWorker<MeasuredDriver, MeasuredObserver>,
        LocalModelError,
    > {
        measurement::MeasuredLocalModelWorker::new(
            &self.current_verifier,
            authority,
            Arc::clone(&self.driver),
            Arc::clone(&self.observer),
            self.clock.clone(),
            DurableInferenceControl::open(path, /*capacity*/ 64)?,
        )
    }

    fn set_fault(&self, fault: MeasurementFault) -> Result<(), LocalModelError> {
        *self
            .fault
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)? = fault;
        Ok(())
    }
}

#[path = "local_model_measurement_cases_tests.rs"]
mod cases;
