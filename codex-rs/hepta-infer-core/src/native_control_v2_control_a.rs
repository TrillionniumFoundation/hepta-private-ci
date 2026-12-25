impl DurableInferenceControl {
    /// Persist the exact signed manifest, quota, resource, and data-policy
    /// digests before dispatch.
    pub fn bind_native_execution(
        &mut self,
        request_id: &str,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> Result<NativeRunRecord, Error> {
        plan.assert_valid_at(now_unix_ms)
            .map_err(|_| Error::InvalidTime)?;
        let record = self
            .native
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.request.request_id != plan.request_id()
            || record.request.principal_id != plan.principal_id()
            || record.request.worker_generation != plan.resource_lease().worker_generation
            || record.request.model != plan.manifest().model_id
            || record.request.payload_digest != plan.manifest().payload_digest
        {
            return Err(Error::AssignmentMismatch);
        }
        let binding = NativeExecutionBinding {
            authority_epoch: plan.authority_epoch(),
            bundle_digest: plan.bundle_digest().to_string(),
            manifest_digest: plan.manifest_digest().to_string(),
            quota_lease_digest: plan.quota_lease_digest().to_string(),
            resource_lease_digest: plan.resource_lease_digest().to_string(),
            output_policy_digest: plan.output_policy_digest().to_string(),
            execution_binding_digest: plan.execution_binding_digest().to_string(),
            provider_id: plan.manifest().provider_id.clone(),
            model_id: plan.manifest().model_id.clone(),
            model_revision: plan.manifest().model_revision.clone(),
            model_digest: plan.manifest().model_digest.clone(),
            tokenizer_digest: plan.manifest().tokenizer_digest.clone(),
            template_digest: plan.manifest().template_digest.clone(),
            runtime_digest: plan.manifest().runtime_digest.clone(),
            adapter_digest: plan.manifest().adapter_digest.clone(),
            worker_id: plan.resource_lease().worker_id.clone(),
            worker_generation: plan.resource_lease().worker_generation,
            maximum_input_tokens: plan.quota_lease().maximum_input_tokens,
            maximum_output_tokens: plan.quota_lease().maximum_output_tokens,
            maximum_cost_microunits: plan.quota_lease().maximum_cost_microunits,
            valid_until_unix_ms: plan.valid_until_unix_ms(),
        };
        if record.execution_binding.as_ref() == Some(&binding) {
            return Ok(record.clone());
        }
        self.commit_native(
            request_id,
            Event::BindExecution {
                request_id: request_id.to_string(),
                binding,
            },
        )
    }

    /// Production dispatch requires an exact, still-live execution binding.
    pub fn dispatch_native_authorized(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> Result<NativeRunRecord, Error> {
        plan.assert_valid_at(now_unix_ms)
            .map_err(|_| Error::InvalidTime)?;
        self.assert_native_plan_binding(request_id, plan, now_unix_ms)?;
        if dispatch.model_provider != plan.manifest().provider_id {
            return Err(Error::AssignmentMismatch);
        }
        self.dispatch_native(request_id, dispatch)
    }

    /// Authorized spelling of write-ahead dispatch plus one-shot abort proof.
    pub fn dispatch_native_authorized_with_pre_effect_abort(
        &mut self,
        request_id: &str,
        dispatch: NativeDispatch,
        plan: &VerifiedExecutionPlan,
        now_unix_ms: u64,
    ) -> Result<(NativeRunRecord, NativePreEffectAbortToken), Error> {
        let record = self.dispatch_native_authorized(request_id, dispatch, plan, now_unix_ms)?;
        Ok((
            record.clone(),
            NativePreEffectAbortToken {
                request_id: request_id.to_string(),
                dispatch_revision: record.revision,
                journal_instance: Arc::clone(&self.native.instance),
            },
        ))
    }
}
