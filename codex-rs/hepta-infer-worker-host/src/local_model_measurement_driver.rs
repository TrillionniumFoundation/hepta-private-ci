use super::*;

impl<D, O> MeasurementAdapter<D, O> {
    fn loaded_record(&self, model_id: &str) -> Result<MeasuredHandle, LocalModelError> {
        let loaded = self
            .loaded
            .lock()
            .map_err(|_| LocalModelError::LockPoisoned)?;
        let value = loaded.as_ref().ok_or(LocalModelError::ModelNotLoaded)?;
        if value.handle.manifest().manifest().model_id != model_id {
            return Err(LocalModelError::ModelBindingMismatch);
        }
        Ok(value.clone())
    }

    pub(super) fn loaded_handle(
        &self,
        model_id: &str,
    ) -> Result<AttestedModelHandle, LocalModelError> {
        Ok(self.loaded_record(model_id)?.handle)
    }

    fn require_handle(
        &self,
        handle: &AttestedModelHandle,
    ) -> Result<MeasuredHandle, LocalModelError> {
        let loaded = self.loaded_record(&handle.manifest().manifest().model_id)?;
        if loaded.handle.load_instance != handle.load_instance
            || loaded.handle.handle_id() != handle.handle_id()
            || loaded.handle.attestation_digest() != handle.attestation_digest()
            || loaded.handle.worker_generation() != handle.worker_generation()
            || loaded.handle.device_id() != handle.device_id()
            || loaded.handle.device_lease_id() != handle.device_lease_id()
            || loaded.handle.manifest().manifest() != handle.manifest().manifest()
        {
            return Err(LocalModelError::ObservationMismatch);
        }
        Ok(loaded)
    }

    fn require_host_identity(
        &self,
        handle_id: &str,
        host: &HostResourceMeasurement,
    ) -> Result<(), LocalModelError> {
        let selected = self.binding.manifest.evidence();
        if host.handle_id != handle_id
            || host.worker_generation != self.binding.current.claims().worker_generation
            || host.device_id != selected.device_id
            || host.device_digest != selected.device_digest
        {
            return Err(LocalModelError::DeviceBindingMismatch);
        }
        Ok(())
    }
}

impl<D, O> MeasurementAdapter<D, O>
where
    D: MeasurementDriver,
    O: MeasurementObserver,
{
    fn validate_measured_run(
        &self,
        operation_id: &str,
        handle: &AttestedModelHandle,
        observed: &DriverExecutionObservation,
    ) -> Result<(), LocalModelError> {
        self.binding.validate_now()?;
        if self.require_handle(handle)?.release_verified {
            return Err(LocalModelError::ResourceState);
        }
        let evidence = self.driver.measure_run(operation_id, handle, observed)?;
        let host = self
            .observer
            .measure_resources(handle.handle_id(), Some(operation_id))?;
        self.require_host_identity(handle.handle_id(), &host)?;
        let selected = self.binding.manifest.evidence();
        let claims = &self.binding.physical.claims;
        let total = evidence
            .observed_kv_memory_bytes
            .checked_add(evidence.transient_memory_bytes)
            .ok_or(LocalModelError::ArithmeticOverflow)?;
        if observed.operation_id != operation_id
            || observed.handle_id != handle.handle_id()
            || observed.model_digest != selected.model_digest
            || evidence.operation_id != operation_id
            || evidence.handle_id != handle.handle_id()
            || evidence.terminal_observed != observed.terminal_observed
            || evidence.status != observed.terminal_status
            || evidence.output_digest != observed.output_digest
            || evidence.consumed_tokens != observed.consumed_tokens
            || !evidence.terminal_observed
            || evidence.status.is_none()
            || evidence.consumed_tokens.is_none()
            || !host.present
            || host.model_memory_bytes != handle.resident_bytes()
            || evidence.observed_model_bytes != host.model_memory_bytes
            || evidence.observed_kv_memory_bytes != host.kv_memory_bytes
            || evidence.transient_memory_bytes != host.transient_memory_bytes
            || evidence.observed_kv_memory_bytes > selected.maximum_kv_memory_bytes
            || evidence.observed_kv_memory_bytes > claims.maximum_kv_memory_bytes
            || evidence.transient_memory_bytes > selected.maximum_transient_memory_bytes
            || evidence.transient_memory_bytes > claims.maximum_transient_memory_bytes
            || total != observed.observed_transient_bytes
            || evidence.consumed_tokens.is_some_and(|value| {
                value > selected.maximum_tokens || value > claims.maximum_tokens
            })
        {
            return Err(LocalModelError::ObservationMismatch);
        }
        self.binding.validate_now()
    }
}

