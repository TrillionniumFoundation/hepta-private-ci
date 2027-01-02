//! Read the real loaded Worker for a retained Neuron-only assignment.
//!
//! This does not mint a Worker lease, a FinalUse token or a production driver.
//! The signed dedicated operation binds the complete journal assignment; the
//! legacy WorkerRequest fields below are only its internal execution DTO.

use codex_hepta_infer_core::NeuronFeatureObservationV1;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_infer_core::build_neuron_feature_receipt_v1;
use codex_hepta_infer_core::durable_control::neuron::NeuronFeatureBindingV1;

use super::Error;
use super::ExecutionStatus;
use super::InferenceWorker;
use super::MeteredNeuronFeatureDriver;
use super::ModelDriver;
use super::ModelManifest;
use super::NeuronFeatureRequest;
use super::WorkerRequest;
use super::canonical_neuron_feature_payload_digest;
use super::parse_digest32;
use super::validate_manifest;
use super::validate_neuron_feature_request;
use super::validate_request;

fn runtime_tuple(manifest: &ModelManifest) -> Result<NeuronModelRuntimeTupleV1, Error> {
    validate_manifest(manifest)?;
    Ok(NeuronModelRuntimeTupleV1 {
        model_id: codex_hepta_types::StableId::new(manifest.model_id.clone())
            .map_err(|_| Error::FeatureContract)?,
        model_manifest_digest: parse_digest32(&manifest.model_digest)?,
        weights_digest: parse_digest32(&manifest.weights_digest)?,
        tokenizer_digest: parse_digest32(&manifest.tokenizer_digest)?,
        preprocessor_digest: parse_digest32(&manifest.preprocessor_digest)?,
        quantization_digest: parse_digest32(&manifest.quantization_digest)?,
        runtime_digest: parse_digest32(&manifest.runtime_digest)?,
        device_digest: parse_digest32(&manifest.device_digest)?,
    })
}

impl<D: ModelDriver> InferenceWorker<D> {
    pub(crate) fn check_neuron_feature_assignment(
        &self,
        now_ms: u64,
        binding: &NeuronFeatureBindingV1,
    ) -> Result<NeuronFeatureRequest, Error> {
        self.validate_current_grant(now_ms)?;
        let context = binding.context();
        let logical = binding.request().map_err(|_| Error::FeatureContract)?;
        let expected_runtime = binding.runtime().map_err(|_| Error::FeatureContract)?;
        if self.worker_id != context.worker_id
            || self.generation != context.worker_generation
            || self.grant.authority_epoch != context.authority_epoch
            || now_ms >= context.reservation_valid_until_ms
        {
            return Err(Error::InvalidGrant);
        }
        let loaded = self
            .models
            .get(logical.model_id.as_str())
            .ok_or(Error::ModelNotLoaded)?;
        if runtime_tuple(&loaded.manifest)? != expected_runtime {
            return Err(Error::ModelMismatch);
        }
        if context.maximum_tokens > loaded.manifest.maximum_tokens {
            return Err(Error::TokenLimit);
        }
        // These values come from the exact retained P1 binding. Constructing
        // this DTO is not a substitute for the dedicated FinalUse operation.
        let mut request = NeuronFeatureRequest {
            authorization: WorkerRequest {
                request_id: logical.request_id.to_string(),
                reservation_id: context.reservation_id.clone(),
                model_digest: loaded.manifest.model_digest.clone(),
                payload_digest: String::new(),
                maximum_tokens: context.maximum_tokens,
                deadline_ms: context.deadline_ms,
                lease_payload_digest: String::new(),
                reservation_model_digest: loaded.manifest.model_digest.clone(),
                reservation_maximum_tokens: context.maximum_tokens,
                cancelled: false,
            },
            encoder_digest: logical.encoder_digest.to_string(),
            head_digest: logical.head_digest.to_string(),
            weights_digest: logical.weights_digest.to_string(),
            input_digest: logical.input_digest.to_string(),
            feature_vector_q24: logical.feature_vector_q24,
            expected_output_width: logical.expected_output_width,
        };
        let payload = canonical_neuron_feature_payload_digest(&request);
        request.authorization.payload_digest = payload.clone();
        request.authorization.lease_payload_digest = payload;
        validate_request(now_ms, &request.authorization)?;
        validate_neuron_feature_request(&request)?;
        Ok(request)
    }

    pub(crate) fn fence_neuron_feature_worker(&mut self) {
        self.poisoned = true;
    }
}

impl<D: MeteredNeuronFeatureDriver> InferenceWorker<D> {
    /// The same current admission/resource routine calls the opt-in backend
    /// exactly once. The caller drops its live no-effect token at that exact
    /// callback entry; no arbitrary callback is exposed outside this crate.
    pub(crate) fn run_bound_neuron_feature_metered(
        &mut self,
        now_ms: u64,
        binding: &NeuronFeatureBindingV1,
        driver_entry: impl FnOnce(),
    ) -> Result<(NeuronFeatureReceiptV1, u32), Error> {
        let logical = binding.request().map_err(|_| Error::FeatureContract)?;
        let request = self.check_neuron_feature_assignment(now_ms, binding)?;
        let (observed, tokens) = self.run_neuron_features_observed(
            now_ms,
            logical.model_id.as_str(),
            &request,
            |driver, handle, request| {
                driver_entry();
                driver
                    .run_neuron_features_metered(handle, request)
                    .map(|result| (result.feature, Some(result.consumed_tokens)))
            },
        )?;
        // The selected physical Worker generation remains distinct from the
        // logical Neuron generation signed in the full request.
        if observed.worker_generation != binding.context().worker_generation
            || observed.request_id != logical.request_id.as_str()
            || observed.reservation_id != binding.context().reservation_id
        {
            self.poisoned = true;
            return Err(Error::FeatureContract);
        }
        let actual_runtime = runtime_tuple(&observed.manifest)?;
        if actual_runtime != binding.runtime().map_err(|_| Error::FeatureContract)? {
            self.poisoned = true;
            return Err(Error::ModelMismatch);
        }
        let status = match observed.status {
            ExecutionStatus::Succeeded => {
                codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Succeeded
            }
            ExecutionStatus::Failed => {
                codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Failed
            }
            ExecutionStatus::Cancelled => {
                codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Cancelled
            }
            ExecutionStatus::Indeterminate => {
                codex_hepta_infer_core::NeuronFeatureTerminalStatusV1::Indeterminate
            }
        };
        let receipt = build_neuron_feature_receipt_v1(
            &logical,
            actual_runtime,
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
        .inspect_err(|_| self.poisoned = true)?;
        // This constructed route never uses the generic cancelled DTO branch.
        // A missing meter is unavailable, never a zero measurement.
        let tokens = tokens
            .ok_or(Error::FeatureContract)
            .inspect_err(|_| self.poisoned = true)?;
        Ok((receipt, tokens))
    }
}