impl<D, O> LocalModelDriver for MeasurementAdapter<D, O>
where
    D: MeasurementDriver,
    O: MeasurementObserver,
{
    fn load<'a>(
        &'a self,
        manifest: &'a VerifiedModelManifest,
        grant: &'a VerifiedResourceGrant,
    ) -> DriverFuture<'a, DriverLoadedModel> {
        Box::pin(async move {
            self.binding.validate_now()?;
            self.binding.require_manifest(manifest.manifest())?;
            if grant.witness_digest() != self.binding.current.witness_digest() {
                return Err(LocalModelError::InvalidGrant);
            }
            // The current load reservation already owns all failure paths.
            // Physical evidence is checked by attest_loaded before commit.
            self.driver.load(manifest, grant).await
        })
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
            self.binding.validate_now()?;
            if self.require_handle(handle)?.release_verified {
                return Err(LocalModelError::ResourceState);
            }
            let observed = self
                .driver
                .run(
                    operation_id,
                    handle,
                    input,
                    maximum_tokens,
                    cancellation,
                    deadline,
                )
                .await?;
            if observed.input_digest != input.digest() {
                return Err(LocalModelError::ObservationMismatch);
            }
            self.validate_measured_run(operation_id, handle, &observed)?;
            // Do not rewrite the current receipt, usage, output or total-byte
            // observation. Both current and split measurements must agree.
            Ok(observed)
        })
    }

    fn inspect<'a>(&'a self, operation_id: &'a str) -> DriverFuture<'a, DriverReconciliation> {
        Box::pin(async move {
            self.binding.validate_now()?;
            let handle = self.loaded_handle(&self.binding.manifest.evidence().model_id)?;
            if self.require_handle(&handle)?.release_verified {
                return Err(LocalModelError::ResourceState);
            }
            let inspected = self.driver.inspect(operation_id).await?;
            if let DriverReconciliation::Terminal(observed) = &inspected {
                self.validate_measured_run(operation_id, &handle, observed)?;
            }
            self.binding.validate_now()?;
            Ok(inspected)
        })
    }

    fn unload<'a>(
        &'a self,
        handle: &'a AttestedModelHandle,
    ) -> DriverFuture<'a, DriverUnloadObservation> {
        Box::pin(async move {
            self.binding.validate_now()?;
            if self.require_handle(handle)?.release_verified {
                return Err(LocalModelError::ResourceState);
            }
            let observed = self.driver.unload(handle).await?;
            let evidence = self.driver.measure_unload(handle, &observed)?;
            let host = self.observer.measure_resources(handle.handle_id(), None)?;
            self.require_host_identity(handle.handle_id(), &host)?;
            if !observed.terminal_observed
                || !observed.released
                || !evidence.terminal_observed
                || evidence.handle_id != handle.handle_id()
                || evidence.released_memory_bytes < handle.resident_bytes()
                || host.present
                || host.model_memory_bytes != 0
                || host.kv_memory_bytes != 0
                || host.transient_memory_bytes != 0
            {
                return Err(LocalModelError::ObservationMismatch);
            }
            self.binding.validate_now()?;
            let mut loaded = self
                .loaded
                .lock()
                .map_err(|_| LocalModelError::LockPoisoned)?;
            let current = loaded.as_mut().ok_or(LocalModelError::ModelNotLoaded)?;
            if current.handle.load_instance != handle.load_instance
                || current.handle.attestation_digest() != handle.attestation_digest()
            {
                return Err(LocalModelError::ResourceState);
            }
            // This records verified physical absence only. The current worker
            // still must validate its independent observation and finish unload.
            current.release_verified = true;
            Ok(observed)
        })
    }
}

impl<D, O> TrustedResourceObserver for MeasurementAdapter<D, O>
where
    D: MeasurementDriver,
    O: MeasurementObserver,
{
    fn attest_loaded(
        &self,
        manifest: &VerifiedModelManifest,
        loaded: &DriverLoadedModel,
        worker_generation: u64,
    ) -> Result<TrustedResourceObservation, LocalModelError> {
        self.binding.validate_now()?;
        self.binding.require_manifest(manifest.manifest())?;
        let mut current = self
            .observer
            .attest_loaded(manifest, loaded, worker_generation)?;
        let evidence = self.driver.measure_load(loaded)?;
        let host = self.observer.measure_resources(&loaded.handle_id, None)?;
        self.require_host_identity(&loaded.handle_id, &host)?;
        let selected = self.binding.manifest.evidence();
        let physical = &self.binding.physical.claims;
        if evidence.handle_id != loaded.handle_id
            || evidence.model_digest != loaded.model_digest
            || evidence.model_digest != selected.model_digest
            || evidence.weights_digest != selected.weights_digest
            || evidence.runtime_digest != selected.runtime_digest
            || evidence.device_id != selected.device_id
            || evidence.device_id != loaded.device_id
            || evidence.device_digest != selected.device_digest
            || evidence.observed_weight_bytes != loaded.observed_loaded_bytes
            || evidence.observed_weight_bytes == 0
            || evidence.observed_weight_bytes > selected.declared_weight_bytes
            || evidence.observed_weight_bytes > physical.maximum_model_memory_bytes
            || !host.present
            || host.model_memory_bytes != evidence.observed_weight_bytes
            || host.model_memory_bytes != current.resident_bytes
            || host.kv_memory_bytes != 0
            || host.transient_memory_bytes != 0
        {
            return Err(LocalModelError::ObservationMismatch);
        }
        self.binding.validate_now()?;
        // Bind the original signed measurement grant/selected limits into the
        // current handle. Existing request/payload/assignment digests include
        // this attestation, so a reopened request cannot swap the old contract.
        current.evidence_digest = self.binding.bind_evidence(&current.evidence_digest)?;
        Ok(current)
    }

    fn observe_handle(
        &self,
        handle: &AttestedModelHandle,
    ) -> Result<TrustedResourceObservation, LocalModelError> {
        self.binding.validate_now()?;
        let loaded = self.require_handle(handle)?;
        let mut current = self.observer.observe_handle(handle)?;
        let host = self.observer.measure_resources(handle.handle_id(), None)?;
        self.require_host_identity(handle.handle_id(), &host)?;
        if loaded.release_verified {
            if host.present
                || host.model_memory_bytes != 0
                || host.kv_memory_bytes != 0
                || host.transient_memory_bytes != 0
                || current.resident_bytes != 0
            {
                return Err(LocalModelError::ObservationMismatch);
            }
        } else if !host.present
            || host.model_memory_bytes != handle.resident_bytes()
            || host.model_memory_bytes != current.resident_bytes
        {
            return Err(LocalModelError::ObservationMismatch);
        }
        self.binding.validate_now()?;
        current.evidence_digest = self.binding.bind_evidence(&current.evidence_digest)?;
        Ok(current)
    }
}
